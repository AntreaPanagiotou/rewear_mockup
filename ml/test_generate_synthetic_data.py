"""Stage 2 data tests. Run: python -m unittest -v test_generate_synthetic_data.py"""
import collections
import json
import tempfile
import unittest
from pathlib import Path
from generate_synthetic_data import generate, make_row, label_for, OCCASIONS, STYLES, CSV_COLUMNS, TARGET_LABEL_COUNTS

SOURCE = Path(__file__).resolve().parent.parent / 'ReWear_Flutter' / 'assets' / 'data' / 'recommendations.json'

class Stage2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ideas = json.loads(SOURCE.read_text(encoding='utf-8'))
        cls.rows = generate(cls.ideas)

    def test_complete_pairs_no_duplicate(self):
        self.assertEqual(len(self.rows), 4000)
        self.assertEqual(len(self.rows),len(set((r['recommendation_id'],r['requested_occasion'],r['requested_style']) for r in self.rows)))

    def test_ids_refer_to_existing_records(self):
        ids = {i['recommendation_id'] for i in self.ideas}
        self.assertEqual({r['recommendation_id'] for r in self.rows},ids)

    def test_row_schema(self):
        self.assertTrue(all(tuple(r.keys())==CSV_COLUMNS for r in self.rows))

    def test_each_idea_has_exact_positive(self):
        for i in self.ideas:
            row=make_row(i,i['occasion'],i['style'])
            self.assertEqual(row['relevance_label'],2)
            self.assertIn((i['recommendation_id'],i['occasion'],i['style']),
                {(r['recommendation_id'],r['requested_occasion'],r['requested_style']) for r in self.rows})

    def test_relevance_classes_present(self):
        self.assertEqual(set(r['relevance_label'] for r in self.rows),{0,1,2})

    def test_determinism(self):
        self.assertEqual(self.rows, generate(self.ideas))
        self.assertNotEqual(self.rows[:10],generate(self.ideas,17)[:10])

    def test_class_target_counts(self):
        self.assertEqual(dict(collections.Counter(r['relevance_label'] for r in self.rows)),
                         TARGET_LABEL_COUNTS)

    def test_full_size_optional(self):
        full = generate(self.ideas, target_rows=len(self.ideas)*len(OCCASIONS)*len(STYLES))
        self.assertEqual(len(full), 16200)
        self.assertEqual(len({(r['recommendation_id'],r['requested_occasion'],r['requested_style']) for r in full}), 16200)

    def test_invalid_small_sample(self):
        with self.assertRaises(ValueError):
            generate(self.ideas, target_rows=119)

    def test_related_and_unrelated(self):
        i=self.ideas[0]
        self.assertEqual(label_for(make_row(i,i['occasion'],i['style'])),2)
        self.assertEqual(make_row(i,'home','elegant')['relevance_label'],0)

if __name__ == '__main__': unittest.main()
