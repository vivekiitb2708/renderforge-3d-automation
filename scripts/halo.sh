#!/usr/bin/env bash
# From the repo root, after rendering examples/preview48.json.
set -euo pipefail
python -m tests.verify_catalogue examples/halo.json examples/preview48.json renders/pilot48 --jewellery
src=renders/pilot48/halo-platinum-forest-midnight
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
ffmpeg -loglevel error -nostdin -framerate 12 -i "$src/view_%03d.png" -frames:v 1 \
  -vf "median=radius=1,gblur=sigma=0.55,tile=8x6" -quality 86 "$tmp/grid.webp"
test "$(identify -format '%wx%h' "$tmp/grid.webp")" = 3072x2304
{
  printf "window.HALO='data:image/webp;base64,"
  base64 -w0 "$tmp/grid.webp"
  echo "';"
} > "$tmp/halo-data.js"
ffmpeg -loglevel error -nostdin -framerate 12 -i "$src/view_%03d.png" -frames:v 48 \
  -vf "median=radius=1,gblur=sigma=0.55" -c:v libx264 -crf 20 -pix_fmt yuv420p -movflags +faststart "$tmp/halo.mp4"
mv "$tmp/halo-data.js" "$tmp/halo.mp4" docs/
