#!/bin/bash
# Shared pinned ARM64 payload for fresh installation and recovery.
adguard_vendor() {
    local work=$1 archive archive_sha archive_url
    version=v1.0.1
    archive_sha=65f64d207757b6335a79cae2c4de5576c61d42baefd09486dab4df8102ffd34e
    archive_url=https://github.com/AdguardTeam/AdGuardHome/releases/download/v1.0.1/AdGuardHome_linux_arm64.tar.gz
    archive=${TX3_ADGUARD_VENDOR_CACHE:-$work/adguard.tar.gz}
    if [[ ! -f "$archive" ]]; then
        curl --proto '=https' --proto-redir '=https' -fLsS --retry 2 --connect-timeout 10 --max-time 180 \
        -o "$work/vendor.tar.gz" "$archive_url"
        mv -T "$work/vendor.tar.gz" "$archive"
    fi
    printf '%s  %s\n' "$archive_sha" "$archive" | sha256sum -c --status || {
        echo "AdGuard Home archive checksum mismatch" >&2; exit 1;
    }
    python3 - "$archive" "$work/unpack" <<'PY'
import pathlib
import sys
import tarfile

archive, destination = sys.argv[1:]
with tarfile.open(archive, "r:gz") as source:
    for item in source.getmembers():
        path = pathlib.PurePosixPath(item.name)
        if path.is_absolute() or ".." in path.parts or item.issym() or item.islnk() or not (item.isdir() or item.isfile()):
            raise SystemExit(f"Unsafe AdGuard release member: {item.name}")
    source.extractall(destination, filter="data")
PY
    binary=$(find "$work/unpack" -type f -name AdGuardHome -print -quit)
    [[ -n $binary ]] || { echo "AdGuard release has no binary" >&2; exit 1; }
}
