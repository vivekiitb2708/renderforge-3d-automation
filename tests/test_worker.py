from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from orders import create_app
from tests.test_orders import ADMIN, invitation, headers, model
from worker import claim, finish, work_once


class WorkerTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.c = TestClient(create_app(self.root, ADMIN))
        self.addCleanup(self.c.close)
        self.submit()

    def submit(self, products=1):
        self.receipt = self.c.post('/api/orders', headers=invitation(self.c),
            data=dict(email='test@example.org', package='Proof pair', products=products, finishes=1),
            files={'model': ('demo.glb', model())}).raise_for_status().json()
        self.url = '/api/orders/'+self.receipt['id']
        self.admin = '/api/admin/'+self.receipt['id']+'/result'
        self.customer = headers(self.receipt['key'])

    def move(self, rev, status, **extra):
        return self.c.patch(self.url, headers=self.customer if status=='Approved' else headers(ADMIN),
                            json=dict(status=status, revision=rev, **extra))

    def approve(self):
        self.move(1, 'Quoted', cents=2900, terms='Proof pair').raise_for_status()
        self.move(2, 'Approved').raise_for_status()
        for action in ('/checkout','/verify'):
            self.c.post(self.url+action,headers=self.customer,json={}).raise_for_status()

    def enqueue(self):
        self.approve()
        self.move(3, 'Queued').raise_for_status()

    def test_operator_and_approval_required(self):
        self.assertEqual(self.move(1, 'Queued').status_code,409)
        self.approve()
        self.assertEqual(self.c.patch(self.url, headers=self.customer,
            json=dict(status='Queued',revision=3)).status_code,401)
        self.assertEqual(work_once(self.root),'idle')
        self.submit(2)
        self.approve()
        self.assertEqual(self.move(3,'Queued').status_code,409)

    def test_one_claim_even_with_two_workers(self):
        self.enqueue()
        with ThreadPoolExecutor(max_workers=2) as pool:
            claims = list(pool.map(claim,[self.root,self.root]))
        self.assertEqual(sum(t is not None for t in claims),1)

    def test_cancel_before_claim(self):
        self.enqueue()
        self.move(4,'Paused').raise_for_status()
        self.assertIsNone(claim(self.root))

    def test_stale_worker_cannot_publish(self):
        self.enqueue()
        first = claim(self.root)
        self.move(5,'Failed').raise_for_status()
        self.move(6,'Queued').raise_for_status()
        second = claim(self.root)
        self.assertFalse(finish(self.root,first,0))
        self.assertTrue(finish(self.root,second,None))
        self.assertEqual(self.c.get(self.url,headers=self.customer).json()['status'],'Failed')

    def test_failure_and_retry(self):
        self.enqueue()
        with patch('worker.process',side_effect=ValueError('test')), self.assertLogs(level='ERROR'):
            self.assertEqual(work_once(self.root),'failed')
        self.move(6,'Queued').raise_for_status()
        self.assertIsNotNone(claim(self.root))

    def test_private_review_and_release(self):
        self.enqueue()
        task = claim(self.root)
        folder = self.root/'results'/task['id']
        folder.mkdir(parents=True)
        (folder/'5.zip').write_bytes(b'private test')
        finish(self.root,task,1)
        self.assertEqual(self.c.get(self.admin,headers=self.customer).status_code,401)
        self.assertEqual(self.c.get(self.admin,headers=headers(ADMIN)).content,b'private test')
        self.assertEqual(self.move(6,'Delivered').status_code,409)
        self.move(6,'Ready').raise_for_status()
        self.assertEqual(self.c.get(self.url+'/result',headers=self.customer).status_code,409)
        self.move(7,'Delivered').raise_for_status()
        self.assertEqual(self.c.get(self.url+'/result',headers=self.customer).content,b'private test')
        self.assertEqual(self.c.get(self.url+'/result',headers=headers('wrong')).status_code,401)
