import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

from batch import run
from quality import audit, write_report
from renderforge import plan
from tests.quality_demo import fixture


def create_job(job, blender=None):
    folder = Path(job['output'])
    folder.mkdir(parents=True)
    (folder / 'manifest.json').write_text(json.dumps(job))
    for shot in job['shots']:
        Image.new('RGB', (128, 128), 'gray').save(folder / shot['file'])


class QualityTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.job = dict(views=2, size=128, start=0, samples=1)
        self.job.update(shots=plan(self.job), output=str(self.root / 'run' / 'sample'))

    def test_controlled_defects(self):
        fixture(self.root)
        result = write_report(self.root, self.root / 'review')
        flags = [r['flags'] for r in result['rows']]
        self.assertEqual(flags, [[], ['possible blur'], ['high noise'], ['underexposed'],
                                 ['overexposed'], ['possible empty scene'],
                                 ['duplicate of view_000.png']] + [[]]*5)
        page = (self.root / 'review/index.html').read_text(encoding='utf8')
        self.assertEqual(page.count('data:image/jpeg'), 12)
        self.assertNotIn(str(self.root), page)

    def test_absent_and_corrupt(self):
        create_job(self.job)
        folder = Path(self.job['output'])
        (folder / 'view_000.png').unlink()
        (folder / 'view_001.png').write_bytes(b'bad')
        result = write_report(folder, self.root / 'review', False)
        self.assertEqual(result['flagged'], 2)
        for row in result['rows']:
            self.assertEqual(row['flags'], ['missing or unreadable'])

    def test_dimensions_and_no_thumbnails(self):
        create_job(self.job)
        folder = Path(self.job['output'])
        Image.new('RGB', (64, 64)).save(folder / 'view_000.png')
        report = write_report(folder, self.root / 'review', False)
        self.assertEqual(report['rows'][0]['flags'], ['wrong size'])
        self.assertNotIn('data:image', (self.root / 'review/index.html').read_text(encoding='utf8'))

    def test_manifest_path_substitution(self):
        self.job['shots'][0]['file'] = '../secret.png'
        (self.root / 'manifest.json').write_text(json.dumps(self.job))
        self.assertEqual(audit(self.root, None)['rows'][0]['flags'], ['missing or invalid manifest'])

    def test_failed_batch_entry(self):
        data = dict(products=[dict(sku='failed', status='failed', error='private')])
        (self.root / 'report.json').write_text(json.dumps(data))
        result = audit(self.root, None)
        self.assertEqual(result['flagged'], 1)
        self.assertNotIn('private', json.dumps(result))

    @patch('batch.render', create_job)
    @patch('batch.deliver')
    def test_gate_holds_archive(self, deliver):
        deliver.return_value = Path(__file__)
        out = self.root / 'run'
        result = run({'sample': self.job}, out, 'blender', 4, quality_gate=True)
        self.assertEqual(result['quality_flags'], 2)
        self.assertFalse(result['packaged'])
        self.assertFalse((out / 'catalogue.zip').exists())
        self.assertTrue((out / 'review/index.html').exists())
