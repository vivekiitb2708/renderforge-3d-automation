# Private render queue · v0.8

The order desk and Blender worker run as separate processes on one machine. They share a SQLite database and a results directory. The worker only starts jobs explicitly queued by the operator. Keep this demonstration private and use trusted fixtures. The worker can access the shared data volume, so container isolation alone is insufficient for untrusted uploads.

## Option A · Run on your computer

Install Blender and FFmpeg with libx264 on PATH. From the project folder in a Python 3.12 environment, start the desk.

```sh
python -m pip install -r requirements-portal.txt -r requirements-qa.txt
python orders.py
```

Start the worker from the same folder in another terminal under the same user.

```sh
python worker.py
```

Use `python worker.py --once` to handle at most one order. The continuous worker checks for queued orders every three seconds. Stop with Ctrl+C when idle.

## Option B · Run on a private Docker host

From a trusted checkout with Docker Compose v2, set RENDERFORGE_ADMIN_KEY to a private random value at least 24 characters long. Supply it through the shell environment. The following Bash example reads it without displaying it.

```bash
read -rsp 'Operator key ' RENDERFORGE_ADMIN_KEY
export RENDERFORGE_ADMIN_KEY
docker compose build desk
docker compose up -d --wait
docker compose ps
```

The desk listens on the host loopback port 8765. The worker has no network interface beyond loopback and shares the jobs volume with the desk. If the host is a private VM you control, forward the port from your computer with `ssh -N -L 8765:127.0.0.1:8765 user@your-host`. Keep port 8765 closed to the internet. No hosting account or infrastructure is created by the repository.

Use `docker compose logs --tail 50 worker` for troubleshooting. Wait until no jobs are processing before running `docker compose down`. The named volume persists across restarts. Back up both the database and results directory together while stopped. The Docker volume and local Python data folder are separate.

## Run an order

1. Create an invitation from the operator dashboard. Generate a [sample ring](PORTAL.md) and use one product and one finish in the [desk](http://127.0.0.1:8765/desk/). Save the customer receipt.
2. Publish the quote as operator and approve it from the customer tab. Complete the [test checkout](PAYMENTS.md) before queueing.
3. Reload the operator dashboard and use **Queue render** after checking the source. The separate **Mark Rendering** action is manual status tracking. Multiple products or finishes require the manual workflow because the desk accepts one representative model.
4. Reload orders to see **Processing**, then **Review**. Download the review ZIP. Check all images, especially if the visual audit flags any. The audit is advisory and reports the number of flagged frames.
5. Choose **Approve render** and then **Mark Delivered** to release the ZIP. The customer uses **Check status** and **Download delivery ZIP** with their private receipt. No email or payment is sent.

| Package | PNG views | Size | Additional files |
| --- | ---: | ---: | --- |
| Proof pair | 2 | 512 × 512 | None |
| Catalogue | 12 | 640 × 640 | None |
| Product spin | 96 | 1080 × 1080 | Four-second MP4 and angles.json |

All packages use 32 samples and start at 330°. The worker uses a four-hour Blender timeout and a 15-minute FFmpeg timeout. Files are saved under ~/.renderforge/results on the worker. Stop the system and plan retention before deleting old attempts. There is no automatic cleanup of stored results.

## Recovery

A database transaction prevents two workers from claiming the same queue entry. A queued job can be paused. A failed job requires an explicit retry. If a worker stops mid-render, verify that it stopped, then choose **Abandon attempt** and **Queue again**. Abandoning a live job discards its future result but does not stop its process. An earlier attempt cannot replace a later release. Requeueing a review immediately removes its download link.

## Reproducible check

For a local isolated test after generating the sample ring, run `python -m tests.render_smoke renders/demo.glb`. The main-branch container test builds the image, starts Compose, creates a synthetic ring, submits a proof, checks the private review ZIP and verifies that the released download matches. It uses a temporary operator key and disposable CI volume. It never reads customer orders.
