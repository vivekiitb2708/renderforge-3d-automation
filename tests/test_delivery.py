import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from deliver import deliver
from renderforge import plan


class PackageTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.job = dict(size=128, views=2, samples=1, start=30)
        self.job.update(shots=plan(self.job), model='/private/product.glb')
        self.save()

    def save(self):
        (self.root / 'manifest.json').write_text(json.dumps(self.job))

    def test_missing_frame(self):
        with self.assertRaises(FileNotFoundError):
            deliver(self.root)

    def test_unexpected_file(self):
        self.job['shots'][0]['file'] = '../secret.png'
        self.save()
        with self.assertRaises(ValueError):
            deliver(self.root)

    def test_bad_duration(self):
        with self.assertRaises(ValueError):
            deliver(self.root, 0)

    @patch('deliver.check')
    @patch('deliver.subprocess.run')
    def test_contents(self, run, check):
        def encode(command, **kwargs):
            Path(command[-1]).write_bytes(b'video')
        run.side_effect = encode
        for shot in self.job['shots']:
            (self.root / shot['file']).write_bytes(b'image')
        with ZipFile(deliver(self.root)) as archive:
            self.assertEqual(set(archive.namelist()), {
                'angles.json', 'turntable.mp4', 'view_000.png', 'view_001.png'})
            self.assertEqual(json.loads(archive.read('angles.json')), self.job['shots'])
        with self.assertRaises(FileExistsError):
            deliver(self.root)
