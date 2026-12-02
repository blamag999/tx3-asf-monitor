#!/bin/bash
set -Eeuo pipefail
umask 077
script_dir=$(cd -- "$(dirname -- "$0")" && pwd)
baseline=tx3-2026-12-02_030000.tar.gz
baseline_sha=bd2c440f8de3ae5db05dd93852e0b24454a104eca1d7186c9927139fca927841
pattern='^tx3-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}\.tar\.gz$'
conf= snapshot= digest= resume=0 mode=
usage() {
    cat <<'HELP'
Usage: recover.sh --rclone-conf FILE [--latest | --snapshot NAME]
                  [--sha256 DIGEST] [--resume] [--dry-run | --verify-only | --stage-only]
HELP
}
fail() { printf '%s\n' "$1" >&2; exit 1; }
while (( $# )); do
    case "$1" in
        --rclone-conf|--snapshot|--sha256)
            (( $# >= 2 )) && [[ $2 != --* ]] || fail "Missing value for $1"
            case "$1" in
                --rclone-conf) conf=$(realpath -- "$2") ;;
                --snapshot) [[ -z $snapshot ]] || fail "Choose one snapshot"; snapshot=$2 ;;
                --sha256) digest=$2 ;;
            esac
            shift ;;
        --latest) [[ -z $snapshot ]] || fail "Choose one snapshot"; snapshot=latest ;;
        --resume) resume=1 ;;
        --dry-run|--verify-only|--stage-only) [[ -z $mode ]] || fail "Choose one mode"; mode=$1 ;;
        --help|-h) usage; exit 0 ;;
        *) usage >&2; exit 2 ;;
    esac
    shift
done
mode=${mode:-apply}
if [[ $mode == apply ]]; then
    [[ $EUID == 0 && $(uname -m) == aarch64 && -r /etc/armbian-release ]] ||
        fail "System recovery requires root on Armbian ARM64"
    [[ $(. /etc/os-release; printf '%s' "${VERSION_CODENAME:-}") == bookworm ]] ||
        fail "This recovery bundle targets Armbian Bookworm"
    (( $(df -PM / | awk 'END {print $4}') >= 512 )) || fail "At least 512 MiB free is required"
    for path in /opt/asf/ArchiSteamFarm /opt/tx3-panel/VERSION /opt/tx3-backup/backup.sh; do
        [[ ! -e $path || $resume == 1 ]] || fail "Use a freshly booted TX3 for system recovery"
    done
    missing=0
    for tool in rclone curl unzip openssl; do
        command -v "$tool" >/dev/null || missing=1
    done
    if (( missing )) || ! dpkg-query -W -f='${Status}' libicu72 2>/dev/null | grep -qx 'install ok installed'; then
        apt-get update
        apt-get install -y rclone ca-certificates curl unzip openssl libicu72
    fi
fi
[[ -f $conf && -r $conf ]] || fail "Supply a readable rclone configuration"
[[ -z $digest || $digest =~ ^[0-9a-f]{64}$ ]] || fail "Invalid SHA-256 digest"
for executable in rclone python3 flock sha256sum realpath; do
    command -v "$executable" >/dev/null || fail "Missing dependency: $executable"
done
if (( ! resume )) && [[ -n $digest && ( -z $snapshot || $snapshot == latest ) ]]; then
    fail "Choose an explicit snapshot with --sha256"
fi
[[ -n $snapshot ]] || snapshot=latest
[[ $snapshot == latest || $snapshot =~ $pattern ]] || fail "Invalid snapshot name"

if [[ $mode == apply ]]; then
    state=/var/lib/tx3-recovery
else
    state=${TX3_RECOVERY_STATE:-${XDG_STATE_HOME:-$HOME/.local/state}/tx3-recovery}
fi
mkdir -p -m 700 -- "$state"
[[ -d $state && ! -L $state && -O $state && $(stat -c '%a' "$state") == 700 ]] ||
    fail "Recovery state directory must be private and owned by the current user"
exec 9>"$state/lock"
flock -n 9 || fail "Another recovery is in progress"
rclone_command=(rclone --config "$conf" --contimeout 15s --timeout 60s)
remote=backupcrypt:
# Use an authenticated Crypt listing and reject ambiguous names.
if (( resume )); then
    [[ -f $state/checkpoint.json ]] || fail "No recovery checkpoint"
    saved=$(python3 - "$state/checkpoint.json" <<'PY'
import json
import sys
with open(sys.argv[1], encoding="utf-8") as stream:
    checkpoint = json.load(stream)
print(checkpoint["snapshot"], checkpoint["sha256"], checkpoint["phase"])
PY
    )
    read -r saved_snapshot saved_digest saved_phase <<< "$saved"
    if [[ $mode == apply && $saved_phase == completed ]]; then
        printf 'System recovery already completed for %s\n' "$saved_snapshot"
        exit 0
    fi
    [[ $saved_snapshot =~ $pattern && $saved_digest =~ ^[0-9a-f]{64}$ ]] || fail "Invalid recovery checkpoint"
    [[ $snapshot == latest || $snapshot == "$saved_snapshot" ]] || fail "Snapshot differs from checkpoint"
    [[ -z $digest || $digest == "$saved_digest" ]] || fail "Digest differs from checkpoint"
    snapshot=$saved_snapshot
    digest=$saved_digest
else
    inventory=$("${rclone_command[@]}" lsjson "$remote" | python3 -c '
import json
import re
import sys
names = set()
for entry in json.load(sys.stdin):
    name = entry["Name"]
    if re.fullmatch(sys.argv[1], name):
        if entry["Path"] != name or entry["IsDir"] or name in names:
            sys.exit("Ambiguous snapshot listing")
        names.add(name)
print(*sorted(names, reverse=True), sep="\n")
' "$pattern")
    catalog=$("${rclone_command[@]}" cat "${remote}verified.sha256" 2>/dev/null) || catalog=
    catalog_digest() {
        python3 -c '
import re
import sys
matches = [line.split()[0] for line in sys.stdin.read().splitlines()
           if re.fullmatch(r"[0-9a-f]{64} " + re.escape(sys.argv[1]), line)]
if len(matches) == 1:
    print(matches[0])
else:
    sys.exit(1)
' "$1" <<< "$catalog"
    }
    if [[ $snapshot == latest ]]; then
        snapshot=
        while IFS= read -r name; do
            [[ $name =~ $pattern ]] || continue
            if [[ -n $digest || $name == "$baseline" ]] ||
               catalog_digest "$name" >/dev/null; then
                snapshot=$name
                break
            fi
        done <<< "$inventory"
        [[ -n $snapshot ]] || fail "No verified snapshot found"
    else
        grep -Fxq -- "$snapshot" <<< "$inventory" || fail "Snapshot not found in Crypt"
    fi
fi
if [[ $snapshot == "$baseline" ]]; then
    [[ -z $digest || $digest == "$baseline_sha" ]] || fail "Baseline checksum is pinned"
    digest=$baseline_sha
elif [[ -z $digest ]]; then
    digest=$(catalog_digest "$snapshot") ||
        fail "No verified checksum for snapshot. Supply a trusted digest with --sha256."
fi
[[ $digest =~ ^[0-9a-f]{64}$ ]] || fail "Invalid snapshot checksum"
printf 'Snapshot: %s\n' "$snapshot"
[[ $mode != --dry-run ]] || exit 0

archive="$state/$snapshot"
staged="$state/${snapshot%.tar.gz}"
temporary=
trap '[[ -z $temporary ]] || rm -f -- "$temporary"' EXIT
checkpoint() {
    python3 - "$state" "$snapshot" "$digest" "$1" <<'PY'
import json
from pathlib import Path
import os
import sys
import tempfile

directory, snapshot, digest, phase = sys.argv[1:]
with tempfile.NamedTemporaryFile(mode="w", dir=directory, delete=False) as output:
    json.dump({"snapshot": snapshot, "sha256": digest, "phase": phase}, output)
    output.flush()
    os.fsync(output.fileno())
os.replace(output.name, Path(directory) / "checkpoint.json")
PY
}
checkpoint selected
download() {
    local name=$1 hash=$2 destination=$3
    if [[ -f $destination ]] && printf '%s  %s\n' "$hash" "$destination" | sha256sum -c --status; then return; fi
    temporary=$(mktemp "$state/.archive.XXXXXX")
    "${rclone_command[@]}" cat "$remote$name" > "$temporary" ||
        fail "Snapshot download failed. Check Drive access and Google OAuth."
    printf '%s  %s\n' "$hash" "$temporary" | sha256sum -c --status || fail "Snapshot checksum mismatch"
    mv -T -- "$temporary" "$destination"
    temporary=
}
download "$snapshot" "$digest" "$archive"
if [[ $mode == apply ]]; then
    if [[ ! -f "$state/apply.started" ]]; then
        for path in /opt/asf/ArchiSteamFarm /opt/tx3-panel/VERSION /opt/tx3-backup/backup.sh; do
            [[ ! -e $path ]] || fail "Resume requires a recovery started on a fresh TX3"
        done
    fi
    download "$baseline" "$baseline_sha" "$state/$baseline"
    apply_stage=$(mktemp -d "$state/.apply.XXXXXX")
    trap '[[ -z $temporary ]] || rm -f -- "$temporary"; rm -rf -- "$apply_stage"' EXIT
    python3 "$script_dir/stage.py" "$archive" --sha256 "$digest" --stage "$apply_stage/data"
    touch "$state/apply.started"
    checkpoint applying
    bash "$script_dir/apply.sh" "$apply_stage/data" "$state" "$conf" "$state/$baseline"
    checkpoint completed
    exit 0
fi
if [[ $mode == --stage-only ]]; then
    if [[ -e $staged || -L $staged ]]; then
        fail "Staging directory already exists: $staged"
    fi
    python3 "$script_dir/stage.py" "$archive" --sha256 "$digest" --stage "$staged"
    checkpoint staged
    printf 'Staged at %s\n' "$staged"
else
    python3 "$script_dir/stage.py" "$archive" --sha256 "$digest"
    checkpoint verified
fi
