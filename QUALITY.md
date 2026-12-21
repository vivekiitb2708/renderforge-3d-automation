# Frame review · v0.4

Use the offline audit on a completed RenderForge job or a batch folder. The audit reads PNGs from the working folders. It does not inspect MP4 playback or the contents of delivery archives.

```sh
python -m pip install -r requirements-qa.txt
python quality.py renders/solitaire --out renders/review --strict
```

Open the new review folder's index.html to filter flagged frames and compare previews. Use quality.json for downstream processing. A new folder is required for every report. Reports omit source paths but include product identifiers and, by default, thumbnails. Use --no-previews to omit images. Review all visible data before sharing.

In strict mode exit code 2 means review is required. Without strict mode the report is still written and flags are advisory. A missing or malformed product manifest counts as one review item. An unreadable batch report or an invalid invocation prevents a normal audit.

## Hold combined delivery on flags

```sh
python batch.py examples/catalogue.json examples/camera.json --out renders/checked --quality-gate
```

The optional gate runs after the individual product packages are built. Open review/index.html in the batch folder. A flagged batch with successful renders exits 2 and leaves catalogue.zip unbuilt. A failed render exits 1. Individual ZIPs remain available for inspection. A successful scan allows combined packaging. If a finding is intentional, manually review the product ZIPs or rerun without the gate in a fresh folder. Old output folders remain untouched.

## Reading the measurements

These starting thresholds are designed for opaque subjects in a neutral studio. They have only been checked on a small demo set. They are not calibrated to a commercial acceptance standard.

| Check | Trigger | Review action |
| --- | --- | --- |
| Exposure | Mean 8-bit luma below 24 or above 236 | Check lighting against the brief. Intentional bright or dark backgrounds can trigger this. |
| Noise | Median absolute four-neighbour Laplacian divided by 3.016 exceeds 7 | Inspect a flat patch at native size. Fine textures may resemble noise. Increase Cycles samples if needed. |
| Possible empty scene | Smoothed 99th minus 1st percentile below 12, or edge detail below 2 with noise below 4 | Verify model visibility and framing. Low contrast is only a proxy for an absent subject. |
| Possible blur | 99.9th percentile gradient magnitude below 10 with no prior exposure or empty scene flag | Check focus and object size. Soft materials can trigger this. |
| Duplicate | Exact decoded RGB match to an earlier image of the same product | Check symmetry and camera rotation. Near duplicates are outside scope. |
| File integrity | Missing, unreadable or incorrectly sized expected PNG | Re-render and check disk space. |

Detail and contrast use a grayscale image downscaled to at most 640 px and smoothed with a one-pixel Gaussian. Exposure and noise use native resolution. No classifier identifies the product, evaluates gemstone authenticity or guarantees visual quality.

## Reproduce the controlled test

```sh
python -m tests.quality_demo renders/demo-review
```

Six original camera previews remain intact. Six are altered with blur, seeded noise, darkening, brightening, a blank scene and an exact copy. These fixtures test the rules and reporting. They cannot establish accuracy on unseen products.
