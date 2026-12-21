import json
from itertools import product
from pathlib import Path
import unittest

from jewellery import collection, DESIGNS, METALS, STONES, SETS


class RingTests(unittest.TestCase):
    def setUp(self):
        self.rows = json.loads(Path('examples/collection.json').read_text())
        self.settings = json.loads(Path('examples/lookbook.json').read_text())
        self.out = Path('renders/test')

    def test_all_combinations_have_unique_names(self):
        rows = [dict(design=d, metal=m, stone=s, studio=l)
                for d, m, s, l in product(DESIGNS, METALS, STONES, SETS)]
        jobs = collection(rows, self.settings, self.out)
        self.assertEqual(len(jobs), 108)
        self.assertTrue(all(len(k) <= 64 for k in jobs))

    def test_proof_shot_angles(self):
        jobs = collection(self.rows, self.settings, self.out)
        self.assertEqual(len(jobs), 3)
        for sku, job in jobs.items():
            self.assertEqual(Path(job['output']).name, sku)
            self.assertEqual([s['angle'] for s in job['shots']], [335, 155])

    def test_invalid_descriptions(self):
        row = self.rows[0]
        for rows in [[], [None], [row, row], [row | dict(stone='../secret')],
                     [row | dict(design=None)], [row | dict(studio='unknown')],
                     [row | dict(metal=[])], [row | dict(price=100)]]:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                collection(rows, self.settings, self.out)

    def test_invalid_video_settings(self):
        for patch in [dict(views=1), dict(size=127)]:
            with self.assertRaises(ValueError):
                collection(self.rows, self.settings | patch, self.out)

    def test_no_output_created_by_planning(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as temp:
            out = Path(temp) / 'new'
            collection(self.rows, self.settings, out)
            self.assertFalse(out.exists())
