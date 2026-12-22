"""Local RenderForge order desk. Start with python orders.py."""
from payments import Checkout, usd
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import struct
import time
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

ROOT = Path(__file__).resolve().parent
LIMIT = 25 * 1024 * 1024
PUBLIC = 'id, package, products, finishes, status, cents, terms, revision, updated'
MOVES = {
    'Received': {'Quoted', 'Closed'},
    'Quoted': {'Quoted', 'Closed'},
    'Changes requested': {'Quoted', 'Closed'},
    'Approved': {'Rendering', 'Queued'},
    'Queued': {'Paused'},
    'Paused': {'Queued', 'Rendering'},
    'Processing': {'Failed'},
    'Failed': {'Queued', 'Rendering'},
    'Review': {'Ready', 'Queued'},
    'Rendering': {'Ready'},
    'Ready': {'Delivered'},
}


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def validate_glb(data):
    """Restrict intake to a simple embedded GLB 2 profile. Never execute input."""
    if len(data) > LIMIT:
        raise HTTPException(413, 'Model exceeds 25 MiB')
    try:
        magic, version, length, size, kind = struct.unpack_from('<4sIII4s', data)
        end = 20 + size
        if (magic != b'glTF' or version != 2 or length != len(data) or
                kind != b'JSON' or size % 4 or size > 4*1024*1024):
            raise ValueError
        doc = json.loads(data[20:end].decode('utf8'))
        n, tag = struct.unpack_from('<I4s', data, end)
        buffers = doc['buffers']
        if (tag != b'BIN\0' or not n or n % 4 or end+8+n != length or
                doc['asset']['version'] != '2.0' or len(buffers) != 1 or
                not 0 < buffers[0]['byteLength'] <= n or n-buffers[0]['byteLength'] > 3 or
                not doc['meshes'][0]['primitives'] or
                any('uri' in item for item in buffers + doc.get('images', []))):
            raise ValueError
    except (struct.error, ValueError, KeyError, TypeError, IndexError, RecursionError):
        raise HTTPException(400, 'Use a GLB 2 model with embedded mesh data and no external files')


class Update(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    revision: int = Field(ge=1)
    status: str
    cents: int | None = Field(default=None, ge=1, le=100_000_000)
    terms: str = Field(default='', max_length=600)


def create_app(storage, admin_key, checkout=None):
    checkout = checkout or Checkout(os.environ.get('RF_CHECKOUT','demo'))
    storage = Path(storage).resolve()
    if not admin_key or len(admin_key) < 24:
        raise ValueError('Use an operator key of at least 24 characters')
    if any(storage.is_relative_to(ROOT / name) for name in ('docs', 'portal')):
        raise ValueError('Keep order data outside web folders')
    storage.mkdir(parents=True, exist_ok=True, mode=0o700)
    database = storage / 'orders.sqlite3'

    @contextmanager
    def connect():
        db = sqlite3.connect(database)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS invites (
            digest TEXT PRIMARY KEY, expires INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS orders (
            id TEXT PRIMARY KEY, secret TEXT, email TEXT, package TEXT,
            products INTEGER, finishes INTEGER, notes TEXT, model BLOB,
            status TEXT, cents INTEGER, terms TEXT, revision INTEGER, updated TEXT);
        CREATE TABLE IF NOT EXISTS billing (
            oid TEXT PRIMARY KEY, ref TEXT UNIQUE NOT NULL, cents INTEGER NOT NULL,
            provider TEXT NOT NULL, remote TEXT UNIQUE, url TEXT, paid TEXT, receipt TEXT UNIQUE);
        CREATE TABLE IF NOT EXISTS results (
            order_id TEXT PRIMARY KEY, attempt INTEGER NOT NULL, flags INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS events (
            order_id TEXT, revision INTEGER, status TEXT, cents INTEGER,
            terms TEXT, updated TEXT, PRIMARY KEY(order_id,revision));
        """)

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=['127.0.0.1', 'localhost', 'testserver'])

    @app.middleware('http')
    async def boundary(request: Request, call_next):
        if request.method in ('POST', 'PATCH'):
            size = request.headers.get('content-length', '')
            if not size.isdecimal() or len(size) > 10 or int(size) > LIMIT + 65536:
                return Response('Missing length or request too large', status_code=413)
            if request.headers.get('x-renderforge') != 'desk':
                return Response(status_code=403)
        if request.method == 'POST' and request.url.path.rstrip('/') == '/api/orders':
            request.state.invitation = invitation_digest(request)
            with connect() as db:
                ok = db.execute('SELECT 1 FROM invites WHERE digest=? AND expires>?',
                                (request.state.invitation, int(time.time()))).fetchone()
            if not ok:
                return Response('{"detail":"A valid unused invitation is required."}',
                                status_code=401, media_type='application/json')
        response = await call_next(request)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'no-referrer'
        if request.url.path.startswith(('/api/', '/desk')):
            response.headers['Cache-Control'] = 'no-store'
            response.headers['Content-Security-Policy'] = (
                "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        return response

    def auth(request, digest=None):
        header = request.headers.get('authorization', '')
        token = header.removeprefix('Bearer ').encode()
        expected = digest.encode() if digest else admin_key.encode()
        actual = hashlib.sha256(token).hexdigest().encode() if digest else token
        if not header.startswith('Bearer ') or not secrets.compare_digest(actual, expected):
            raise HTTPException(401, 'Check your access key')

    def invitation_digest(request):
        header = request.headers.get('authorization','')
        token = header[7:] if header.startswith('Bearer ') else ''
        return hashlib.sha256(token.encode()).hexdigest()

    @app.post('/api/admin/invitations', status_code=201)
    def issue(request: Request):
        auth(request)
        token = secrets.token_urlsafe(32)
        ts = int(time.time())
        with connect() as db:
            db.execute('DELETE FROM invites WHERE expires<=?', (ts,))
            db.execute('INSERT INTO invites VALUES (?,?)',
                       (hashlib.sha256(token.encode()).hexdigest(), ts+86400))
        return dict(invitation=token, expires=ts+86400)

    @app.post('/api/admin/{oid}/rotate')
    def rotate(oid: str, request: Request):
        auth(request)
        replacement = secrets.token_urlsafe(32)
        with connect() as db:
            changed = db.execute('UPDATE orders SET secret=? WHERE id=?',
                                 (hashlib.sha256(replacement.encode()).hexdigest(), oid))
            if not changed.rowcount:
                raise HTTPException(404, 'Order not found')
        return dict(id=oid, key=replacement)

    def event(db, oid):
        db.execute('INSERT INTO events SELECT id,revision,status,cents,terms,updated '
                   'FROM orders WHERE id=?', (oid,))

    def customer(db, oid, request):
        row = db.execute(f'SELECT {PUBLIC},secret FROM orders WHERE id=?', (oid,)).fetchone()
        auth(request, row['secret'] if row else 'invalid')
        return {k: row[k] for k in row.keys() if k != 'secret'}

    def billing(db, oid):
        row = db.execute('SELECT provider,remote,paid FROM billing WHERE oid=?',(oid,)).fetchone()
        if row:
            return dict(provider=row['provider'], started=bool(row['remote']), paid=bool(row['paid']))

    def authorized_bill(db, oid, request):
        order = customer(db, oid, request)
        bill = db.execute('SELECT * FROM billing WHERE oid=?',(oid,)).fetchone()
        if not bill or bill['cents'] != order['cents']:
            raise HTTPException(409, 'A matching approved quote is required')
        return order, bill

    @app.post('/api/orders/{oid}/checkout')
    def start_checkout(oid: str, request: Request):
        with connect() as db:
            order, bill = authorized_bill(db, oid, request)
            if order['status']!='Approved' or bill['paid'] or bill['provider']!=checkout.mode:
                raise HTTPException(409, 'Checkout unavailable for this order or mode')
            if bill['remote']:
                return dict(url=bill['url'])
        remote, url = checkout.start(bill['ref'],bill['cents'])
        with connect() as db:
            db.execute('UPDATE billing SET remote=?,url=? WHERE oid=? AND remote IS NULL',
                       (remote,url,oid))
            saved = db.execute('SELECT url FROM billing WHERE oid=?',(oid,)).fetchone()
            return dict(url=saved['url'])

    @app.post('/api/orders/{oid}/verify')
    def verify_checkout(oid: str, request: Request):
        with connect() as db:
            order, bill = authorized_bill(db, oid, request)
            if bill['paid']:
                return dict(verified=True)
            if not bill['remote'] or bill['provider']!=checkout.mode or order['status']!='Approved':
                raise HTTPException(409, 'Start checkout in the original sandbox mode first')
        receipt = checkout.verify(bill['ref'],bill['cents'],bill['remote'])
        if receipt is None:
            raise HTTPException(409, 'Payment is pending. Complete sandbox checkout and retry.')
        with connect() as db:
            try:
                db.execute('UPDATE billing SET paid=?,receipt=? WHERE oid=? AND paid IS NULL',
                           (now(),receipt,oid))
            except sqlite3.IntegrityError:
                raise HTTPException(409, 'Payment reference already used')
        return dict(verified=True)

    @app.get('/api/orders/{oid}/invoice')
    def invoice(oid: str, request: Request):
        with connect() as db:
            order, bill = authorized_bill(db, oid, request)
            if not bill['paid']:
                raise HTTPException(409, 'Verify sandbox payment first')
        text = '\n'.join(['RENDERFORGE   /   TEST INVOICE', 'Simulation only. No real funds or tax credit.',
                          '', 'Reference  '+bill['ref'], 'Order  '+oid, 'Date  '+bill['paid'],
                          'Provider  '+bill['provider'], 'Transaction  '+bill['receipt'],
                          'Service  '+order['package'], f"Products  {order['products']}",
                          f"Finishes per product  {order['finishes']}", 'Terms  '+order['terms'],
                          '', 'Test total  USD '+usd(bill['cents']), 'Test balance  USD 0.00'])
        return Response(text, media_type='text/plain',
                        headers={'Content-Disposition':f'attachment; filename="test-{oid}.txt"'})

    @app.post('/api/orders', status_code=201)
    def submit(request: Request, email: str = Form(max_length=200), package: Literal['Proof pair','Catalogue','Product spin'] = Form(),
               products: int = Form(ge=1, le=100), finishes: int = Form(ge=1, le=20),
               notes: str = Form('', max_length=600), model: UploadFile = File()):
        if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email):
            raise HTTPException(400, 'Enter a contact email')
        if not (model.filename or '').lower().endswith('.glb'):
            raise HTTPException(400, 'Choose a .glb file')
        data = model.file.read(LIMIT+1)
        validate_glb(data)
        oid, token = secrets.token_hex(8), secrets.token_urlsafe(32)
        with connect() as db:
            used = db.execute('DELETE FROM invites WHERE digest=? AND expires>?',
                              (invitation_digest(request), int(time.time())))
            if used.rowcount != 1:
                raise HTTPException(401, 'Invitation unavailable')
            db.execute("INSERT INTO orders VALUES(?,?,?,?,?,?,?,?,'Received',NULL,'',1,?)",
                       (oid, hashlib.sha256(token.encode()).hexdigest(), email, package,
                        products, finishes, notes, data, now()))
            event(db, oid)
        return dict(id=oid, key=token)

    @app.get('/api/orders/{oid}')
    def track(oid: str, request: Request):
        with connect() as db:
            result = customer(db, oid, request)
            result['billing'] = billing(db,oid)
            result['download'] = result['status'] == 'Delivered' and bool(db.execute(
                'SELECT 1 FROM results WHERE order_id=?', (oid,)).fetchone())
            result['history'] = [dict(r) for r in db.execute(
                'SELECT revision,status,cents,terms,updated FROM events WHERE order_id=? ORDER BY revision',
                (oid,))]
            return result

    @app.get('/api/admin')
    def dashboard(request: Request):
        auth(request)
        with connect() as db:
            return [dict(r,billing=billing(db,r['id'])) for r in db.execute(
                f'SELECT {PUBLIC},email,notes,(SELECT flags FROM results WHERE order_id=orders.id) '
                'AS flags FROM orders ORDER BY updated DESC')]

    @app.get('/api/admin/{oid}/model')
    def download(oid: str, request: Request):
        auth(request)
        with connect() as db:
            row = db.execute('SELECT model FROM orders WHERE id=?', (oid,)).fetchone()
            if not row:
                raise HTTPException(404, 'Order not found')
            return Response(row[0], media_type='application/octet-stream',
                            headers={'Content-Disposition': f'attachment; filename="{oid}.glb"'})

    @app.get('/api/{role}/{oid}/result')
    def result_file(role: Literal['admin','orders'], oid: str, request: Request):
        with connect() as db:
            if role == 'admin':
                auth(request)
            elif customer(db, oid, request)['status'] != 'Delivered':
                raise HTTPException(409, 'Awaiting release')
            row = db.execute('SELECT attempt FROM results WHERE order_id=?', (oid,)).fetchone()
            if not row:
                raise HTTPException(404, 'No render package')
            path = storage / 'results' / oid / f"{row['attempt']}.zip"
            if not path.is_file():
                raise HTTPException(404, 'Package unavailable')
            return FileResponse(path, filename=f'{oid}.zip', media_type='application/zip')

    @app.patch('/api/orders/{oid}')
    def change(oid: str, update: Update, request: Request):
        with connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if update.status in ('Approved', 'Changes requested'):
                row = customer(db, oid, request)
                allowed = row['status'] == 'Quoted'
            else:
                auth(request)
                row = db.execute(f'SELECT {PUBLIC} FROM orders WHERE id=?', (oid,)).fetchone()
                if not row:
                    raise HTTPException(404, 'Order not found')
                allowed = update.status in MOVES.get(row['status'], set())
            if not allowed or row['revision'] != update.revision:
                raise HTTPException(409, 'Order changed or transition unavailable. Refresh first.')
            if update.status == 'Approved':
                db.execute('INSERT INTO billing (oid,ref,cents,provider) VALUES(?,?,?,?)',
                           (oid,secrets.token_hex(14),row['cents'],checkout.mode))
            if update.status in ('Queued','Rendering'):
                bill = db.execute('SELECT * FROM billing WHERE oid=?',(oid,)).fetchone()
                if not bill or not bill['paid'] or bill['cents']!=row['cents'] or bill['provider']!=checkout.mode:
                    raise HTTPException(409,'Verify payment in the active test mode before rendering')
            if update.status == 'Queued':
                if row['products'] != 1 or row['finishes'] != 1:
                    raise HTTPException(409, 'Use manual rendering for multiple products or finishes')
                db.execute('DELETE FROM results WHERE order_id=?', (oid,))
            if update.status in ('Ready', 'Delivered'):
                result = db.execute('SELECT attempt FROM results WHERE order_id=?', (oid,)).fetchone()
                if result and not (storage / 'results' / oid / f"{result['attempt']}.zip").is_file():
                    raise HTTPException(409, 'Render package missing')
            cents, terms = row['cents'], row['terms']
            if update.status == 'Quoted':
                if not update.cents or not update.terms.strip():
                    raise HTTPException(400, 'Enter a positive price and quote terms')
                cents, terms = update.cents, update.terms.strip()
            elif update.cents is not None or update.terms:
                raise HTTPException(400, 'Only a new quote can set terms')
            db.execute('UPDATE orders SET status=?,cents=?,terms=?,updated=?,revision=revision+1 WHERE id=?',
                       (update.status, cents, terms, now(), oid))
            event(db, oid)
        return {'status': update.status}

    @app.get('/')
    def home():
        page = (ROOT / 'docs/index.html').read_text(encoding='utf8')
        return HTMLResponse(page.replace('<nav>', '<nav><a href="/desk/">Order desk</a>'))

    app.mount('/desk', StaticFiles(directory=ROOT / 'portal', html=True))
    app.mount('/', StaticFiles(directory=ROOT / 'docs', html=True))
    return app


if __name__ == '__main__':
    import uvicorn
    key = os.environ.get('RENDERFORGE_ADMIN_KEY')
    if not key:
        key = secrets.token_urlsafe(32)
        print('Temporary local operator key (keep private):', key, flush=True)
    host = '0.0.0.0' if os.environ.get('RF_CONTAINER') == '1' else '127.0.0.1'
    uvicorn.run(create_app(Path.home() / '.renderforge', key), host=host,
                port=8765, access_log=False)
