# Local order desk · v0.7

This pilot runs on one computer. It gives the operator and customer separate views of a quote. The optional [render worker](WORKER.md) processes explicitly queued trusted models. The desk does not collect payment or send messages. GitHub Pages serves the static portfolio and cannot run this Python service.

## Start a demonstration

From the repository root with Python 3.12, run the following commands.

```sh
python -m pip install -r requirements-portal.txt
python orders.py
```

Open [the local desk](http://127.0.0.1:8765/desk/) on the same computer. Keep the temporary operator key printed in the terminal private. A restart generates a fresh operator key unless you supply a private RENDERFORGE_ADMIN_KEY environment variable of at least 24 characters. Existing customer receipts still work after a restart.

To generate an example GLB with Blender, run this once in a second terminal from the repository root.

```sh
blender -b --factory-startup --python-exit-code 1 -P examples/ring.py -- renders/demo.glb
```

Before intake, open **Operator**, enter the terminal key and click **Load orders**. Click **Create invitation**, then copy the displayed value privately. It authorizes one successful submission within 24 hours. Invalid uploads leave the invitation available. Reloading the dashboard hides the value. Issue a new invitation if necessary.

1. **Customer tab** — Choose New request and paste the single-use invitation. Use a fictional email, select the service and submit the sample model. Click Save receipt and store the text file privately. Its ID and key allow the holder to read and approve that order. Lost keys cannot be recovered from the database. After confirming the customer identity separately, the operator can select **Replace tracking key** to invalidate the old key immediately. Provide the new key and existing order ID privately.
2. **Operator tab** — Choose Operator, enter the terminal key and load orders. Review the brief. Publish a total USD quote including delivery date, scope and revision terms. The customer sees it when they check status.
3. **Customer tab** — Check status. Ask for changes or approve the current terms. If the operator revises the quote, refresh before approving. Agree on change details separately.
   After approval, select **Start demo checkout** and **Simulate payment**. Download the test invoice. See the [sandbox guide](PAYMENTS.md) for optional provider settings.
4. **Operator tab** — Reload orders. After approval, follow the [queue guide](WORKER.md) or record Rendering, Ready and Delivered manually for external work. Lock the dashboard when finished.
5. **Customer tab** — Check status to view the history. Close the tab after saving the receipt. Stop the server with Ctrl+C.

## Scope and storage

One representative model per order, up to 25 MiB. The checks cover basic GLB 2 structure, a mesh declaration, one embedded binary chunk and URI-free standard buffers and images. They do not prove the geometry is correct or that an upload is safe to open. Only use trusted demo files. The desk never renders on upload. An operator can queue a trusted model after approval.

The SQLite file lives at ~/.renderforge/orders.sqlite3 under the operator's home directory, outside the static website. It holds email addresses, briefs, original model bytes, tracking key digests and quote events. Records persist until manually removed. Protect the computer and backups. Use synthetic data for the pilot. There is no automatic expiry, customer account recovery or remote access.

Keep the local binding. Before taking real customer data over the internet, design authenticated accounts, TLS, abuse limits, storage quotas, retention and deletion controls, isolated file inspection and backups. There is no public upload endpoint on the portfolio site.

## Tests

```sh
python -m unittest tests.test_orders -v
python -m pip install playwright
python -m playwright install chromium --only-shell
python -m tests.browser_orders
```

The browser test starts a temporary loopback server, submits a small generated triangle, saves a receipt, approves a quote and verifies delivery status from both tabs.
