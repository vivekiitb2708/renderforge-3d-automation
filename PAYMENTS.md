# Test checkout · v0.9

Use synthetic orders only. The local order desk supports three mutually exclusive modes. The operator chooses one mode before starting the server. There is no live checkout path. The public static website still prepares email enquiries only.

| RF_CHECKOUT | Credentials on desk only | Verification |
| --- | --- | --- |
| demo (default) | None | Explicit local simulation |
| stripe | RF_STRIPE_TEST_KEY beginning with sk_test_ | Retrieve the test Checkout Session from Stripe |
| paypal | RF_PAYPAL_CLIENT_ID and RF_PAYPAL_SECRET from a sandbox app | Retrieve the sandbox order, capture when approved and check its completed capture |

## Try the entire workflow offline

1. Follow the [order desk instructions](PORTAL.md) to submit a one-product proof and approve a quote. Use a fresh order. Orders already approved before this upgrade have no billing record and cannot start a new render.
2. In **Track order**, choose **Start demo checkout**, then **Simulate payment**. The dashboard and receipt explicitly label this a test. The operator cannot start a new manual or queued render until verification succeeds.
3. Choose **Download test invoice** to save a private text record with the order reference, service, amount, terms and test transaction. Keep it separate from accounting records.
4. In the operator tab reload the order and follow the [worker guide](WORKER.md) for review and release. The tracking key remains necessary to retrieve the invoice and delivery ZIP.

## Try a provider sandbox

Set the mode and the matching credentials in the desk process environment before startup. Keep keys out of the repository, browser and logs. Give the worker the same RF_CHECKOUT value without provider credentials. Compose forwards the settings from the host. Restart both services after a change. Existing billing records remain bound to their original mode.

For example, in a Bash terminal with a Stripe test key ready, run

```bash
export RF_CHECKOUT=stripe
read -rsp 'Stripe test secret ' RF_STRIPE_TEST_KEY
export RF_STRIPE_TEST_KEY
python orders.py
```

In a second terminal use the same mode and start the worker. For PayPal, select paypal and provide the two sandbox variables listed above instead. Use the local address http://127.0.0.1:8765/desk/ for this pilot. The provider return page uses that fixed address.

After approval choose **Get sandbox link** and open the provider page. Use only test credentials. Keep the original desk tab open. Return to it, select **Check status** and **Verify sandbox payment**. PayPal verification may capture the sandbox order. For pending or interrupted checkouts retry verification. If the session has expired, start a fresh demonstration order. No webhook listener is included.

## What the checks cover

The server stores the approved USD amount in integer cents, generates a unique payment reference and binds it to the order. Repeated checkout requests reuse the session. A redirect alone cannot unlock a render. Stripe must report a completed, paid test session with matching amount, currency and reference. PayPal must report one completed matching capture. A repeated verification returns the same payment record. The operator still decides whether to queue a trusted model and release the result.

Run `python -m unittest tests.test_payments -v` to exercise simulated HTTP responses. The browser and container tests use demo mode. The provider flows still need a credentialed sandbox run. There is no real settlement, tax invoicing, automatic reconciliation, dispute or refund processing.

Provider references · [Stripe Checkout](https://docs.stripe.com/api/checkout/sessions/create) · [Stripe fulfillment](https://docs.stripe.com/checkout/fulfillment) · [PayPal Orders](https://developer.paypal.com/api/orders/v2) · [PayPal API requests](https://developer.paypal.com/api/make-api-requests)
