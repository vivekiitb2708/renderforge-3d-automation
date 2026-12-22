import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest

from fastapi.testclient import TestClient

from orders import create_app

ADMIN = 'operator-test-only-123456789'
HEAD = {'X-RenderForge': 'desk'}


def model(external=False):
    buf = {'byteLength': 36}
    if external:
        buf['uri'] = 'external.bin'
    doc = dict(asset={'version':'2.0'}, buffers=[buf],
               bufferViews=[dict(buffer=0, byteLength=36)],
               accessors=[dict(bufferView=0, componentType=5126, count=3, type='VEC3',
                               min=[0,0,0], max=[1,1,0])],
               meshes=[{'primitives':[{'attributes':{'POSITION':0}}]}],
               nodes=[dict(mesh=0)], scenes=[dict(nodes=[0])], scene=0)
    data = json.dumps(doc).encode()
    data += b' '*(-len(data)%4)
    return (struct.pack('<4sIII4s', b'glTF', 2, 64+len(data), len(data), b'JSON') + data +
            struct.pack('<I4s9f', 36, b'BIN\0', 0,0,0,1,0,0,0,1,0))


def headers(key):
    return dict(HEAD, Authorization='Bearer '+key)


def invitation(client):
    result = client.post('/api/admin/invitations',headers=headers(ADMIN),json={}).raise_for_status()
    return headers(result.json()['invitation'])


class Orders(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.c = TestClient(create_app(self.root, ADMIN))
        self.addCleanup(self.c.close)
        r = self.submit()
        self.assertEqual(r.status_code, 201, r.text)
        self.url = '/api/orders/'+r.json()['id']
        self.admin = '/api/admin/'+r.json()['id']+'/model'
        self.key = r.json()['key']

    def submit(self, data=None, name='triangle.glb', head=HEAD):
        return self.c.post('/api/orders',headers=invitation(self.c) if head is HEAD else head,
            data=dict(email='studio@example.org', package='Catalogue',products=1,finishes=1),
            files={'model':(name, model() if data is None else data)})

    def change(self,status,revision,key=ADMIN,**kwargs):
        return self.c.patch(self.url,headers=headers(key),
                            json=dict(status=status,revision=revision,**kwargs))

    def test_model_privacy(self):
        self.assertEqual(self.c.get('/api/admin').status_code,401)
        self.assertEqual(self.c.get(self.admin,headers=headers(self.key)).status_code,401)
        self.assertEqual(self.c.get(self.admin,headers=headers(ADMIN)).content,model())
        self.assertEqual(self.c.get('/orders.sqlite3').status_code,404)
        self.assertNotIn('email',self.c.get(self.url,headers=headers(self.key)).json())

    def test_order_isolation(self):
        other=self.submit().json()['key']
        self.assertEqual(self.c.get(self.url,headers=headers(other)).status_code,401)
        self.assertEqual(self.change('Quoted',1,self.key,cents=100,terms='Proof').status_code,401)

    def test_validation(self):
        for data in (b'not a model',model()[:-4],model(True)):
            self.assertEqual(self.submit(data).status_code,400)
        self.assertEqual(self.submit(name='other.zip').status_code,400)
        self.assertEqual(self.submit(head={}).status_code,403)

    def test_quote_version_and_workflow(self):
        self.assertEqual(self.change('Delivered',1).status_code,409)
        self.assertEqual(self.change('Quoted',1,cents=1200,terms='12 views').status_code,200)
        self.assertEqual(self.change('Quoted',2,cents=1300,terms='12 revised views').status_code,200)
        self.assertEqual(self.change('Approved',2,self.key).status_code,409)
        self.assertEqual(self.change('Approved',3,self.key,cents=1).status_code,400)
        self.assertEqual(self.change('Changes requested',3,self.key).status_code,200)
        self.assertEqual(self.change('Quoted',4,cents=1250,terms='Final terms').status_code,200)
        self.assertEqual(self.change('Approved',5,self.key).status_code,200)
        for action in ('/checkout','/verify'):
            self.c.post(self.url+action,headers=headers(self.key),json={}).raise_for_status()
        for n,stage in enumerate(['Rendering','Ready','Delivered'],6):
            self.assertEqual(self.change(stage,n).status_code,200)
        with TestClient(create_app(self.root,'replacement-admin-key-test')) as restarted:
            row=restarted.get(self.url,headers=headers(self.key)).json()
            self.assertEqual((row['status'],row['cents'],len(row['history'])),('Delivered',1250,9))

    def test_invalid_quote(self):
        self.assertEqual(self.change('Quoted',1,cents=1,terms=' ').status_code,400)
        self.assertEqual(self.change('Quoted',1,cents=-1,terms='Proof').status_code,422)
        self.assertEqual(self.change('Closed',1).status_code,200)
        self.assertEqual(self.change('Quoted',2,cents=1,terms='Proof').status_code,409)
