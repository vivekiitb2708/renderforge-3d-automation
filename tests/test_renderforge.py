import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from renderforge import check, plan

CONFIG = json.loads(Path('examples/camera.json').read_text())


class RenderTests(unittest.TestCase):
    def test_wrap(self):
        shots = plan(CONFIG)
        self.assertEqual([s['angle'] for s in shots[:3]], [330, 0, 30])
        self.assertEqual(len(set(s['angle'] for s in shots)), 12)

    def test_single(self):
        self.assertEqual(plan(dict(CONFIG, views=1)), [{'file': 'view_000.png', 'angle': 330}])

    def test_fractional_spacing(self):
        self.assertEqual(plan(dict(CONFIG, views=7, start=0))[1]['angle'], 51.428571)

    def test_invalid_values(self):
        for patch in [dict(size=0), dict(start=360), dict(samples=True),
                      dict(views=121), dict(views=2.5), dict(extra=1)]:
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                plan(dict(CONFIG, **patch))

    def test_missing_fields(self):
        with self.assertRaises(ValueError):
            plan({})

    def test_reject_truncated(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'broken.png'
            path.write_bytes(b'\x89PNG\r\n\x1a\n' + bytes(64))
            with self.assertRaises(ValueError):
                check(path, 128)
