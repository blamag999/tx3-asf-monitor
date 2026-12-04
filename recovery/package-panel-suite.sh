#!/bin/bash
# Preserve the legacy updater's control-panel-only archive layout.
set -Eeuo pipefail
commit=$1
destination=$(realpath -m -- "$2")
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
git -c tar.umask=0022 archive "$commit" control-panel/ | tar -x -C "$stage"
mkdir "$stage/control-panel/suite"
paths=(control-panel/ backup/ recovery/ monitor/ docs/07-RECOVERY.md)
if [[ ${3:-} == --unified ]]; then
    paths+=(tx3-install.sh extensions/home-server/ asf/systemd/ armbian/ssh/ optimization/tx3-cpufreq.sh optimization/tx3-journal-persistent.sh optimization/tx3-journal-nocow.sh optimization/tx3-radio.sh)
fi
git -c tar.umask=0022 archive "$commit" "${paths[@]}" |
    tar -x -C "$stage/control-panel/suite"
python3 - "$stage" "$destination" "$commit" "$(git show -s --format=%ct "$commit")" <<'PY'
import gzip
from pathlib import Path
import sys
import tarfile

stage = Path(sys.argv[1])
destination, commit = sys.argv[2:4]
timestamp = int(sys.argv[4])

def normalize(info):
    info.uid = info.gid = 0
    info.uname = info.gname = ""
    info.mtime = timestamp
    if info.isdir():
        info.mode = 0o775
    return info

with open(destination, "wb") as output, gzip.GzipFile(filename="", fileobj=output, mode="wb", mtime=0) as compressed:
    with tarfile.open(fileobj=compressed, mode="w", pax_headers={"comment": commit}) as archive:
        archive.add(stage / "control-panel", arcname="control-panel", filter=normalize)
PY
