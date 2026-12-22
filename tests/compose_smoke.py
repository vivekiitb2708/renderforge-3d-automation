"""Exercise an actual Compose desk and worker with a generated fixture."""
from io import BytesIO
import os
from pathlib import Path
import sys
from time import monotonic, sleep
from zipfile import ZipFile

import httpx


def run(path):
    with httpx.Client(base_url='http://127.0.0.1:8765/api/', timeout=30, trust_env=False,
                      headers={'X-RenderForge':'desk'}) as client:
        operator = {'Authorization':'Bearer '+os.environ['RENDERFORGE_ADMIN_KEY']}
        invite = client.post('admin/invitations', headers=operator, json={}).raise_for_status().json()
        ticket = client.post('orders', headers={'Authorization':'Bearer '+invite['invitation']}, data=dict(email='ci@example.org', package='Proof pair',
                             products=1, finishes=1), files={'model':('ring.glb',path.read_bytes())}
                             ).raise_for_status().json()
        order = 'orders/'+ticket['id']
        admin = {'Authorization':'Bearer '+os.environ['RENDERFORGE_ADMIN_KEY']}
        customer = {'Authorization':'Bearer '+ticket['key']}

        def move(revision,status,**fields):
            client.patch(order, headers=customer if status=='Approved' else admin,
                         json=dict(status=status,revision=revision,**fields)).raise_for_status()

        move(1,'Quoted',cents=2900,terms='Two proofs')
        move(2,'Approved')
        for action in ('/checkout','/verify'):
            client.post(order+action,headers=customer,json={}).raise_for_status()
        move(3,'Queued')
        end = monotonic()+240
        while monotonic()<end:
            row = client.get(order,headers=customer).raise_for_status().json()
            if row['status'] in ('Review','Failed'):
                break
            sleep(2)
        assert row['status']=='Review', row['status']
        assert client.get(order+'/result',headers=customer).status_code==409
        preview = client.get('admin/'+ticket['id']+'/result',headers=admin).raise_for_status()
        with ZipFile(BytesIO(preview.content)) as package:
            assert package.namelist()==['view_000.png','view_001.png']
            assert package.testzip() is None
        move(6,'Ready')
        move(7,'Delivered')
        assert client.get(order+'/result',headers=customer).raise_for_status().content==preview.content
        print('Verified review, release and customer ZIP from the desk and worker')


if __name__=='__main__':
    run(Path(sys.argv[1]))
