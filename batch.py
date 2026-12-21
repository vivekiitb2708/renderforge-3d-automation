"""Render a catalogue of static products and build one client archive."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from time import monotonic
from zipfile import ZipFile

from deliver import deliver
from finishes import FINISHES
from renderforge import plan, render


def catalogue(source, settings, out):
    shots = plan(settings)
    if len(shots) < 2 or settings['size'] % 2:
        raise ValueError('Use at least two views and an even size for video')
    rows = json.loads(source.read_text(encoding='utf8'))
    if not isinstance(rows, list) or not rows:
        raise ValueError('Expected a nonempty list of products')
    seen = set()
    jobs = {}
    for index, row in enumerate(rows, 1):
        if not isinstance(row, dict) or row.keys() - {'sku', 'model', 'material', 'finish'}:
            raise ValueError(f'Invalid fields in row {index}')
        sku = row.get('sku')
        if (not isinstance(sku, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', sku)
                or sku.lower() in seen or re.fullmatch(r'con|prn|aux|nul|com[0-9]|lpt[0-9]', sku, re.I)):
            raise ValueError(f'Invalid or duplicate SKU in row {index}')
        seen.add(sku.lower())
        job = dict(settings, shots=shots, output=str(out.resolve() / sku))
        model = row.get('model')
        if not isinstance(model, str) or not model:
            raise ValueError(f'{sku}: specify a GLB or @camera')
        if model != '@camera':
            path = (source.parent / model).resolve()
            if path.suffix.lower() != '.glb' or not path.is_file():
                raise ValueError(f'{sku}: missing or invalid GLB')
            job['model'] = str(path)
        if 'material' in row or 'finish' in row:
            material, name = row.get('material'), row.get('finish')
            if (not isinstance(material, str) or not material.strip()
                    or not isinstance(name, str) or name not in FINISHES):
                raise ValueError(f'{sku}: supply material and one of {list(FINISHES)}')
            job['override'] = dict(material=material, finish=name, values=FINISHES[name])
        jobs[sku] = job
    return jobs


def combine(out, jobs):
    staging = out / 'catalogue.tmp'
    with ZipFile(staging, 'x') as archive:
        for sku, job in jobs.items():
            folder = Path(job['output'])
            with ZipFile(folder / 'delivery.zip') as package:
                for name in ['turntable.mp4', 'angles.json', *(s['file'] for s in job['shots'])]:
                    with package.open(name) as src, archive.open(f'{sku}/{name}', 'w', force_zip64=True) as dst:
                        shutil.copyfileobj(src, dst)
    staging.rename(out / 'catalogue.zip')


def run(jobs, out, blender, seconds, quality_gate=False):
    if type(seconds) is not int or not 1 <= seconds <= 30:
        raise ValueError('Duration must be 1–30 whole seconds')
    if quality_gate:
        from quality import write_report
    out.mkdir(parents=True, exist_ok=False)
    start = monotonic()
    results = []
    for sku, job in jobs.items():
        before = monotonic()
        record = dict(sku=sku, finish=job.get('override', {}).get('finish', 'original'))
        if 'ring' in job:
            record.update(finish=job['ring']['metal'], ring=job['ring'])
        try:
            render(job, blender)
            package = deliver(Path(job['output']), seconds)
            record.update(status='ok', frames=len(job['shots']), bytes=package.stat().st_size)
        except (OSError, ValueError, subprocess.CalledProcessError) as exc:
            record.update(status='failed', error=str(exc))
        record['elapsed_seconds'] = round(monotonic() - before, 3)
        results.append(record)
        print(sku, record['status'], flush=True)
    failed = sum(r['status'] == 'failed' for r in results)
    report = dict(products=results, failed=failed, completed=len(results)-failed,
                  frames=sum(r.get('frames', 0) for r in results), packaged=False)
    try:
        if quality_gate:
            (out / 'report.json').write_text(json.dumps(report), encoding='utf8')
            audit = write_report(out, out / 'review')
            report['quality_flags'] = audit['flagged']
        if not failed and not report.get('quality_flags'):
            combine(out, jobs)
            report['packaged'] = True
    finally:
        report['elapsed_seconds'] = round(monotonic() - start, 3)
        (out / 'report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf8')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('catalogue', type=Path)
    parser.add_argument('config', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--blender', default='blender')
    parser.add_argument('--seconds', type=int, choices=range(1, 31), default=4)
    parser.add_argument('--quality-gate', action='store_true',
                        help='Audit PNGs and hold the combined ZIP on flags')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    settings = json.loads(args.config.read_text(encoding='utf8'))
    jobs = catalogue(args.catalogue, settings, args.out)
    print(f"{len(jobs)} spins, {len(jobs)*settings['views']} frames, "
          f"{settings['views']/args.seconds:g} fps", flush=True)
    if args.dry_run:
        return
    for tool in (args.blender, 'ffmpeg'):
        if not shutil.which(tool):
            parser.error(f'Executable missing: {tool}')
    result = run(jobs, args.out, args.blender, args.seconds, args.quality_gate)
    if result['failed']:
        sys.exit(f"Failed products: {result['failed']}. Review report.json")
    if result.get('quality_flags'):
        print('Combined ZIP held. See', args.out / 'review/index.html', file=sys.stderr)
        sys.exit(2)
    print(args.out / 'catalogue.zip')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as exc:
        sys.exit(f'Batch failed: {exc}')
