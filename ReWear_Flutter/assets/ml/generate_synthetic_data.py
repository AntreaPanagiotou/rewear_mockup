#!/usr/bin/env python3
"""ReWear HW3 / Stage 2: reproducible SYNTHETIC preference examples.

No real user preferences are observed. Labels are proxy judgments generated
using documented transparent semantic rules, NOT actual customer feedback.
No ML model is fit here; that belongs to Stage 3.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

SEED = 20261218
OCCASIONS = ('everyday', 'outing', 'party', 'festival', 'beach', 'summer', 'winter', 'travel', 'home')
STYLES = ('boho', 'artsy', 'retro', 'cute', 'minimal', 'cozy', 'casual', 'streetwear',
          'elegant', 'quirky', 'relaxed', 'sporty', 'romantic', 'vintage', 'avant-garde')
# Symmetric proximity groups: relatedness denotes a plausible context overlap,
# not a statement inferred from user feedback.
OCCASION_FAMILIES = (
    frozenset(('everyday', 'outing', 'travel')),
    frozenset(('party', 'festival', 'outing')),
    frozenset(('beach', 'summer', 'travel')),
    frozenset(('winter', 'home', 'everyday')),
)
STYLE_FAMILIES = (
    frozenset(('boho', 'artsy', 'vintage', 'retro')),
    frozenset(('casual', 'relaxed', 'sporty', 'streetwear')),
    frozenset(('cute', 'romantic', 'elegant')),
    frozenset(('minimal', 'elegant', 'casual')),
    frozenset(('quirky', 'artsy', 'avant-garde')),
    frozenset(('cozy', 'relaxed', 'casual')),
)
FEATURE_COLUMNS = (
    'requested_occasion', 'requested_style',
    'idea_occasion', 'idea_style',
    'occasion_exact', 'style_exact', 'occasion_related', 'style_related',
    'category', 'material', 'size', 'texture', 'technique', 'wear_location',
    'difficulty', 'time_minutes', 'requires_extra_material',
)
METADATA_COLUMNS = ('recommendation_id', 'object_id')  # NEVER train on identifiers
TARGET_COLUMN = 'relevance_label'  # 0=low, 1=partial, 2=high synthetic relevance
CSV_COLUMNS = (*METADATA_COLUMNS, *FEATURE_COLUMNS, TARGET_COLUMN)
DEFAULT_ROWS = 4000
# Deliberate training sampling targets, NOT estimated real-world class prevalence.
TARGET_LABEL_COUNTS = {0: 2000, 1: 1400, 2: 600}


def related(a: str, b: str, families: tuple[frozenset[str], ...]) -> bool:
    return a != b and any(a in family and b in family for family in families)


def label_for(row: dict) -> int:
    """Interpretable synthetic supervision rule, NOT measured user enjoyment.

    Strong (2): both exact, or exact+related. Partial (1): at least one exact,
    or both related. Weak (0): all other combinations. These labels explicitly
    encode a semantic hypothesis. Model performance on these labels is only
    imitation of this synthetic preference policy.
    """
    oe, se = row['occasion_exact'], row['style_exact']
    or_, sr = row['occasion_related'], row['style_related']
    if (oe and (se or sr)) or (se and or_):
        return 2
    if oe or se or (or_ and sr):
        return 1
    return 0


def make_row(idea: dict, requested_occasion: str, requested_style: str) -> dict:
    oc, st = idea['occasion'], idea['style']
    row = {
        'recommendation_id': idea['recommendation_id'],
        'object_id': idea['object_id'],
        'requested_occasion': requested_occasion,
        'requested_style': requested_style,
        'idea_occasion': oc,
        'idea_style': st,
        'occasion_exact': int(requested_occasion == oc),
        'style_exact': int(requested_style == st),
        'occasion_related': int(related(requested_occasion, oc, OCCASION_FAMILIES)),
        'style_related': int(related(requested_style, st, STYLE_FAMILIES)),
        'category': idea['category'],
        'material': idea['object_material'],
        'size': idea['object_size'],
        'texture': idea['object_texture'],
        'technique': idea['technique'],
        'wear_location': idea['wear_location'],
        'difficulty': idea['difficulty'],
        'time_minutes': int(idea['time_minutes']),
        'requires_extra_material': int(idea['requires_extra_material'].lower() == 'yes'),
    }
    row[TARGET_COLUMN] = label_for(row)
    return row


def validate_catalogue(ideas: list[dict]) -> None:
    required = ('recommendation_id','object_id','occasion','style','category',
                'object_material','object_size','object_texture','technique',
                'wear_location','difficulty','time_minutes','requires_extra_material')
    if not ideas:
        raise ValueError('Empty recommendation catalogue')
    ids = set()
    for i, idea in enumerate(ideas, 1):
        missing = [k for k in required if k not in idea]
        if missing: raise ValueError(f'Idea {i} missing {missing}')
        rid = idea['recommendation_id']
        if rid in ids: raise ValueError(f'Duplicate recommendation_id: {rid}')
        ids.add(rid)
        if idea['occasion'] not in OCCASIONS: raise ValueError(f'Unknown occasion for {rid}')
        if idea['style'] not in STYLES: raise ValueError(f'Unknown style for {rid}')
        if not isinstance(idea['time_minutes'], int) or idea['time_minutes'] <= 0:
            raise ValueError(f'Invalid time_minutes for {rid}')
        if idea['requires_extra_material'].lower() not in ('yes','no'):
            raise ValueError(f'Invalid requires_extra_material for {rid}')


def generate(ideas: list[dict], seed: int = SEED, target_rows: int = DEFAULT_ROWS) -> list[dict]:
    """Deterministic stratified sample of unique (idea, occasion, style) pairs.

    All 120 catalogue ideas contribute their exact (high-relevance) example.
    Remaining rows are sampled without replacement from the full Cartesian
    candidate pool, with deliberate class balance for model training.
    For the default 4000 rows, counts are 2000/1400/600 (low/partial/high).
    Other sizes allocate proportionally, capped by available unique examples.
    """
    validate_catalogue(ideas)
    all_rows = [make_row(idea, occasion, style) for idea in ideas
                for occasion in OCCASIONS for style in STYLES]
    if not 120 <= target_rows <= len(all_rows):
        raise ValueError(f'--rows must be 120..{len(all_rows)}')
    rng = random.Random(seed)
    if target_rows == len(all_rows):
        rng.shuffle(all_rows)
        return all_rows

    pools = {label: [] for label in (0, 1, 2)}
    for row in all_rows:
        pools[row[TARGET_COLUMN]].append(row)
    for pool in pools.values():
        rng.shuffle(pool)

    # Always include the exact occasion/style query for every catalogue idea.
    mandatory = [make_row(i, i['occasion'], i['style']) for i in ideas]
    mandatory_keys = {(r['recommendation_id'], r['requested_occasion'], r['requested_style'])
                      for r in mandatory}
    pools[2] = [r for r in pools[2] if
                (r['recommendation_id'], r['requested_occasion'], r['requested_style'])
                not in mandatory_keys]
    chosen = list(mandatory)

    if target_rows == DEFAULT_ROWS:
        desired = TARGET_LABEL_COUNTS.copy()
    else:
        # Proportional target shares, with largest-remainder-like adjustment.
        desired = {0: round(target_rows * 0.50), 1: round(target_rows * 0.35)}
        desired[2] = target_rows - desired[0] - desired[1]
    desired[2] = max(desired[2], len(mandatory))
    for label in (0, 1, 2):
        need = max(0, desired[label] - (len(mandatory) if label == 2 else 0))
        chosen.extend(pools[label][:need])
        del pools[label][:need]
    # For nondefault sizes, a pool may be exhausted: fill from other classes.
    if len(chosen) < target_rows:
        remaining = [row for label in (0, 1, 2) for row in pools[label]]
        rng.shuffle(remaining)
        chosen.extend(remaining[:target_rows-len(chosen)])
    if len(chosen) != target_rows:
        raise AssertionError('Could not generate requested number of rows')
    rng.shuffle(chosen)
    return chosen


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True, help='V2 recommendations.json')
    parser.add_argument('--output', type=Path, default=Path('data/synthetic_relevance.csv'))
    parser.add_argument('--manifest', type=Path, default=Path('data/dataset_manifest.json'))
    parser.add_argument('--seed', type=int, default=SEED)
    parser.add_argument('--rows', type=int, default=DEFAULT_ROWS,
                        help='Unique synthetic training examples to sample (default: 4000)')
    args = parser.parse_args()

    ideas = json.loads(args.source.read_text(encoding='utf-8'))
    if not isinstance(ideas, list): raise ValueError('Source JSON must be a list')
    rows = generate(ideas, args.seed, args.rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    label_counts = Counter(row[TARGET_COLUMN] for row in rows)
    object_counts = Counter(idea['object_id'] for idea in ideas)
    manifest = {
        'name':'rewear_hw3_synthetic_relevance', 'version':2, 'seed':args.seed,
        'source_catalogue':args.source.name,
        'synthetic': True, 'real_user_ratings':False,
        'n_ideas':len(ideas), 'n_objects':len(object_counts),
        'rows':len(rows), 'candidate_combinations':len(ideas)*len(OCCASIONS)*len(STYLES),
        'rows_per_idea':'varies (minimum 1 exact-positive example per idea)',
        'sampling':'stratified without replacement, mandatory exact-positive example per idea',
        'sampling_class_target_counts':TARGET_LABEL_COUNTS if args.rows == DEFAULT_ROWS else None,
        'requested_occasions':list(OCCASIONS), 'requested_styles':list(STYLES),
        'feature_columns':list(FEATURE_COLUMNS),
        'metadata_columns_excluded_from_training':list(METADATA_COLUMNS),
        'target':TARGET_COLUMN,
        'label_meanings':{'0':'low synthetic relevance', '1':'partial synthetic relevance',
                          '2':'high synthetic relevance'},
        'label_counts':{str(k):label_counts.get(k,0) for k in range(3)},
        'method':'transparent exact / semantic-family matching heuristic',
        'limitations':[
            'Synthetic relevance is not observed user liking or objective fashion quality.',
            'Labels originate from a rule, so predictive accuracy measures imitation of that rule.',
            'All queries for one idea are correlated; do not randomly split individual rows for evaluation.',
            'Sampling deliberately changes class prevalence; sampled class proportions are not real-world frequencies.',
            'No any/unset filters in dataset; application must define how any is handled.',
            'Candidate availability is fixed to catalogue; the model does not invent new transformations.',
            'No model is trained in Stage 2.',
        ],
    }
    args.manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n',encoding='utf-8')
    print(f'Generated {len(rows)} rows from {len(ideas)} ideas / {len(object_counts)} objects.')
    print('Labels: '+str(dict(sorted(label_counts.items()))))
    print(f'CSV: {args.output}\nManifest: {args.manifest}')


if __name__ == '__main__':
    main()
