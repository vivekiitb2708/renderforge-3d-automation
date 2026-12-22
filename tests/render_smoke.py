"""Run a real Blender job through the API using a generated ring fixture."""
from pathlib import Path
from tempfile import TemporaryDirectory
from io import BytesIO
from zipfile import ZipFile
import sys

from fastapi.testclient import TestClient
from tests.test_orders import ADMIN, invitation, headers
from orders import create_app
from worker import work_once


def smoke(model):
    with TemporaryDirectory() as temp, TestClient(create_app(temp, ADMIN)) as client:
        receipt = client.post('/api/orders', headers=invitation(client),
                              data=dict(email='proof@example.org', package='Proof pair',
                                        products=1, finishes=1),
                              files={'model': ('ring.glb',model.read_bytes())}).raise_for_status().json()
        url = '/api/orders/'+receipt['id']
        def change(revision, status, key=ADMIN, **extra):
            client.patch(url, headers=headers(key), json=dict(revision=revision, status=status,
                                                              **extra)).raise_for_status()
        change(1,'Quoted',cents=2900,terms='Two proofs')
        change(2,'Approved',receipt['key'])
        for action in ('/checkout','/verify'):
            client.post(url+action,headers=headers(receipt['key']),json={}).raise_for_status()
        change(3,'Queued')
        assert work_once(Path(temp)) == 'review'
        assert client.get(url+'/result',headers=headers(receipt['key'])).status_code == 409
        change(6,'Ready')
        change(7,'Delivered')
        content = client.get(url+'/result',headers=headers(receipt['key'])).raise_for_status().content
        with ZipFile(BytesIO(content)) as package:
            assert package.namelist() == ['view_000.png','view_001.png']
            assert package.testzip() is None
        print('Delivered two proof views, ZIP bytes',len(content))


if __name__ == '__main__':
    smoke(Path(sys.argv[1]))
