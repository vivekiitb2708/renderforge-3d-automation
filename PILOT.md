# RenderForge 1.0 release candidate · pilot protocol

Use the two-minute film and public sample files for a moderated usability study. The desk remains a trusted, single-host demonstration. No external customers or revenue are claimed.

## Study plan

Recruit five independent reviewers as a first qualitative study. Include a jewellery merchant, an e-commerce operator and a 3D practitioner. Record how each participant knows the project owner. Label friends, family and internal reviewers separately. Do not treat five interviews as market validation.

1. Open docs/pilot.html in a downloaded repository copy. Share only the static gallery and samples, or demonstrate the private preview over screen share. Never share the operator key.
2. Ask each reviewer to compare two views, price a three-product catalogue with two finishes and identify a flawed frame. Observe before offering help. Do not disclose the expected total beforehand.
3. Record the time to finish each task, any assistance and the first point of confusion. The current catalogue example is 3 × 2 × USD 79 = USD 474 for 72 stills.
4. Ask whether they would request a paid trial, what proof would change their decision and which file format their store accepts. Save feedback locally. Request consent before keeping any response or using a quotation.
5. Report exact completed counts and blockers alongside the number tested. Count only a paid, fulfilled engagement as a paid pilot. Do not treat stated interest as a sale.

## Evidence and limits

The fixtures exercise browser downloads, simulated checkout, model intake, order separation, rendering and delivery. The six deliberately modified quality examples are software tests, not a blind accuracy benchmark. The film uses rendered samples and explanatory captions. Rebuild on Linux from the repository root with Python, FFmpeg with drawtext and the DejaVu Sans fonts installed.

```sh
python scripts/demo.py
ffprobe -v error -show_entries stream=duration,width,height,nb_frames docs/demo.mp4
```

## Release decisions

| Area | Evidence required before opening the service |
| --- | --- |
| Customer access | Verified identities, a protected account recovery flow, role separation, rate limits and session expiry |
| Uploads | Untrusted-file isolation with no access to the order database, file scanning, retention controls and storage quotas |
| Infrastructure | Private staging on persistent infrastructure, restore drill, logging and resource limits |
| Checkout | Credentialed sandbox tests, verified events and reconciliation, duplicate and refund handling, review of invoice requirements |
| Pilot | Consented results from independent participants and a documented fix for each blocking issue |

The current worker has access to the shared database. Do not render unknown customer files on it. Invitations control submission, not the contents of models. The static site has no credential access and never processes orders.

## Review feedback locally

Open docs/results.html in the same downloaded project. Select one or more feedback files, filter by relationship and save a counts-only JSON summary. Comments appear on screen and are excluded from the export. Counts for small groups may still identify individuals. Clear the session after review and protect any downloaded originals. This page has no upload endpoint or persistent storage.

- Reload the feedback form between reviewers. RC2 assigns one random ID per page load. A second export from that page with changed answers is flagged as a conflicting revision. The first import is kept. Clear the session and import only the desired revisions to replace it.
- RC1 feedback has no ID or relationship. Identical answers collapse into a single entry and are labelled Unspecified. Separate people can give identical answers. Check your interview log before interpreting these counts.
- The Independent filter uses self-reports. Verify participants against your interview log. A correct estimate and self-reported completion are measured separately. Each file is limited to 32 KiB.

## Merchant proof review

Use docs/compare.html for a moderated review. Start with a product you have permission to photograph and a render of that same design. The two supplied Halo angles demonstrate the controls only. They cannot establish product fidelity.

1. Photograph the item under neutral light and match the camera angle, crop and orientation in the render. Include a separate scale or colour reference when needed.
2. Load both images locally. Use JPEG, PNG or WebP up to 12 MiB and 32 megapixels each. Enter the product ID and revision.
3. Ask the merchant to inspect the stone, setting, metal, shape and lighting. Click the render to locate a change, then describe the correction. A note without a pin applies to the whole image.
4. Choose **Request changes** with outstanding notes, or **Accept proof** with none. Save before replacing an image. Changing either image clears notes and the decision. Increment the revision for a new proof.
5. Keep each JSON beside the exact image pair. Pin coordinates run from zero to one, measured from the displayed render's top left. Reports omit image bytes and filenames. Print to PDF for a visual record that includes the images. Keep sensitive product details out of shared notes.

The browser keeps no review history after reload. An exported review records an unverified visual decision. It cannot authenticate a reviewer or certify colour, dimensions, material, payment or delivery. Count merchant trials separately from demo activity. Record the number of revision rounds and time to acceptance with consent.
