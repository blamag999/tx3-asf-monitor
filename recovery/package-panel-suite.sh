#!/bin/bash
# Preserve the legacy updater's control-panel-only archive layout.
set -Eeuo pipefail
commit=$1
destination=$(realpath -m -- "$2")
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
git -c tar.umask=0022 archive "$commit" control-panel/ | tar -x -C "$stage"
mkdir "$stage/control-panel/suite"
git -c tar.umask=0022 archive "$commit" control-panel/ backup/ recovery/ monitor/ docs/07-RECOVERY.md |
    tar -x -C "$stage/control-panel/suite"
python3 - "$stage" "$destination" "$commit" <<'PY'
from pathlib import Path
import sys
import tarfile

stage = Path(sys.argv[1])
destination, commit = sys.argv[2:]
with tarfile.open(destination, "w:gz", pax_headers={"comment": commit}) as archive:
    archive.add(stage / "control-panel", arcname="control-panel")
PY
