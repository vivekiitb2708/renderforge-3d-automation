"""Decode an exported catalogue and verify its contents against the inputs."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from batch import catalogue
from renderforge import check


def verify(out, jobs, seconds):
    expected = {f"{sku}/{name}" for sku, job in jobs.items()
                for name in ['angles.json', 'turntable.mp4', *(s['file'] for s in job['shots'])]}
    with ZipFile(out / 'catalogue.zip') as archive, TemporaryDirectory() as temp:
        if set(archive.namelist()) != expected or len(archive.namelist()) != len(expected):
            raise ValueError('Unexpected, duplicate or missing files')
        for sku, job in jobs.items():
            if json.loads(archive.read(f'{sku}/angles.json')) != job['shots']:
                raise ValueError(f'{sku}: incorrect angles')
            for name in [*(s['file'] for s in job['shots']), 'turntable.mp4']:
                path = Path(temp) / name
                with archive.open(f'{sku}/{name}') as src, path.open('wb') as dst:
                    shutil.copyfileobj(src, dst)
                if path.suffix == '.png':
                    check(path, job['size'])
            for source in ['view_%03d.png', 'turntable.mp4']:
                subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-i',
                                source, '-f', 'null', '-'], cwd=temp, check=True)
            output = subprocess.check_output([
                'ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_frames',
                '-show_entries', 'stream=codec_name,width,height,nb_read_frames,duration',
                '-of', 'json', 'turntable.mp4'], cwd=temp)
            stream = json.loads(output)['streams'][0]
            if (stream['codec_name'] != 'h264' or int(stream['nb_read_frames']) != job['views']
                    or stream['width'] != job['size'] or stream['height'] != job['size']
                    or abs(float(stream['duration']) - seconds) > .01):
                raise ValueError(f'{sku}: unexpected video properties {stream}')
            print(f"{sku}: {job['views']} PNGs and {seconds}s H.264 verified")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('products', type=Path)
    parser.add_argument('config', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--seconds', default=4, type=int)
    parser.add_argument('--jewellery', action='store_true')
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding='utf8'))
    if args.jewellery:
        from jewellery import collection
        jobs = collection(json.loads(args.products.read_text(encoding='utf8')), config, args.out)
    else:
        jobs = catalogue(args.products, config, args.out)
    verify(args.out, jobs, args.seconds)
