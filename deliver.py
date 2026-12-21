"""Package a completed RenderForge job for client review."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from renderforge import check, plan


def deliver(folder, seconds=4, timeout=None):
    folder = folder.resolve()
    if type(seconds) is not int or not 1 <= seconds <= 30:
        raise ValueError('Duration must be 1–30 whole seconds')
    job = json.loads((folder / 'manifest.json').read_text(encoding='utf8'))
    if not isinstance(job, dict):
        raise ValueError('Expected a RenderForge manifest')
    settings = {key: job.get(key) for key in ('views', 'size', 'samples', 'start')}
    shots = plan(settings)
    if job.get('shots') != shots:
        raise ValueError('Shot list does not match render settings')
    if settings['views'] < 2 or settings['size'] % 2:
        raise ValueError('Video requires at least two views and an even image width')
    for shot in shots:
        check(folder / shot['file'], settings['size'])
    target = folder / 'delivery.zip'
    if target.exists():
        raise FileExistsError('delivery.zip already exists')
    with TemporaryDirectory(dir=folder) as work:
        video = Path(work) / 'turntable.mp4'
        subprocess.run([
            'ffmpeg', '-nostdin', '-v', 'error', '-xerror',
            '-framerate', f"{len(shots)}/{seconds}", '-start_number', '0',
            '-i', 'view_%03d.png', '-frames:v', str(len(shots)),
            '-map_metadata', '-1', '-c:v', 'libx264', '-crf', '17',
            '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(video)
        ], cwd=folder.resolve(), check=True, timeout=timeout)
        archive = Path(work) / 'delivery.zip'
        with ZipFile(archive, 'w') as package:
            for shot in shots:
                package.write(folder / shot['file'], shot['file'])
            package.write(video, video.name)
            package.writestr('angles.json', json.dumps(shots, indent=2))
        archive.replace(target)
    return target


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--seconds', type=int, default=4)
    args = parser.parse_args()
    try:
        print(deliver(args.folder.resolve(), args.seconds))
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f'Delivery failed: {exc}')
