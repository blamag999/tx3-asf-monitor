#!/bin/bash
# Package TX3 Cockpit 337 extensions and optimization scripts into dist-release/.
set -Eeuo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "$0")" && pwd)
ROOT_DIR=$(cd -- "$SCRIPT_DIR/.." && pwd)
OUT_DIR="$ROOT_DIR/dist-release"

mkdir -p "$OUT_DIR"
(cd "$SCRIPT_DIR" && node build.mjs)

for pkg in cockpit-compact-overview cockpit-home-server cockpit-backup cockpit-optimization cockpit-maintenance; do
  tar -czf "$OUT_DIR/$pkg.tar.gz" -C "$SCRIPT_DIR/dist" "$pkg"
done

tar -czf "$OUT_DIR/tx3-optimization-scripts.tar.gz" -C "$ROOT_DIR" optimization
tar -czf "$OUT_DIR/tx3-cockpit-extensions.tar.gz" -C "$ROOT_DIR" \
  cockpit/dist cockpit/helpers cockpit/install-extensions.sh optimization

(cd "$OUT_DIR" && sha256sum *.tar.gz > SHA256SUMS)
echo "Packaged release in $OUT_DIR"
