# RenderForge · 3D product automation

[![Tests](https://github.com/vivekiitb2708/renderforge-3d-automation/actions/workflows/tests.yml/badge.svg)](https://github.com/vivekiitb2708/renderforge-3d-automation/actions/workflows/tests.yml)

Turn one static GLB into a sequence of equally spaced product photographs. RenderForge builds a three-light studio, orbits an orthographic camera and records the angle of each PNG in a JSON manifest.

<img width="32%" src="docs/frames/0.webp" alt="RF 01 front left"> <img width="32%" src="docs/frames/3.webp" alt="RF 01 right side"> <img width="32%" src="docs/frames/8.webp" alt="RF 01 back">

*RF / 01 is an original camera model built from Blender primitives in [studio.py](studio.py). The preview uses lightly smoothed WebP copies of the Cycles renders.*

## Quick start

Tested with Python 3.12 and Blender 4.3.2. Add Blender to PATH or pass `--blender "path/to/blender"`. The planner runs with the Python standard library alone. Run from the project root.

```sh
python renderforge.py examples/camera.json --dry-run
python renderforge.py examples/smoke.json --out renders/test
python renderforge.py examples/camera.json --out renders/camera
```

The smoke test produces two small images. The camera preset renders 12 views, starting at 330° and wrapping through 0°. Use a fresh output folder for each run. Failed jobs may leave partial images for diagnosis.

## Interactive studio

Open [docs/index.html](docs/index.html) locally in a browser after downloading the repository. Drag the camera or use the slider, select the sampling settings and download **plan.json**. Put it in the project root.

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
python -m unittest discover -s tests -v
python -m pip install playwright
python -m playwright install chromium --only-shell
python -m tests.browser
```

Browser tests check the preview assets, page width and exported plan. Run the smoke preset separately to exercise Blender.

Created by [Vivek Kumar Verma](https://vivekiitb2708.github.io/) as an AI-assisted portfolio project.
