from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from orders import create_app
from tests.test_orders import ADMIN, HEAD, headers, invitation, model


class InviteTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.client = TestClient(create_app(tmp.name, ADMIN))
        self.addCleanup(self.client.close)

    def submit(self, key, content=None):
        return self.client.post('/api/orders', headers=key,
            data=dict(email='pilot@example.org', package='Proof pair', products=1, finishes=1),
            files={'model':('pilot.glb',model() if content is None else content)})

    def test_auth_and_reuse(self):
        self.assertEqual(self.submit(HEAD).status_code,401)
        self.assertEqual(self.client.post('/api/admin/invitations',headers=HEAD,json={}).status_code,401)
        key = invitation(self.client)
        self.assertEqual(self.submit(key,b'bad').status_code,400)
        self.assertEqual(self.submit(key).status_code,201)
        self.assertEqual(self.submit(key).status_code,401)

    def test_concurrent_use(self):
        key = invitation(self.client)
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(self.submit,[key,key]))
        self.assertEqual(sorted(r.status_code for r in responses),[201,401])

    def test_expiry(self):
        with patch('orders.time.time',return_value=100000):
            key = invitation(self.client)
        self.assertEqual(self.submit(key).status_code,401)

    def test_receipt_replacement(self):
        row = self.submit(invitation(self.client)).json()
        route = '/api/admin/'+row['id']+'/rotate'
        original = headers(row['key'])
        self.assertEqual(self.client.post(route,headers=original,json={}).status_code,401)
        fresh = self.client.post(route,headers=headers(ADMIN),json={}).raise_for_status().json()
        order = '/api/orders/'+row['id']
        self.assertEqual(self.client.get(order,headers=original).status_code,401)
        self.assertEqual(self.client.get(order,headers=headers(fresh['key'])).status_code,200)
