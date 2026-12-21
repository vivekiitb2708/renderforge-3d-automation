"""Create an illustrative report using controlled faults on camera previews."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

import numpy as np
from PIL import Image, ImageFilter

from quality import write_report
from renderforge import plan


def fixture(root):
    settings = dict(views=12, start=330, size=640, samples=8)
    shots = plan(settings)
    (root / 'manifest.json').write_text(json.dumps(dict(settings, shots=shots)))
    for i, shot in enumerate(shots):
        image = Image.open(f'docs/frames/{i}.webp').convert('RGB')
        if i == 1:
            image = image.filter(ImageFilter.GaussianBlur(9))
        elif i == 2:
            perturb = np.random.default_rng(42).normal(0, 30, (640, 640, 1))
            image = Image.fromarray(np.clip(np.asarray(image)+perturb, 0, 255).astype('uint8'))
        elif i == 3:
            image = image.point(lambda v: v*.08)
        elif i == 4:
            image = image.point(lambda v: 235+v*.075)
        elif i == 5:
            image = Image.new('RGB', image.size, '#bbbaba')
        elif i == 6:
            image = Image.open(root / shots[0]['file'])
        image.save(root / shot['file'])


if __name__ == '__main__':
    with TemporaryDirectory() as temp:
        fixture(Path(temp))
        result = write_report(Path(temp), Path(sys.argv[1]))
        page = Path(sys.argv[1]) / 'index.html'
        page.write_text(page.read_text(encoding='utf8').replace(
            '<h1>', '<p>Demo · Six controlled faults inserted into twelve camera previews.</p><h1>'),
            encoding='utf8')
        print([r['flags'] for r in result['rows']])
