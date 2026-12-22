import json
import os
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs

import httpx
from fastapi import HTTPException
from fastapi.testclient import TestClient

from orders import create_app
from payments import Checkout
from tests.test_orders import ADMIN, invitation, headers, model


class BillingTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.client = TestClient(create_app(temp.name, ADMIN, Checkout()))
        self.addCleanup(self.client.close)
        result = self.client.post('/api/orders', headers=invitation(self.client),
            data=dict(email='demo@example.org', package='Proof pair', products=1, finishes=1),
            files={'model':('ring.glb',model())}).raise_for_status().json()
        self.path = '/api/orders/'+result['id']
        self.customer = headers(result['key'])

    def move(self, status, revision, **fields):
        return self.client.patch(self.path, headers=self.customer if status=='Approved' else headers(ADMIN),
                                 json=dict(status=status, revision=revision, **fields))

    def approve(self):
        self.move('Quoted', 1, cents=7950, terms='Two proofs').raise_for_status()
        self.move('Approved', 2).raise_for_status()

    def post(self, action, key=None):
        return self.client.post(self.path+'/'+action, headers=key or self.customer, json={})

    def test_payment_gate(self):
        self.assertEqual(self.post('checkout').status_code,409)
        self.approve()
        self.assertEqual(self.post('verify').status_code,409)
        self.post('checkout').raise_for_status()
        for stage in ('Rendering','Queued'):
            self.assertEqual(self.move(stage,3).status_code,409)
        self.assertEqual(self.client.get(self.path+'/invoice',headers=self.customer).status_code,409)
        self.assertEqual(self.post('verify',headers('wrong')).status_code,401)
        self.post('verify').raise_for_status()
        self.move('Queued',3).raise_for_status()

    def test_retries_and_private_invoice(self):
        self.approve()
        for action in ['checkout','checkout','verify','verify']:
            self.post(action).raise_for_status()
        link = self.path+'/invoice'
        self.assertEqual(self.client.get(link,headers=headers(ADMIN)).status_code,401)
        invoice = self.client.get(link, headers=self.customer).raise_for_status().text
        self.assertIn('USD 79.50', invoice)
        self.assertIn('TEST INVOICE', invoice)
        self.assertEqual(self.post('checkout').status_code,409)
        self.assertEqual(invoice,self.client.get(link,headers=self.customer).text)


@patch.dict(os.environ, RF_STRIPE_TEST_KEY='sk_test_fixture', RF_PAYPAL_CLIENT_ID='test',
            RF_PAYPAL_SECRET='test')
class ProviderTests(unittest.TestCase):
    def test_no_live_mode(self):
        with self.assertRaises(ValueError):
            Checkout('live')
        with patch.dict(os.environ, RF_STRIPE_TEST_KEY='sk_live_invalid'), self.assertRaises(ValueError):
            Checkout('stripe')

    def test_stripe(self):
        response = dict(id='cs_test_1',livemode=False,client_reference_id='ref',currency='usd',
                        amount_total=4950,mode='payment',status='complete',payment_status='paid',
                        payment_intent='pi_test',url='https://checkout.stripe.com/c/pay/demo')
        def handle(req):
            self.assertEqual(req.url.host,'api.stripe.com')
            if req.method=='POST':
                self.assertEqual(req.headers['Idempotency-Key'],'ref')
                self.assertEqual(parse_qs(req.content.decode())['line_items[0][price_data][unit_amount]'],['4950'])
            return httpx.Response(200,json=response)
        gateway = Checkout('stripe',httpx.MockTransport(handle))
        remote, _ = gateway.start('ref',4950)
        self.assertEqual(gateway.verify('ref',4950,remote),'pi_test')
        response['payment_status']='unpaid'
        self.assertIsNone(gateway.verify('ref',4950,remote))
        for field, bad in [('amount_total',1),('currency','eur'),('livemode',True),
                           ('client_reference_id','wrong'),('id','cs_test_other')]:
            with patch.dict(response,{field:bad}), self.assertRaises(HTTPException):
                gateway.verify('ref',4950,remote)
        response['url']='https://example.org/'
        with self.assertRaises(HTTPException):
            gateway.start('ref',4950)

    def test_paypal_capture_and_retry(self):
        captures=[]
        amount=dict(currency_code='USD',value='79.50')
        unit=dict(custom_id='ref',amount=amount)
        row=dict(id='ORDER1',intent='CAPTURE',purchase_units=[unit],status='APPROVED')
        def handle(req):
            self.assertEqual(req.url.host,'api-m.sandbox.paypal.com')
            if req.url.path.endswith('/token'):
                return httpx.Response(200,json={'access_token':'token'})
            if req.url.path.endswith('/orders'):
                self.assertEqual(json.loads(req.content)['purchase_units'],[unit])
                return httpx.Response(201,json=dict(id='ORDER1',links=[dict(
                    rel='payer-action',href='https://www.sandbox.paypal.com/checkoutnow?token=ORDER1')]))
            if req.url.path.endswith('/capture'):
                captures.append(req.headers['PayPal-Request-Id'])
                row['status']='COMPLETED'
                unit['payments']={'captures':[dict(amount=amount,status='COMPLETED',id='CAPTURE1')]}
            return httpx.Response(200,json=row)
        gateway=Checkout('paypal',httpx.MockTransport(handle))
        remote,_=gateway.start('ref',7950)
        with self.assertRaises(HTTPException):
            gateway.verify('ref',1,remote)
        self.assertEqual(captures,[])
        for _ in range(2):
            self.assertEqual(gateway.verify('ref',7950,remote),'CAPTURE1')
        self.assertEqual(captures,['cap-ref'])
        unit['payments']['captures'][0]['status']='PENDING'
        with self.assertRaises(HTTPException):
            gateway.verify('ref',7950,remote)

    def test_outage(self):
        gateway=Checkout('stripe',httpx.MockTransport(lambda req:httpx.Response(503)))
        with self.assertRaises(HTTPException) as raised:
            gateway.verify('ref',500,'cs_test_1')
        self.assertEqual(raised.exception.status_code,502)
