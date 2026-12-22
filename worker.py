"""Claim one trusted, operator-queued order at a time on a single host."""
import argparse
from contextlib import contextmanager
import logging
import os
import shutil
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import time
from zipfile import ZipFile

from deliver import deliver
from orders import now, validate_glb
from quality import write_report
from renderforge import plan, render

PRESETS = {'Proof pair': (2, 512), 'Catalogue': (12, 640), 'Product spin': (96, 1080)}


@contextmanager
def transaction(storage):
    db = sqlite3.connect((storage / 'orders.sqlite3').resolve().as_uri()+'?mode=rw',
                         uri=True, timeout=15)
    db.row_factory = sqlite3.Row
    try:
        with db:
            db.execute('BEGIN IMMEDIATE')
            yield db
    finally:
        db.close()


def advance(db, oid, status):
    db.execute('UPDATE orders SET status=?,revision=revision+1,updated=? WHERE id=?',
               (status, now(), oid))
    db.execute('INSERT INTO events SELECT id,revision,status,cents,terms,updated '
               'FROM orders WHERE id=?', (oid,))


def claim(storage):
    with transaction(storage) as db:
        row = db.execute("SELECT id,revision,package,model FROM orders WHERE status='Queued' "
                         "AND EXISTS (SELECT 1 FROM billing WHERE oid=orders.id AND paid IS NOT NULL "
                         "AND billing.cents=orders.cents AND provider=?) ORDER BY updated,rowid LIMIT 1",
                         (os.environ.get('RF_CHECKOUT','demo'),)).fetchone()
        if row is None:
            return None
        advance(db, row['id'], 'Processing')
        return dict(row, revision=row['revision']+1)


def process(storage, task):
    validate_glb(task['model'])
    views, size = PRESETS[task['package']]
    settings = dict(views=views, start=330, size=size, samples=32)
    with TemporaryDirectory(prefix='rf-') as tmp:
        path = Path(tmp)
        model = path / 'product.glb'
        model.write_bytes(task['model'])
        frames = path / 'frames'
        render(dict(settings, shots=plan(settings), output=str(frames), model=str(model)),
               timeout=14400)
        report = write_report(frames, path / 'review', thumbnails=False)
        if task['package'] == 'Product spin':
            archive = deliver(frames, timeout=900)
        else:
            archive = path / 'stills.zip'
            with ZipFile(archive, 'w') as package:
                for shot in plan(settings):
                    package.write(frames / shot['file'], shot['file'])
        folder = storage / 'results' / task['id']
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        target = folder / f"{task['revision']}.zip"
        with archive.open('rb') as src, target.open('xb') as dst:
            shutil.copyfileobj(src, dst)
        return report['flagged']


def finish(storage, task, flags):
    with transaction(storage) as db:
        row = db.execute('SELECT status,revision FROM orders WHERE id=?', (task['id'],)).fetchone()
        if not row or row['status'] != 'Processing' or row['revision'] != task['revision']:
            return False
        if flags is not None:
            db.execute('INSERT OR REPLACE INTO results VALUES(?,?,?)',
                       (task['id'], task['revision'], flags))
        advance(db, task['id'], 'Review' if flags is not None else 'Failed')
        return True


def work_once(storage):
    task = claim(storage)
    if not task:
        return 'idle'
    try:
        flags = process(storage, task)
    except Exception:
        logging.exception('Job %s failed', task['id'])
        flags = None
    if not finish(storage, task, flags):
        return 'superseded'
    return 'review' if flags is not None else 'failed'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    storage = Path.home() / '.renderforge'
    for name in ('RENDERFORGE_ADMIN_KEY','RF_STRIPE_TEST_KEY','RF_PAYPAL_CLIENT_ID','RF_PAYPAL_SECRET'):
        os.environ.pop(name, None)
    while True:
        try:
            result = work_once(storage)
        except sqlite3.OperationalError:
            if args.once:
                raise
            logging.exception('Order database unavailable')
            time.sleep(10)
            continue
        if result != 'idle' or args.once:
            print(result, flush=True)
        if args.once:
            raise SystemExit(1 if result == 'failed' else 0)
        if result == 'idle':
            time.sleep(3)
