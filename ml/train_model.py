#!/usr/bin/env python3
"""Stage 3: fit/evaluate/export a genuine CART classifier on synthetic ReWear labels.

No Flutter changes here. This model learns a *synthetic relevance policy*, not
real user taste. Object-disjoint train/validation/test splits avoid idea leakage.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.metrics import accuracy_score, balanced_accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.tree import DecisionTreeClassifier

# Four design-time comparisons available at inference from the chosen options
# and the recommendation catalogue. This intentionally omits identity fields,
# and ignores unrelated features rather than fitting correlations to object IDs.
FEATURES = ['occasion_exact', 'style_exact', 'occasion_related', 'style_related']
LABELS = [0, 1, 2]
SEED = 20261218


def load_dataset(csv_path: Path) -> pd.DataFrame:
    df = pd.read_csv(csv_path)
    needed = set(FEATURES + ['relevance_label','object_id','recommendation_id','requested_occasion','requested_style','idea_occasion','idea_style'])
    if needed - set(df.columns):
        raise ValueError(f'Missing columns: {sorted(needed-set(df.columns))}')
    if not df['relevance_label'].isin(LABELS).all():
        raise ValueError('Unexpected label')
    if not df[FEATURES].isin([0,1]).all().all():
        raise ValueError('Match features must be 0 or 1')
    if df.duplicated(['recommendation_id','requested_occasion','requested_style']).any():
        raise ValueError('Duplicate idea/query tuples')
    return df


def group_split(df: pd.DataFrame) -> dict[str, np.ndarray]:
    idx = np.arange(len(df))
    split_a = GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=SEED)
    trainval_pos, test_pos = next(split_a.split(idx, groups=df.object_id))
    split_b = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=SEED+1)
    train_rel, val_rel = next(split_b.split(trainval_pos, groups=df.iloc[trainval_pos].object_id))
    splits = {'train': idx[trainval_pos[train_rel]],'validation': idx[trainval_pos[val_rel]],'test':idx[test_pos]}
    group_sets = {k:set(df.iloc[v].object_id) for k,v in splits.items()}
    for a,b in [('train','validation'),('train','test'),('validation','test')]:
        assert not (group_sets[a] & group_sets[b]), f'leak: {a} / {b}'
    return splits


def original_rule_baseline(df: pd.DataFrame) -> np.ndarray:
    """Approximate V2 score 4*occasion_exact + 3*style_exact + 1*easy.

    This is NOT a learned model. Its score is mapped onto 0/1/2 for comparison:
    >=7 high, >=3 partial, else low. The easy bonus is retained.
    """
    score = 4*df.occasion_exact.to_numpy() + 3*df.style_exact.to_numpy() + (df.difficulty.to_numpy() == 'easy').astype(int)
    return np.where(score >= 7, 2, np.where(score >= 3, 1, 0))


def metric_dict(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    return {
        'accuracy':float(accuracy_score(y_true,y_pred)),
        'balanced_accuracy':float(balanced_accuracy_score(y_true,y_pred)),
        'macro_f1':float(f1_score(y_true,y_pred,labels=LABELS,average='macro',zero_division=0)),
        'classification_report':classification_report(y_true,y_pred,labels=LABELS,output_dict=True,zero_division=0),
        'confusion_matrix':confusion_matrix(y_true,y_pred,labels=LABELS).tolist(),
    }


def export_tree(model: DecisionTreeClassifier) -> dict:
    tree = model.tree_
    # sklearn uses sorted ascending classes; retain class ordering and counts
    nodes = []
    for i in range(tree.node_count):
        if tree.children_left[i] == -1:
            nodes.append({'id':i,'leaf':True,'counts':[float(x) for x in tree.value[i,0]],'prediction':int(model.classes_[np.argmax(tree.value[i,0])])})
        else:
            nodes.append({'id':i,'leaf':False,'feature':FEATURES[int(tree.feature[i])],
                          'threshold':float(tree.threshold[i]),'left':int(tree.children_left[i]),
                          'right':int(tree.children_right[i])})
    return {'format':'rewear_cart_v1','model_type':'sklearn.tree.DecisionTreeClassifier',
            'features':FEATURES,'classes':[int(c) for c in model.classes_],
            'nodes':nodes,'root':0,'input_encoding':'four binary match flags',
            'training_target':'synthetic relevance 0=low, 1=partial, 2=high',
            'predicts_real_user_preference':False,
            'unsupported_query_handling':'any/unset filters are not represented in training data; define in Flutter Stage 4'}


def predict_export(doc:dict, row:dict) -> int:
    nodes = doc['nodes']
    current = doc['root']
    for _ in range(len(nodes)+1):
        node=nodes[current]
        if node['leaf']:return node['prediction']
        current = node['left'] if row[node['feature']] <= node['threshold'] else node['right']
    raise ValueError('Non-terminating tree')


def run(csv_path:Path, out_dir:Path) -> dict:
    df=load_dataset(csv_path)
    splits=group_split(df)
    x=df[FEATURES].to_numpy(dtype=np.float64)
    y=df.relevance_label.to_numpy(dtype=np.int64)
    # Tune solely with validation; test must remain untouched until choice made.
    candidates=[]
    for depth in [2,3,4,5,6,None]:
        model=DecisionTreeClassifier(criterion='gini',max_depth=depth,min_samples_leaf=5,random_state=SEED)
        model.fit(x[splits['train']],y[splits['train']])
        val=metric_dict(y[splits['validation']],model.predict(x[splits['validation']]))
        candidates.append({'depth':depth,'model':model,'validation_macro_f1':val['macro_f1'],
                           'validation_accuracy':val['accuracy'],'nodes':model.tree_.node_count})
    # Prefer simpler tree for equal validation macro-F1.
    chosen=sorted(candidates,key=lambda c:(-c['validation_macro_f1'],c['nodes'],c['depth'] if c['depth'] is not None else 999))[0]
    model=chosen['model']
    tree_doc=export_tree(model)
    exported_predictions=np.array([predict_export(tree_doc,dict(zip(FEATURES,row))) for row in x],dtype=np.int64)
    assert np.array_equal(exported_predictions,model.predict(x)), 'Portable export differs from sklearn'
    metrics={'description':'Evaluation against synthetic heuristic labels only; not real-user satisfaction',
             'dataset_rows':len(df),'n_ideas':int(df.recommendation_id.nunique()),
             'split_strategy':'object_id-disjoint 60%/20%/20% by groups (rows may differ)',
             'splits':{name:{'rows':len(ids),'object_count':int(df.iloc[ids].object_id.nunique()),
                             'class_counts':{str(k):int((y[ids]==k).sum()) for k in LABELS},
                             'object_ids':sorted(df.iloc[ids].object_id.unique().tolist())} for name,ids in splits.items()},
             'features':FEATURES,'selected_depth':chosen['depth'],
             'selected_nodes':chosen['nodes'],
             'candidates':[{'max_depth':c['depth'],'nodes':c['nodes'],
                            'validation_macro_f1':c['validation_macro_f1'],
                            'validation_accuracy':c['validation_accuracy']} for c in candidates],
             'evaluations':{},'export_parity_all_4000':True,
             'sklearn_version':sklearn.__version__,
             'limitations':['Synthetic labels derive directly from four match flags, so high test accuracy is expected and does not establish real-world usefulness.',
                            'Class proportions were deliberately resampled and do not estimate deployment prevalence.',
                            'The tree only ranks catalogue ideas and does not generate transformations.',
                            'Flutter needs an explicit strategy for any/unset filters (absent from training data).']}
    for split_name, ids in splits.items():
        truth=y[ids]
        metrics['evaluations'][split_name]={
            'decision_tree':metric_dict(truth,model.predict(x[ids])),
            'v2_score_baseline':metric_dict(truth,original_rule_baseline(df.iloc[ids]))}
    out_dir.mkdir(parents=True,exist_ok=True)
    joblib.dump(model,out_dir/'trained_model.joblib')
    (out_dir/'decision_tree.json').write_text(json.dumps(tree_doc,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (out_dir/'evaluation.json').write_text(json.dumps(metrics,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    with (out_dir/'split_assignments.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.writer(f);writer.writerow(['recommendation_id','object_id','split'])
        for name,ids in splits.items():
            for i in ids:writer.writerow([df.iloc[i].recommendation_id,df.iloc[i].object_id,name])
    print('Train/val/test rows:',*[f'{name}={len(ids)}' for name,ids in splits.items()])
    print('Selected max_depth:',chosen['depth'],'nodes:',chosen['nodes'])
    for name in ['validation','test']:
        a=metrics['evaluations'][name]['decision_tree'];b=metrics['evaluations'][name]['v2_score_baseline']
        print(f'{name}: Tree acc={a["accuracy"]:.4f}, macroF1={a["macro_f1"]:.4f}; V2 baseline acc={b["accuracy"]:.4f}, macroF1={b["macro_f1"]:.4f}')
    return metrics


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,default=Path('data/synthetic_relevance.csv'))
    p.add_argument('--out',type=Path,default=Path('models'))
    args=p.parse_args()
    run(args.data,args.out)
