"""Offline visual review for RenderForge stills and batch outputs."""
import argparse
import base64
import hashlib
from html import escape
from io import BytesIO
import json
from pathlib import Path
import re
import sys

import numpy as np
from PIL import Image, ImageFilter

from renderforge import plan


def measure(image):
    gray = image.convert('L')
    y = np.asarray(gray, dtype=np.float32)
    center = y[1:-1, 1:-1]
    lap = 4*center - y[:-2, 1:-1] - y[2:, 1:-1] - y[1:-1, :-2] - y[1:-1, 2:]
    noise = float(np.median(np.abs(lap)) / 3.016)
    gray.thumbnail((640, 640))
    smooth = np.asarray(gray.filter(ImageFilter.GaussianBlur(1)), dtype=np.float32)
    edge = np.hypot(*np.gradient(smooth))
    detail = float(np.percentile(edge, 99.9))
    spread = float(np.percentile(smooth, 99) - np.percentile(smooth, 1))
    mean = float(y.mean())
    flags = []
    if mean < 24:
        flags.append('underexposed')
    if mean > 236:
        flags.append('overexposed')
    if spread < 12 or (detail < 2 and noise < 4):
        flags.append('possible empty scene')
    elif detail < 10 and not flags:
        flags.append('possible blur')
    if noise > 7:
        flags.append('high noise')
    return {k: round(v, 2) for k, v in dict(mean=mean, spread=spread,
                                            detail=detail, noise=noise).items()}, flags


def inspect(folder, sku, previews):
    job = json.loads((folder / 'manifest.json').read_text(encoding='utf8'))
    if not isinstance(job, dict):
        raise ValueError('Invalid manifest')
    shots = plan({k: job.get(k) for k in ('views', 'size', 'samples', 'start')})
    if job.get('shots') != shots:
        raise ValueError('Invalid shot list')
    seen, rows = {}, []
    for shot in shots:
        row = dict(sku=sku, **shot, flags=[])
        rows.append(row)
        try:
            with Image.open(folder / shot['file'], formats=['PNG']) as src:
                if src.size != (job['size'], job['size']):
                    row['flags'].append('wrong size')
                    continue
                image = src.convert('RGB')
        except (OSError, ValueError, Image.DecompressionBombError):
            row['flags'].append('missing or unreadable')
            continue
        row['metrics'], row['flags'] = measure(image)
        key = hashlib.sha256(image.tobytes()).digest()
        if key in seen:
            row['flags'].append('duplicate of ' + seen[key])
        seen.setdefault(key, shot['file'])
        if previews is not None:
            image.thumbnail((144, 144))
            buf = BytesIO()
            image.save(buf, 'JPEG', quality=78)
            previews[(sku, shot['file'])] = base64.b64encode(buf.getvalue()).decode()
    return rows


def audit(root, previews):
    batch = root / 'report.json'
    if batch.exists():
        report = json.loads(batch.read_text(encoding='utf8'))
        products = report.get('products') if isinstance(report, dict) else None
    else:
        products = [dict(sku='Product', status='ok')]
    if not isinstance(products, list) or not products:
        raise ValueError('No products in batch report')
    rows, seen = [], set()
    for product in products:
        sku = product.get('sku') if isinstance(product, dict) else None
        if (not isinstance(sku, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', sku)
                or sku.lower() in seen):
            raise ValueError('Invalid product identifier')
        seen.add(sku.lower())
        folder = root / sku if batch.exists() else root
        if product.get('status') != 'ok':
            rows.append(dict(sku=sku, file='Job failed', flags=['render failed']))
            continue
        try:
            rows.extend(inspect(folder, sku, previews))
        except (ValueError, OSError):
            rows.append(dict(sku=sku, file='Manifest', flags=['missing or invalid manifest']))
    return dict(products=len(products), frames=sum('angle' in r for r in rows),
                flagged=sum(bool(r['flags']) for r in rows), rows=rows)


def html_report(report, previews):
    cards = []
    for row in sorted(report['rows'], key=lambda r: not r['flags']):
        src = previews.get((row['sku'], row['file']))
        img = f'<img alt="Frame preview" src="data:image/jpeg;base64,{src}">' if src else ''
        label = escape(row['sku'] + ' / ' + row['file'])
        flags = escape(', '.join(row['flags']) or 'No flags')
        values = ' · '.join(f'{k} {v}' for k, v in row.get('metrics', {}).items())
        angle = f"{row['angle']}°" if 'angle' in row else ''
        state = 'review' if row['flags'] else 'clear'
        cards.append(f'<article class="{state}">{img}<div><small>{label} {angle}</small>'
                     f'<h2>{flags}</h2><span>{values}</span></div></article>')
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>RenderForge | Frame review</title>
<style>
body{{font:16px/1.5 system-ui;background:#151617;color:#f5f3ef;max-width:940px;margin:4% auto;padding:20px}}
b,.review h2{{color:#ff895f}}h1{{font-size:clamp(32px,6vw,56px);letter-spacing:-.05em;margin:8px 0}}
p,span,small{{color:#c1c4c7}}article{{display:flex;align-items:center;gap:18px;margin:12px 0;
padding:16px;background:#232527;border-radius:14px;overflow-wrap:anywhere}}
img{{width:min(24%,144px);border-radius:8px}}h2{{font-size:18px;margin:4px 0;color:#93dcc3}}
span{{font-size:13px}}input:checked ~ .clear{{display:none}}label{{cursor:pointer}}
</style><b>RENDERFORGE / FRAME REVIEW</b><h1>{report['flagged']} items to review</h1>
<p>{report['products']} products · {report['frames']} expected frames · Flagged items first</p>
<p>Inspect the original files before delivery. These checks estimate exposure, edge detail,
noise and scene contrast. Repeated views can be intentional.</p>
<input id="filter" type="checkbox"><label for="filter"> Show flagged items only</label>
{''.join(cards)}</html>"""


def write_report(root, out, thumbnails=True):
    previews = {} if thumbnails else None
    report = audit(root, previews)
    out.mkdir(parents=True, exist_ok=False)
    (out / 'quality.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf8')
    (out / 'index.html').write_text(html_report(report, previews or {}), encoding='utf8')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--strict', action='store_true')
    parser.add_argument('--no-previews', action='store_true')
    args = parser.parse_args()
    report = write_report(args.folder, args.out, not args.no_previews)
    print(f"{report['frames']} expected frames, {report['flagged']} items to review")
    if args.strict and report['flagged']:
        sys.exit(2)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as exc:
        sys.exit(f'Quality audit failed: {exc}')
