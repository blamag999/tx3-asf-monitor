#!/bin/bash
# Package TX3 Cockpit 337 extensions and optimization scripts into dist-release/.
set -Eeuo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "$0")" && pwd)
ROOT_DIR=$(cd -- "$SCRIPT_DIR/.." && pwd)
OUT_DIR="$ROOT_DIR/dist-release"
TAG=${1:-$(tr -d '[:space:]' < "$SCRIPT_DIR/VERSION")}
NO_BUILD=${NO_BUILD:-0}

mkdir -p "$OUT_DIR"
if [[ "$NO_BUILD" != "1" ]]; then
  (cd "$SCRIPT_DIR" && node build.mjs)
fi

for pkg in cockpit-compact-overview cockpit-home-server cockpit-backup cockpit-optimization cockpit-maintenance; do
  tar -czf "$OUT_DIR/$pkg.tar.gz" -C "$SCRIPT_DIR/dist" "$pkg"
done

tar -czf "$OUT_DIR/tx3-optimization-scripts.tar.gz" -C "$ROOT_DIR" optimization
tar -czf "$OUT_DIR/tx3-cockpit-extensions-$TAG.tar.gz" -C "$ROOT_DIR" \
  cockpit/VERSION cockpit/dist cockpit/helpers cockpit/install-extensions.sh optimization \
  backup/registry.json backup/backup.sh backup/aes_archive.py backup/password_lifecycle.py backup/recovery_envelope.py \
  recovery/stage.py recovery/restore-data.py

cp -f "$OUT_DIR/tx3-cockpit-extensions-$TAG.tar.gz" "$OUT_DIR/tx3-cockpit-extensions.tar.gz"
(cd "$OUT_DIR" && sha256sum *.tar.gz > SHA256SUMS)
echo "Packaged release $TAG in $OUT_DIR"
