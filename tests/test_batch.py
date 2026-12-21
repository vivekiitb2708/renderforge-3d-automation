import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from batch import catalogue, run


class BatchTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.out = self.base / 'output'
        self.settings = dict(views=2, start=0, size=128, samples=1)
        self.rows = [dict(sku='A', model='@camera'),
                     dict(sku='B', model='@camera', material='Body', finish='brass')]

    def load(self):
        path = self.base / 'products.json'
        path.write_text(json.dumps(self.rows))
        return catalogue(path, self.settings, self.out)

    def test_unsafe_skus(self):
        for name in ['a', 'A', '', 'CON', '../outside', 'bad/sku', 'bad\\sku', '.']:
            self.rows[1]['sku'] = name
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.load()

    def test_material_required(self):
        del self.rows[1]['material']
        with self.assertRaises(ValueError):
            self.load()

    def test_unknown_finish(self):
        self.rows[1]['finish'] = 'missing'
        with self.assertRaises(ValueError):
            self.load()

    def test_model_relative_to_catalogue(self):
        self.rows[0]['model'] = 'model.glb'
        with self.assertRaises(ValueError):
            self.load()
        self.assertFalse(self.out.exists())
        path = self.base / 'model.glb'
        path.touch()
        jobs = self.load()
        self.assertEqual(jobs['A']['model'], str(path.resolve()))
        self.assertNotIn('override', jobs['A'])
        self.assertEqual(jobs['B']['override']['finish'], 'brass')

    def test_existing_output_protected(self):
        self.out.mkdir()
        with self.assertRaises(FileExistsError):
            run(self.load(), self.out, 'blender', 4)

    def test_invalid_video_settings(self):
        for settings in [dict(views=1), dict(size=127)]:
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                catalogue(Path('examples/catalogue.json'), self.settings | settings, self.out)

    @staticmethod
    def package(folder, seconds):
        folder.mkdir()
        path = folder / 'delivery.zip'
        with ZipFile(path, 'w') as archive:
            for name in ['turntable.mp4', 'angles.json', 'view_000.png',
                         'view_001.png', 'private.txt']:
                archive.writestr(name, 'mock')
        return path

    @patch('batch.render')
    def test_failure_continues(self, render):
        render.side_effect = [ValueError('broken model'), None]
        with patch('batch.deliver', self.package):
            report = run(self.load(), self.out, 'blender', 4)
        self.assertEqual((report['failed'], report['completed']), (1, 1))
        self.assertTrue((self.out / 'B/delivery.zip').exists())
        self.assertFalse((self.out / 'catalogue.zip').exists())
        self.assertEqual(report, json.loads((self.out / 'report.json').read_text()))

    @patch('batch.render')
    def test_client_archive(self, render):
        with patch('batch.deliver', self.package):
            report = run(self.load(), self.out, 'blender', 4)
        self.assertEqual(report['frames'], 4)
        with ZipFile(self.out / 'catalogue.zip') as archive:
            self.assertEqual(len(archive.namelist()), 8)
            self.assertIn('A/turntable.mp4', archive.namelist())
            self.assertFalse(any('private' in p for p in archive.namelist()))
