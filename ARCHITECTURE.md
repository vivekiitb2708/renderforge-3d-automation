# RenderForge · system boundaries

The static portfolio can run independently. The local desk, worker, SQLite database and results volume run on one trusted host. Access to the private preview does not provide a desk account.

```mermaid
flowchart TD
  Owner[Operator] -->|Issue invitation| API[Order desk]
  Tester[Reviewer] -->|Invitation and GLB| API
  API -->|Private tracking receipt| Tester
  API --> DB[(SQLite)]
  API -->|Test checkout| Pay[Simulator or sandbox]
  Pay -->|Verified status| API
  DB -->|Claim paid job| Worker[Blender worker]
  Worker --> Audit[Frame checks]
  Audit --> Zip[(Private ZIP)]
  Zip -->|Review| Owner
  Owner -->|Release| API
  API -->|Authenticated download| Tester
```

## API quick reference

Use the loopback base http://127.0.0.1:8765/api. All POST and PATCH requests require the X-RenderForge header set to desk. Supply the indicated secret as a Bearer token in the Authorization header. Avoid URLs containing secrets.

| Method and route | Access | Purpose |
| --- | --- | --- |
| POST /admin/invitations | Operator | Issue a single-use submission token valid for 24 hours |
| POST /orders | Invitation | Multipart email, package, products, finishes, notes and model. Returns id and key once |
| GET /orders/{id} | Tracking key | Retrieve current terms, history and billing status |
| GET /admin | Operator | List requests and review state |
| POST /admin/{id}/rotate | Operator | Invalidate the old receipt and issue a replacement key |
| GET /admin/{id}/model | Operator | Retrieve the uploaded GLB |
| PATCH /orders/{id} | Role depends on transition | Submit revision and status. Quotes require integer cents and terms |
| POST /orders/{id}/checkout | Tracking key | Start or resume test checkout |
| POST /orders/{id}/verify | Tracking key | Request server-side verification |
| GET /orders/{id}/invoice | Tracking key | Download a verified test invoice |
| GET /admin/{id}/result | Operator | Inspect the render ZIP |
| GET /orders/{id}/result | Tracking key | Download after release |

Use an empty JSON object for action POSTs without fields. Read the current revision before changing state. A conflict requires a fresh read. The customer approves quotes or requests changes. The operator queues a trusted model and releases the reviewed result. The worker claims only paid, matching-mode jobs. See the API tests for executable requests.
