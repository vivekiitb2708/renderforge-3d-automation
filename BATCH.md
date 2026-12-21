# Catalogue rendering · v0.3

Each row is one output SKU. Use the same model in multiple rows to compare finishes. Each job gets a separate Blender process so scene data cannot leak into the next product. Jobs run sequentially to limit peak memory use.

## Three camera finishes

Run from the project root with Python, Blender and FFmpeg with libx264 on PATH. A dry run requires only Python.

```sh
python batch.py examples/catalogue.json examples/camera.json --out renders/studio --dry-run
python batch.py examples/catalogue.json examples/smoke.json --out renders/proofs
python batch.py examples/catalogue.json examples/camera.json --out renders/studio
```

The smoke preset checks two angles at 128 px. The camera preset creates 36 PNGs and three videos across three finishes. For a smoother four-second spin, use examples/spin.json for 96 views per SKU. Approve a small proof first.

## Bring your own models

Save a list like this as jobs.json beside the GLBs.

```json
[
  {"sku":"lamp-original","model":"lamp.glb"},
  {"sku":"lamp-blue","model":"lamp.glb","material":"Shell","finish":"cobalt"},
  {"sku":"vase-gold","model":"vase.glb","material":"Exterior","finish":"brass"}
]
```

```sh
python batch.py jobs.json examples/camera.json --out renders/client01 --seconds 4
```

| Field | Rule |
| --- | --- |
| sku | Unique even ignoring case. Use 1–64 ASCII letters, digits, underscores or hyphens, starting with a letter or digit. Avoid Windows device names. |
| model | Trusted, self-contained static GLB relative to the jobs file, or the built-in @camera. |
| material | Exact Blender material name after import. For the camera use Body. |
| finish | cobalt, graphite, brass or porcelain. Supply both material and finish together or omit both to preserve the original. |

An override replaces the entire shader on every mesh slot sharing that material. Textures and labels on that slot will be lost in the render. Use separate materials for logos and glass. Source GLBs remain unchanged. Finishes are artistic presets, without physical colour calibration.

## What to send

- Review each SKU folder for framing, finish and video playback. Each includes its own delivery.zip.
- The combined catalogue.zip contains one folder per SKU with PNG files, turntable.mp4 and angles.json. Only send the reviewed archive. Use client-safe SKU names.
- Keep report.json and manifest.json internal. The report records completed and failed counts, verified frames for successful jobs, wall time and each product's ZIP size in bytes. Error messages can contain local paths.

Use a fresh output directory. Allow disk space for loose frames and two copies of the packaged media. The dry run validates file presence and settings. Blender checks mesh and material names during rendering. A failed product leaves other jobs running. Any product failure suppresses the combined archive and returns a nonzero exit status. Correct the input and run again in a new folder. For individual retries, make a reduced jobs file and deliver the successful per-product ZIPs separately.

## Reproduce a ten-product proof

Generate ten synthetic jars with different heights and facet counts. The body alternates between cobalt and brass. These 128 px single-sample proof images are intended for pipeline checks.

```sh
blender -b --factory-startup --python-exit-code 1 -P examples/make_catalogue.py -- renders/fixtures
python batch.py renders/fixtures/jobs.json renders/fixtures/small.json --out renders/ten
```

Expected output is 120 PNGs, 10 four-second MP4s at 3 fps and 10 angle lists. A 24 fps production batch at the same duration requires 960 frames.

With FFmpeg and ffprobe on PATH, verify the combined archive by decoding every PNG and MP4, checking the file list, angles, video dimensions, duration, codec and frame count.

```sh
python -m tests.verify_catalogue renders/fixtures/jobs.json renders/fixtures/small.json renders/ten
```
