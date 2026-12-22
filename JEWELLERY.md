# Jewellery studio · v0.5

![Solitaire, halo and trilogy ring concepts](docs/rings/gallery.webp)

Open **docs/jewellery.html** in a downloaded copy of the repository. Switch between angles, select designs and choose a scope. Download the text brief for a private conversation with the renderer. Download collection.json and settings.json to reproduce the selected scope locally. Notes appear only in the brief. The page sends no order or files.

## Render the included proofs

Use Python 3.12, Blender 4.3 and FFmpeg with libx264 on PATH. The quality gate also needs the following Python packages.

```sh
python -m pip install -r requirements-qa.txt
python jewellery.py examples/collection.json examples/lookbook.json --out renders/proofs --dry-run
python jewellery.py examples/collection.json examples/lookbook.json --out renders/proofs --quality-gate
python -m tests.verify_catalogue examples/collection.json examples/lookbook.json renders/proofs --jewellery
```

The last command uses ffprobe and FFmpeg to check the combined ZIP. If the gate holds delivery, open renders/proofs/review/index.html and inspect flagged frames first. The [review guide](QUALITY.md) explains the thresholds. Always inspect stone highlights and the fit of the setting at full size. Fine reflections can remain noisy even when the background passes.

For a downloaded plan, place both JSON files in the project root and choose a new output folder.

```sh
python jewellery.py collection.json settings.json --out renders/custom --quality-gate
```

## Choose the scope

| Gallery option | Views per ring | Square width | Intended use |
| --- | ---: | ---: | --- |
| Proof | 2 | 512 px | Compare opposite angles |
| Catalogue | 12 | 640 px | Select stills |
| Spin | 96 | 1080 px | Four seconds at 24 fps |

The pipeline always includes a four-second MP4 per ring. For proofs this is a two-frame slideshow. For the catalogue preset it plays at 3 fps. Send only the approved files for the selected scope. Output folders also contain internal manifests and reports.

## Change a design

Each entry in the collection is a unique combination of these four fields.

| Key | Options |
| --- | --- |
| design | solitaire, halo, trilogy |
| metal | yellow-gold, rose-gold, platinum |
| stone | ocean, forest, berry, ice |
| studio | ivory, midnight, blush |

The three studio presets change the ground colour and roughness under the same three rectangular lights. The designs share a rounded shank. The halo adds 14 small stones and the trilogy adds two side stones. Closed, faceted meshes use a transmissive shader with adjustable tint and refraction. The gallery shows six lightly smoothed WebP versions of actual Blender proof renders. Only the three featured combinations were rendered for this gallery.

## Client use

Treat these as illustrative design studies. Surface colours, stone tints and refraction settings are artistic choices. The geometry has no manufacturing tolerances or verified stone measurements. For an actual jewellery listing, use an authorized, matching product model via the [GLB workflow](BATCH.md) and compare against approved product photographs. Never use a concept render to substantiate gemstone identity, clarity, cut grade or metal purity.

## Halo proof studio

Open docs/spin.html locally with its adjacent assets. Drag horizontally, use the slider with arrow keys or play the four-second loop. Pick up to four angles and save the PNG. A thumbnail removes that choice and returns the viewer to its angle. Selections last until reload. The filenames on the proof refer to the original PNGs for this specific shot plan.

Rebuild from the repository root on Linux with Blender, the QA dependencies, FFmpeg with libwebp and libx264, ImageMagick identify and GNU base64 installed. Start with a fresh output directory.

```sh
python jewellery.py examples/halo.json examples/preview48.json --out renders/pilot48 --quality-gate
bash scripts/halo.sh
```

The script verifies the catalogue and makes a 12 fps MP4 plus an 8 × 6 WebP grid embedded in JavaScript so PNG export works offline. Both previews use a median filter and light smoothing on the 384 px renders. The first angle is 330° and each step advances 7.5°. This preview is separate from the 96-frame production preset.
