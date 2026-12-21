"""Plan procedural ring collections for the RenderForge batch pipeline."""
import argparse
import json
from pathlib import Path
import sys

from batch import run
from renderforge import plan

DESIGNS = ('solitaire', 'halo', 'trilogy')
METALS = {'yellow-gold': (.96, .59, .20), 'platinum': (.78, .81, .84),
          'rose-gold': (.97, .52, .37)}
# Artistic linear tints and shader IOR controls, not calibrated material data.
STONES = {'ocean': ((.12, .36, .96), 1.76), 'forest': ((.08, .68, .38), 1.58),
          'berry': ((.94, .08, .19), 1.76), 'ice': ((.99, .99, 1), 2.4)}
SETS = {'ivory': ((.65, .58, .47), .55), 'midnight': ((.009, .016, .034), .23),
        'blush': ((.52, .33, .29), .42)}


def collection(rows, settings, out):
    shots = plan(settings)
    if len(shots) < 2 or settings['size'] % 2:
        raise ValueError('Choose at least two views and an even image size')
    if not isinstance(rows, list) or not rows:
        raise ValueError('Expected a nonempty list of ring specifications')
    options = dict(design=DESIGNS, metal=METALS, stone=STONES, studio=SETS)
    jobs = {}
    for i, row in enumerate(rows, 1):
        if not isinstance(row, dict) or row.keys() != options.keys():
            raise ValueError(f'Row {i} requires exactly {list(options)}')
        for key, choices in options.items():
            if not isinstance(row[key], str) or row[key] not in choices:
                raise ValueError(f'Row {i} requires {key} from {list(choices)}')
        sku = '-'.join(row[k] for k in options)
        if sku in jobs:
            raise ValueError(f'Duplicate design combination in row {i}')
        jobs[sku] = dict(settings, shots=shots, ring=row, output=str(out.resolve() / sku))
    return jobs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('collection', type=Path)
    parser.add_argument('config', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--blender', default='blender')
    parser.add_argument('--quality-gate', action='store_true')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    jobs = collection(json.loads(args.collection.read_text(encoding='utf8')),
                      json.loads(args.config.read_text(encoding='utf8')), args.out)
    print(f'{len(jobs)} products, {sum(len(j["shots"]) for j in jobs.values())} frames')
    if args.dry_run:
        print(*jobs, sep='\n')
        return
    report = run(jobs, args.out, args.blender, 4, args.quality_gate)
    if report['failed']:
        sys.exit('Rendering failed. See report.json')
    if report.get('quality_flags'):
        print('Delivery held. See review/index.html', file=sys.stderr)
        sys.exit(2)
    print(args.out / 'catalogue.zip')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as exc:
        sys.exit(f'Collection failed: {exc}')
