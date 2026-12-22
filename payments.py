"""Test-only hosted checkout adapters. No production payment mode."""
import os
import re
from urllib.parse import urlsplit

import httpx
from fastapi import HTTPException

STRIPE = 'https://api.stripe.com/v1/checkout/sessions'
PAYPAL = 'https://api-m.sandbox.paypal.com'
RETURN = 'http://127.0.0.1:8765/desk/return.html'


def usd(cents):
    return f'{cents//100}.{cents%100:02d}'


def require(ok):
    if not ok:
        raise HTTPException(502, 'Unexpected sandbox response. Payment remains unverified.')


class Checkout:
    def __init__(self, mode='demo', transport=None):
        if mode not in ('demo', 'stripe', 'paypal'):
            raise ValueError('Choose demo, stripe or paypal for RF_CHECKOUT')
        self.mode = mode
        self.transport = transport
        if mode == 'stripe':
            self.key = os.getenv('RF_STRIPE_TEST_KEY', '')
            if not self.key.startswith('sk_test_'):
                raise ValueError('RF_STRIPE_TEST_KEY must be a Stripe test secret')
        if mode == 'paypal':
            self.auth = (os.getenv('RF_PAYPAL_CLIENT_ID'), os.getenv('RF_PAYPAL_SECRET'))
            if not all(self.auth):
                raise ValueError('Provide both PayPal sandbox credentials')

    def request(self, method, url, **kwargs):
        try:
            with httpx.Client(transport=self.transport, timeout=12, follow_redirects=False) as client:
                data = client.request(method, url, **kwargs).raise_for_status().json()
        except (httpx.HTTPError, ValueError):
            raise HTTPException(502, 'Sandbox unavailable or request declined. Retry verification.') from None
        require(isinstance(data, dict))
        return data

    def paypal_headers(self):
        token = self.request('POST', PAYPAL+'/v1/oauth2/token', auth=self.auth,
                             data={'grant_type':'client_credentials'}).get('access_token')
        require(isinstance(token, str) and token)
        return {'Authorization':'Bearer '+token, 'Prefer':'return=representation'}

    def start(self, ref, cents):
        if self.mode == 'demo':
            return 'demo_'+ref, ''
        if self.mode == 'stripe':
            row = self.request('POST', STRIPE, auth=(self.key, ''),
                headers={'Idempotency-Key':ref}, data={
                    'mode':'payment', 'client_reference_id':ref,
                    'success_url':RETURN, 'cancel_url':RETURN,
                    'line_items[0][quantity]':'1',
                    'line_items[0][price_data][currency]':'usd',
                    'line_items[0][price_data][unit_amount]':str(cents),
                    'line_items[0][price_data][product_data][name]':'RenderForge sandbox order'})
            require(row.get('livemode') is False and str(row.get('id')).startswith('cs_test_'))
            link, host = row.get('url'), 'checkout.stripe.com'
        else:
            context = dict(return_url=RETURN, cancel_url=RETURN, shipping_preference='NO_SHIPPING',
                           user_action='PAY_NOW')
            row = self.request('POST', PAYPAL+'/v2/checkout/orders',
                headers={**self.paypal_headers(), 'PayPal-Request-Id':ref},
                json={'intent':'CAPTURE','purchase_units':[{'custom_id':ref,
                       'amount':{'currency_code':'USD','value':usd(cents)}}],
                      'payment_source':{'paypal':{'experience_context':context}}})
            links = row.get('links')
            require(isinstance(links, list))
            link = next((l.get('href') for l in links if isinstance(l, dict)
                         and l.get('rel') in ('payer-action','approve')), None)
            host = 'www.sandbox.paypal.com'
        require(isinstance(row.get('id'),str) and re.fullmatch(r'[A-Za-z0-9_-]+',row['id']))
        require(isinstance(link,str) and urlsplit(link).scheme=='https' and urlsplit(link).netloc==host)
        return row['id'], link

    def verify(self, ref, cents, remote):
        if self.mode == 'demo':
            require(remote == 'demo_'+ref)
            return remote
        if self.mode == 'stripe':
            row = self.request('GET', STRIPE+'/'+remote, auth=(self.key,''))
            require(row.get('id')==remote and row.get('livemode') is False and
                    row.get('client_reference_id')==ref and row.get('currency')=='usd' and
                    row.get('amount_total')==cents and row.get('mode')=='payment')
            if row.get('payment_status')!='paid' or row.get('status')!='complete':
                return None
            receipt = row.get('payment_intent')
        else:
            headers = self.paypal_headers()
            path = PAYPAL+'/v2/checkout/orders/'+remote
            row = self.request('GET',path,headers=headers)
            expected = {'currency_code':'USD','value':usd(cents)}

            def unit(data):
                units = data.get('purchase_units')
                require(data.get('id')==remote and data.get('intent')=='CAPTURE' and
                        isinstance(units,list) and len(units)==1 and isinstance(units[0],dict))
                item = units[0]
                require(item.get('custom_id')==ref and item.get('amount')==expected)
                return item

            item = unit(row)
            if row.get('status')=='APPROVED':
                self.request('POST',path+'/capture',headers={**headers,'PayPal-Request-Id':'cap-'+ref},json={})
                row = self.request('GET',path,headers=headers)
                item = unit(row)
            if row.get('status')!='COMPLETED':
                return None
            payments = item.get('payments')
            require(isinstance(payments,dict))
            captures = payments.get('captures')
            require(isinstance(captures,list) and len(captures)==1 and isinstance(captures[0],dict))
            capture = captures[0]
            require(capture.get('amount')==expected and capture.get('status')=='COMPLETED')
            receipt = capture.get('id')
        require(isinstance(receipt,str) and re.fullmatch(r'[A-Za-z0-9_-]+',receipt))
        return receipt
