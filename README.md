# RenderForge · 3D product automation

[![Tests](https://github.com/vivekiitb2708/renderforge-3d-automation/actions/workflows/tests.yml/badge.svg)](https://github.com/vivekiitb2708/renderforge-3d-automation/actions/workflows/tests.yml)

Turn one static GLB into a sequence of equally spaced product photographs. RenderForge builds a three-light studio, orbits an orthographic camera and records the angle of each PNG in a JSON manifest.

<img width="32%" src="docs/frames/0.webp" alt="RF 01 front left"> <img width="32%" src="docs/frames/3.webp" alt="RF 01 right side"> <img width="32%" src="docs/frames/8.webp" alt="RF 01 back">

*RF / 01 is an original camera model built from Blender primitives in [studio.py](studio.py). The preview uses lightly smoothed WebP copies of the Cycles renders.*

[Download a four-second MP4 preview](https://raw.githubusercontent.com/vivekiitb2708/renderforge-3d-automation/main/docs/sample.mp4) · [Product brief](BRIEF.md)

The preview uses 12 compressed website images at 3 fps to show individual angles. The 96-view preset targets 24 fps over four seconds.

## 1.0 RC3 · invitation-only pilot

Open [Proof review](docs/compare.html) in a downloaded copy to compare a real product photo with a matching render, pin changes and export a review. See the [merchant walkthrough](PILOT.md#merchant-proof-review) for a first trial.

[Download the Halo spin](https://raw.githubusercontent.com/vivekiitb2708/renderforge-3d-automation/main/docs/halo.mp4) · [Rebuild the preview](JEWELLERY.md#halo-proof-studio)

Open docs/spin.html from a downloaded copy to rotate a platinum ring through 48 views and save a PNG proof with up to four labelled angles. Open docs/results.html to review feedback locally and export counts by reviewer group.

[Watch the two-minute walkthrough](https://raw.githubusercontent.com/vivekiitb2708/renderforge-3d-automation/main/docs/demo.mp4) · [Architecture and API](ARCHITECTURE.md) · [Pilot protocol](PILOT.md)

Open docs/pilot.html locally to run a sample review and download feedback. Responses stay in the browser until the reviewer chooses to share the file. No customer results have been collected. Use only trusted demo models and test billing. This build is for private evaluation.

Before submitting a model, load the operator dashboard and create a single-use invitation. The updated [order desk instructions](PORTAL.md) cover expiry and replacement receipts.

## Test checkout · v0.9

Simulate checkout after quote approval, download a test invoice and queue a trusted model for rendering. Stripe test and PayPal sandbox adapters are optional. The default simulator works without payment accounts. Provider tests use mocked responses. No real funds are collected.

[Checkout guide](PAYMENTS.md) · [Verification tests](tests/test_payments.py)

## Private render queue · v0.8

Queue an approved single-model order, render it with a separate Blender worker and inspect a private ZIP before releasing it to the customer. Use trusted demo models only. The worker runs locally or on a private Docker host.

[Setup and recovery](WORKER.md) · [Compose configuration](compose.yaml) · [End-to-end test](tests/compose_smoke.py)

## Local order desk · v0.7

Try the customer and operator workflow on one computer. Submit a sample GLB, save a tracking receipt, revise a quote and follow an approved job through delivery. SQLite stores the orders outside the website. Use test data only.

```sh
python -m pip install -r requirements-portal.txt
python orders.py
```

Open [the local portal](http://127.0.0.1:8765/desk/) after starting the server. See [the walkthrough and limitations](PORTAL.md). The hosted static site continues to use email enquiries.

## Client website · v0.6

Open [docs/index.html](docs/index.html) in a browser from a downloaded copy of the project. Explore the portfolio, select a package and download a brief or prepare an email draft. Only the visitor can send the email. The static site does not collect uploads, payments or enquiries.

The calculator uses illustrative USD rates of $29 for two proofs, $79 for twelve stills and $149 for a four-second spin with 96 stills. Each price covers one product in one finish. Edit the packages array in [services.js](docs/services.js) before treating these as business rates. Projects without a render-ready GLB require a custom quote.

## Jewellery studio · v0.5

![Gold, platinum and rose-gold finish ring studies](docs/rings/gallery.webp)

Compare three settings at two angles in the [jewellery planner](docs/jewellery.html). Open the HTML locally after downloading the repository. Export a project brief and matching render inputs. The gallery uses illustrative Cycles renders of original designs.

```sh
python jewellery.py examples/collection.json examples/lookbook.json --out renders/proofs --dry-run
```

[Render the collection and inspect the output](JEWELLERY.md) · [Design combinations](examples/collection.json)

## Visual review · v0.4

[Download the offline demo report](https://raw.githubusercontent.com/vivekiitb2708/renderforge-3d-automation/main/docs/review.html) · [Review guide and thresholds](QUALITY.md)

Audit render folders for possible blur, noise, exposure issues, blank scenes, duplicates and broken files. Add `--quality-gate` to batch.py to hold the combined ZIP when any check flags a frame. The QA dependencies are optional for regular rendering.

### Jewellery preview

![A stylized solitaire at four angles](docs/solitaire.webp)

Build a faceted blue solitaire with a gold-coloured band, render four views and inspect them locally.

```sh
python -m pip install -r requirements-qa.txt
blender -b --factory-startup --python-exit-code 1 -P examples/ring.py -- renders/ring.glb
python renderforge.py examples/ring.json --model renders/ring.glb --out renders/solitaire
python quality.py renders/solitaire --out renders/review --strict
```

The example uses an opaque decorative stone and artistic materials. It illustrates catalogue framing only. It cannot simulate gemstone optics, grade or real-world colour. Use the Band and Stone material names for overrides.

## Batch rendering · v0.3

![Three RF 01 camera proofs in original orange, cobalt and brass](docs/finishes.webp)

Run a whole product list from one command. The example changes only the Body material while preserving the lens, grip and controls. The strip above uses the first angle of three 384 px proofs.

```sh
python batch.py examples/catalogue.json examples/smoke.json --out renders/first-batch
```

Open **catalogue.zip** for the organized images, videos and angle lists. Keep **report.json** for timing and troubleshooting. A failed SKU leaves successful product packages available and blocks the combined archive.

[Batch guide and ten-model demo](BATCH.md) · [Example product list](examples/catalogue.json) · [Finish presets](finishes.py)

## Client delivery

Start with a small proof and get approval on framing and materials. Then render the full sequence and package it with FFmpeg (requires libx264 on PATH).

```sh
python renderforge.py examples/smoke.json --model product.glb --out renders/proof
python renderforge.py examples/spin.json --model product.glb --out renders/final
python deliver.py renders/final --seconds 4
```

Open `renders/final/delivery.zip` to review the square H.264 video, source PNGs and angles.json. Only these files are included. Keep the original manifest local. Inspect embedded image metadata before sharing sensitive work.

Use 2–120 views, an even width and 1–30 whole seconds. Playback rate equals views divided by seconds. There is no frame interpolation. Higher view counts increase render time. The exporter refuses to overwrite an existing package.

## Quick start

Tested with Python 3.12 and Blender 4.3.2. Add Blender to PATH or pass `--blender "path/to/blender"`. The planner runs with the Python standard library alone. Run from the project root.

```sh
python renderforge.py examples/camera.json --dry-run
python renderforge.py examples/smoke.json --out renders/test
python renderforge.py examples/camera.json --out renders/camera
```

The smoke test produces two small images. The camera preset renders 12 views, starting at 330° and wrapping through 0°. Use a fresh output folder for each run. Failed jobs may leave partial images for diagnosis.

## Interactive studio

Open [docs/studio.html](docs/studio.html) locally in a browser after downloading the repository. Drag the camera or use the slider, select the sampling settings and download **plan.json**. Put it in the project root.

```sh
python renderforge.py plan.json --model product.glb --out renders/product
```

Omit `--model` to render RF / 01. The browser uses 12 fixed views and never uploads a model. Your chosen settings apply to local renders. To host the studio on GitHub Pages, select **Deploy from a branch → main → /docs** in Pages settings.

| JSON field | Integer range | Meaning |
| --- | --- | --- |
| views | 1–120 | Number of frames across a full rotation |
| start | 0–359 | Starting angle in degrees, measured from negative Y toward positive X |
| size | 64–4096 | Width and height in pixels |
| samples | 1–512 | Cycles samples per pixel. Higher values reduce grain and increase render time. |

## What to inspect

Each successful job writes `view_000.png` onward and `manifest.json`. The manifest contains the settings, absolute local paths and ordered shot list. Remove private paths before sharing. The CLI checks PNG signatures, dimensions and end markers. Inspect framing, materials and image quality visually.

Use trusted, self-contained static GLB files with visible mesh geometry. The importer fits the combined bounding box to the studio and disables imported lights. Rigged models, animated scenes and external assets are outside the tested scope. A distant stray mesh can make the subject look tiny.

## Development

```sh
python -m pip install -r requirements-qa.txt -r requirements-portal.txt
python -m unittest discover -s tests -v
python -m pip install playwright
python -m playwright install chromium --only-shell
python -m tests.browser
```

Browser tests check the preview assets, page width and exported plan. Run the smoke preset separately to exercise Blender.

Created by [Vivek Kumar Verma](https://vivekiitb2708.github.io/) as an AI-assisted portfolio project.
