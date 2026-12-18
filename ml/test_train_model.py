"""Stage 3 reproducibility and portable model parity tests."""
import json
import unittest
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from train_model import FEATURES, group_split, load_dataset, predict_export, run

ROOT=Path(__file__).resolve().parent

class Stage3Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df=load_dataset(ROOT/'data/synthetic_relevance.csv')
        cls.model=joblib.load(ROOT/'models/trained_model.joblib')
        cls.doc=json.loads((ROOT/'models/decision_tree.json').read_text(encoding='utf-8'))
        cls.metrics=json.loads((ROOT/'models/evaluation.json').read_text(encoding='utf-8'))

    def test_inputs(self):
        self.assertEqual(len(self.df),4000)
        self.assertEqual(self.df.recommendation_id.nunique(),120)

    def test_group_disjoint(self):
        groups={k:set(self.df.iloc[v].object_id) for k,v in group_split(self.df).items()}
        self.assertFalse(groups['train'] & groups['validation'])
        self.assertFalse(groups['train'] & groups['test'])
        self.assertFalse(groups['validation'] & groups['test'])
        self.assertEqual(len(set.union(*groups.values())),40)

    def test_json_matches_sklearn_on_all_rows(self):
        x=self.df[FEATURES].to_numpy(dtype=float)
        from_export=[predict_export(self.doc,dict(zip(FEATURES,row))) for row in x]
        np.testing.assert_array_equal(from_export,self.model.predict(x))

    def test_json_matches_all_binary_flag_combinations(self):
        from itertools import product
        for flags in product([0,1],repeat=4):
            row=dict(zip(FEATURES,flags))
            self.assertEqual(predict_export(self.doc,row),int(self.model.predict(np.array([flags]))[0]))

    def test_expected_three_classes(self):
        self.assertEqual(self.doc['classes'],[0,1,2])
        self.assertEqual(sorted(np.unique(self.model.predict(self.df[FEATURES].to_numpy(dtype=float)))),[0,1,2])

    def test_no_id_features(self):
        self.assertNotIn('object_id',self.doc['features'])
        self.assertNotIn('recommendation_id',self.doc['features'])

    def test_model_fitted_not_handcoded(self):
        self.assertGreater(self.model.tree_.node_count,1)
        self.assertEqual(self.model.tree_.node_count,len(self.doc['nodes']))

    def test_reproducibility(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            metrics=run(ROOT/'data/synthetic_relevance.csv',Path(d))
            rerun=json.loads((Path(d)/'decision_tree.json').read_text(encoding='utf-8'))
            self.assertEqual(rerun,self.doc)
            self.assertEqual(metrics,self.metrics)

if __name__=='__main__':unittest.main()
