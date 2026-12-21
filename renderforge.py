"""Plan and run a local Blender product shoot."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import sys


def plan(settings):
    limits = {'views': (1, 120), 'start': (0, 359),
              'size': (64, 4096), 'samples': (1, 512)}
    if not isinstance(settings, dict) or settings.keys() != limits.keys():
        raise ValueError('Expected exactly views, start, size and samples')
    for key, (low, high) in limits.items():
        if type(settings[key]) is not int or not low <= settings[key] <= high:
            raise ValueError(f'{key} must be an integer from {low} to {high}')
    return [{'file': f'view_{i:03}.png',
             'angle': round((settings['start']+360*i/settings['views']) % 360, 6)}
            for i in range(settings['views'])]


def check(path, size):
    with path.open('rb') as image:
        header = image.read(24)
        image.seek(-12, 2)
        if (header[:8] != b'\x89PNG\r\n\x1a\n' or
                header[12:24] != b'IHDR'+struct.pack('>II', size, size) or
                image.read() != b'\0\0\0\0IEND\xaeB`\x82'):
            raise ValueError(f'Invalid PNG structure or dimensions in {path}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('config', type=Path)
    parser.add_argument('--model', type=Path, help='Static self-contained GLB')
    parser.add_argument('--out', type=Path, default=Path('renders'))
    parser.add_argument('--blender', default='blender')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    job = json.loads(args.config.read_text(encoding='utf8'))
    job['shots'] = plan(job)
    if args.model:
        if args.model.suffix.lower() != '.glb' or not args.model.is_file():
            parser.error('Provide an existing .glb file')
        job['model'] = str(args.model.resolve())
    out = args.out.resolve()
    job['output'] = str(out)
    if args.dry_run:
        print(json.dumps(job, indent=2))
        return
    render(job, args.blender)


def render(job, blender='blender', timeout=None):
    """Run a planned job and write a manifest only after all frames pass."""
    out = Path(job['output'])
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise ValueError('Choose an empty output directory to protect previous renders')
    subprocess.run([blender, '--background', '--factory-startup',
                    '--python-exit-code', '1', '--python',
                    str(Path(__file__).with_name('studio.py').resolve()),
                    '--', json.dumps(job)], check=True, timeout=timeout)
    for shot in job['shots']:
        check(out / shot['file'], job['size'])
    (out / 'manifest.json').write_text(json.dumps(job, indent=2)+'\n', encoding='utf8')
    print(f"Verified {len(job['shots'])} PNG files in {out}")


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(f'RenderForge failed: {exc}')
