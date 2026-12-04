#!/bin/bash
# Fetch and verify a unified Panel release into a caller-owned private directory.
set -Eeuo pipefail
umask 077
tag=${1:?Specify the release tag}
work=${2:?Specify an empty private working directory}
[[ $tag =~ ^(panel-v[0-9]+\.[0-9]+\.[0-9]+)(-rc\.[0-9]+)?$ ]]
version=${BASH_REMATCH[1]}
[[ -d $work && ! -L $work && -O $work && $(stat -c %a "$work") == 700 ]]
cd "$work"
base=https://github.com/blamag999/tx3-asf-monitor/releases/download/$tag
file=tx3-control-$version.tar.gz
for asset in tx3-release.pub "$file" "$file.sig" "tx3-$version.sha256"; do
    curl --proto '=https' --proto-redir '=https' -fsSL --retry 2 --max-time 180 \
        --max-filesize 8388608 "$base/$asset" -o "$asset"
done
fingerprint=$(openssl pkey -pubin -in tx3-release.pub -outform DER | sha256sum)
[[ ${fingerprint%% *} == daf23a3e71c7b7d344b3980a35e09c015eb5548a940201e598bd9c3853dc98fb ]]
openssl dgst -sha256 -verify tx3-release.pub -signature "$file.sig" "$file"
digest=$(sha256sum "$file")
grep -Fxq "$digest" "tx3-$version.sha256"
mkdir bundle
python3 - "$file" "$version" <<'PY'
from pathlib import PurePosixPath, Path
import sys
import tarfile

with tarfile.open(sys.argv[1], "r:gz") as archive:
    seen = set()
    total = 0
    for entry in archive:
        path = PurePosixPath(entry.name)
        total += entry.size
        if (path.parts[:1] != ("control-panel",) or ".." in path.parts or path in seen
                or not (entry.isfile() or entry.isdir()) or len(seen) >= 500
                or total > 16 * 1024 * 1024):
            sys.exit("Invalid suite archive inventory")
        seen.add(path)
    archive.extractall("bundle", filter="data")
panel = Path("bundle/control-panel")
suite = panel / "suite"
for manifest in (panel / "VERSION", suite / "control-panel/VERSION"):
    if manifest.read_text().strip() != sys.argv[2]:
        sys.exit("Suite version mismatch")
for name in ("tx3-install.sh", "control-panel/install.sh", "monitor/install.sh",
             "backup/install.sh", "backup/aes-install.sh", "backup/recovery_envelope.py",
             "recovery/recover.sh", "recovery/apply.sh", "extensions/home-server/firewall.sh"):
    if not (suite / name).is_file():
        sys.exit(f"Missing suite file: {name}")
PY
