#!/bin/bash
set -Eeuo pipefail
umask 077
script_dir=$(cd -- "$(dirname -- "$0")" && pwd)
baseline=${TX3_BASELINE:-}
baseline_sha=${TX3_BASELINE_SHA256:-}
pattern='^tx3-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}\.(zip|tar\.gz)$'
conf= snapshot= digest= resume=0 mode= local_file= remote_override= password_registry= password_file= recovery_key=
usage() {
    cat <<'HELP'
Usage: recover.sh (--rclone-conf FILE | --local FILE) [--remote REMOTE]
                  [--latest | --snapshot NAME] [--sha256 DIGEST]
                  [--password-registry FILE | --password-file FILE | --recovery-key FILE]
                  [--resume] [--dry-run | --verify-only | --stage-only]
HELP
}
fail() { printf '%s\n' "$1" >&2; exit 1; }
original_args=("$@")
while (( $# )); do
    case "$1" in
        --rclone-conf|--snapshot|--sha256|--local|--remote|--password-registry|--password-file|--recovery-key)
            (( $# >= 2 )) && [[ $2 != --* ]] || fail "Missing value for $1"
            case "$1" in
                --rclone-conf) conf=$(realpath -- "$2") ;;
                --snapshot) [[ -z $snapshot ]] || fail "Choose one snapshot"; snapshot=$2 ;;
                --sha256) digest=$2 ;;
                --local) local_file=$(realpath -- "$2") ;;
                --remote) remote_override=$2 ;;
                --password-registry) password_registry=$2 ;;
                --password-file) password_file=$2 ;;
                --recovery-key) recovery_key=$(realpath -- "$2") ;;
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
if [[ -n "$baseline$baseline_sha" ]]; then
    [[ $baseline =~ $pattern && $baseline_sha =~ ^[0-9a-f]{64}$ ]] ||
        fail "Configure TX3_BASELINE and TX3_BASELINE_SHA256 together"
fi
[[ -z $password_registry || -z $password_file ]] || fail "Choose one credential input"
if [[ -n $recovery_key && $mode != --dry-run ]]; then
    [[ -z $password_registry$password_file && -f $recovery_key && -r $recovery_key ]] || fail "Choose one readable recovery credential input"
    command -v openssl >/dev/null || fail "Missing dependency: openssl"
    (
        envelope_python=${TX3_BACKUP_PYTHON:-python3}
        if [[ $mode == apply && $EUID == 0 && $(uname -m) == aarch64 && -r /etc/armbian-release &&
              $(. /etc/os-release; printf '%s' "${VERSION_CODENAME:-}") == bookworm ]]; then
            if ! dpkg-query -W -f='${Status}' python3-venv 2>/dev/null | grep -qx 'install ok installed'; then
                apt-get update
                DEBIAN_FRONTEND=noninteractive apt-get install -y python3-venv
            fi
            bash "$script_dir/../backup/aes-install.sh"
            envelope_python=$(bash "$script_dir/../backup/aes-install.sh" --path)
        fi
        private=$(mktemp -d)
        trap 'rm -rf -- "$private"' EXIT
        "$envelope_python" - "$script_dir/../backup" "$recovery_key" "$private/passwords.json" <<'RECOVERY_KEY'
from getpass import getpass
from pathlib import Path
import sys
import warnings
from getpass import GetPassWarning

sys.path.insert(0, sys.argv[1])
from recovery_envelope import import_envelope

warnings.simplefilter("error", GetPassWarning)
with Path(sys.argv[2]).open("rb") as source:
    data = source.read(1024 * 1024 + 1)
if len(data) > 1024 * 1024:
    sys.exit("Recovery Key exceeds size limit")
try:
    import_envelope(data, getpass("Recovery Key password: "), Path(sys.argv[3]))
except (OSError, ValueError, EOFError):
    sys.exit("Recovery Key could not be authenticated or imported")
RECOVERY_KEY
        args=()
        set -- "${original_args[@]}"
        while (( $# )); do
            if [[ $1 == --recovery-key ]]; then shift 2; else args+=("$1"); shift; fi
        done
        bash "$0" "${args[@]}" --password-registry "$private/passwords.json"
    )
    exit
fi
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
    for tool in rclone curl unzip openssl vnstat iptables ip; do
        command -v "$tool" >/dev/null || missing=1
    done
    if (( missing )) || ! dpkg-query -W -f='${Status}\n' libicu72 python3-venv 2>/dev/null | grep -cx 'install ok installed' | grep -qx 2; then
        apt-get update
        apt-get install -y rclone ca-certificates curl unzip openssl libicu72 python3-venv vnstat iptables iproute2
    fi
fi

if [[ -n $local_file ]]; then
    [[ -f $local_file && -r $local_file ]] || fail "Supply a readable local archive file"
    [[ -z $snapshot ]] || fail "Do not combine --local with --snapshot/--latest"
    if [[ $mode == apply && -z $digest ]]; then
        fail "Supply a trusted --sha256 digest when applying a local snapshot"
    fi
    snapshot=${local_file##*/}
else
    [[ -f $conf && -r $conf ]] || fail "Supply a readable rclone configuration or --local FILE"
    command -v rclone >/dev/null || fail "Missing dependency: rclone"
fi
[[ -z $digest || $digest =~ ^[0-9a-f]{64}$ ]] || fail "Invalid SHA-256 digest"
for executable in python3 flock sha256sum realpath; do
    command -v "$executable" >/dev/null || fail "Missing dependency: $executable"
done
if [[ -z $local_file ]] && (( ! resume )) && [[ -n $digest && ( -z $snapshot || $snapshot == latest ) ]]; then
    fail "Choose an explicit snapshot with --sha256"
fi
[[ -n $snapshot ]] || snapshot=latest
if [[ -z $local_file ]]; then
    [[ $snapshot == latest || $snapshot =~ $pattern ]] || fail "Invalid snapshot name"
fi

if [[ $mode == --dry-run ]]; then
    state=$(mktemp -d)
    trap 'rm -rf -- "$state"' EXIT
elif [[ $mode == apply ]]; then
    state=/var/lib/tx3-recovery
else
    state=${TX3_RECOVERY_STATE:-${XDG_STATE_HOME:-$HOME/.local/state}/tx3-recovery}
fi
mkdir -p -m 700 -- "$state"
[[ -d $state && ! -L $state && -O $state && $(stat -c '%a' "$state") == 700 ]] ||
    fail "Recovery state directory must be private and owned by the current user"
exec 9>"$state/lock"
flock -n 9 || fail "Another recovery is in progress"

remote=
if [[ -z $local_file ]]; then
    rclone_command=(rclone --config "$conf" --contimeout 15s --timeout 60s)
    detect_drive_remote() {
        if [[ -n $remote_override ]]; then
            local r=$remote_override
            [[ $r == *:* ]] || r="${r}:"
            printf '%s\n' "$r"
            return 0
        fi
        if [[ -n ${TX3_GDRIVE_REMOTE:-} ]]; then
            local r=$TX3_GDRIVE_REMOTE
            [[ $r == *:* ]] || r="${r}:"
            printf '%s\n' "$r"
            return 0
        fi
        "${rclone_command[@]}" config dump 2>/dev/null | python3 -c '
import json, sys
try:
    cfg = json.load(sys.stdin)
except Exception:
    cfg = {}
if "backupdrive" in cfg and cfg["backupdrive"].get("type") == "drive":
    print("backupdrive:")
    sys.exit(0)
for name, item in cfg.items():
    if name != "tx3recovery" and isinstance(item, dict) and item.get("type") == "drive":
        print(f"{name}:")
        sys.exit(0)
print("backupdrive:")
'
    }
    has_crypt_remote() {
        "${rclone_command[@]}" config dump 2>/dev/null | python3 -c '
import json, sys
try:
    cfg = json.load(sys.stdin)
except Exception:
    cfg = {}
sys.exit(0 if "backupcrypt" in cfg else 1)
'
    }
    drive_remote=$(detect_drive_remote)
    remote=$drive_remote
fi

list_remote_inventory() {
    local r=$1
    "${rclone_command[@]}" lsjson "$r" 2>/dev/null | python3 -c '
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
' "$pattern"
}

catalog_digest_for() {
    local cat_text=$1 target=$2
    python3 -c '
import re
import sys
matches = [line.split()[0] for line in sys.stdin.read().splitlines()
           if re.fullmatch(r"[0-9a-f]{64} " + re.escape(sys.argv[1]), line)]
if len(matches) == 1:
    print(matches[0])
else:
    sys.exit(1)
' "$target" <<< "$cat_text"
}

if [[ -n $local_file ]]; then
    actual_sha=$(sha256sum -- "$local_file")
    actual_sha=${actual_sha%% *}
    if [[ -n $digest ]]; then
        [[ $digest == "$actual_sha" ]] || fail "Local archive checksum mismatch"
    else
        digest=$actual_sha
    fi
elif (( resume )); then
    [[ -f $state/checkpoint.json ]] || fail "No recovery checkpoint"
    saved=$(python3 - "$state/checkpoint.json" <<'PY'
import json
import sys
with open(sys.argv[1], encoding="utf-8") as stream:
    checkpoint = json.load(stream)
print(checkpoint["snapshot"], checkpoint["sha256"], checkpoint["phase"], checkpoint.get("remote", ""))
PY
    )
    read -r saved_snapshot saved_digest saved_phase saved_remote <<< "$saved"
    if [[ $mode == apply && $saved_phase == completed ]]; then
        printf 'System recovery already completed for %s\n' "$saved_snapshot"
        exit 0
    fi
    [[ $saved_snapshot =~ $pattern && $saved_digest =~ ^[0-9a-f]{64}$ ]] || fail "Invalid recovery checkpoint"
    [[ $snapshot == latest || $snapshot == "$saved_snapshot" ]] || fail "Snapshot differs from checkpoint"
    [[ -z $digest || $digest == "$saved_digest" ]] || fail "Digest differs from checkpoint"
    snapshot=$saved_snapshot
    digest=$saved_digest
    if [[ -n $saved_remote ]]; then
        remote=$saved_remote
    fi
else
    candidates=("$drive_remote")
    if [[ -z $remote_override ]] && has_crypt_remote; then
        candidates+=("backupcrypt:")
    fi

    found_snapshot=
    found_remote=
    found_catalog=

    if [[ $snapshot == latest ]]; then
        for cand in "${candidates[@]}"; do
            inv=$(list_remote_inventory "$cand" || true)
            [[ -n $inv ]] || continue
            cat_text=$("${rclone_command[@]}" cat "${cand}verified.sha256" 2>/dev/null) || cat_text=
            while IFS= read -r name; do
                [[ $name =~ $pattern ]] || continue
                if [[ -n $digest || $name == "$baseline" ]] ||
                   catalog_digest_for "$cat_text" "$name" >/dev/null; then
                    found_snapshot=$name
                    found_remote=$cand
                    found_catalog=$cat_text
                    break
                fi
            done <<< "$inv"
            [[ -n $found_snapshot ]] && break
        done
        [[ -n $found_snapshot ]] || fail "No verified snapshot found"
        snapshot=$found_snapshot
        remote=$found_remote
        catalog=$found_catalog
    else
        for cand in "${candidates[@]}"; do
            inv=$(list_remote_inventory "$cand" || true)
            if grep -Fxq -- "$snapshot" <<< "$inv"; then
                found_remote=$cand
                found_catalog=$("${rclone_command[@]}" cat "${cand}verified.sha256" 2>/dev/null) || found_catalog=
                break
            fi
        done
        [[ -n $found_remote ]] || fail "Snapshot not found in remote storage"
        remote=$found_remote
        catalog=$found_catalog
    fi
fi

if [[ -z $local_file ]]; then
    if [[ $snapshot == "$baseline" ]]; then
        [[ -z $digest || $digest == "$baseline_sha" ]] || fail "Baseline checksum is pinned"
        digest=$baseline_sha
    elif [[ -z $digest ]]; then
        digest=$(catalog_digest_for "${catalog:-}" "$snapshot") ||
            fail "No verified checksum for snapshot. Supply a trusted digest with --sha256."
    fi
fi
[[ $digest =~ ^[0-9a-f]{64}$ ]] || fail "Invalid snapshot checksum"
printf 'Snapshot: %s\n' "$snapshot"
[[ $mode != --dry-run ]] || exit 0

if [[ -n $local_file ]]; then
    archive=$local_file
else
    archive="$state/$snapshot"
fi
staged_name=${snapshot%.zip}
staged_name=${staged_name%.tar.gz}
staged="$state/$staged_name"
temporary=
trap '[[ -z $temporary ]] || rm -f -- "$temporary"' EXIT
checkpoint() {
    python3 - "$state" "$snapshot" "$digest" "$1" "$remote" <<'PY'
import json
from pathlib import Path
import os
import sys
import tempfile

directory, snapshot, digest, phase, remote = sys.argv[1:]
with tempfile.NamedTemporaryFile(mode="w", dir=directory, delete=False) as output:
    json.dump({"snapshot": snapshot, "sha256": digest, "phase": phase, "remote": remote}, output)
    output.flush()
    os.fsync(output.fileno())
os.replace(output.name, Path(directory) / "checkpoint.json")
PY
}
checkpoint selected
download() {
    local name=$1 hash=$2 destination=$3 src_remote=$4
    if [[ -f $destination ]] && printf '%s  %s\n' "$hash" "$destination" | sha256sum -c --status; then return; fi
    temporary=$(mktemp "$state/.archive.XXXXXX")
    local available limit
    available=$(df -PB1 -- "$state" | awk 'END {print $4}')
    limit=$((16 * 1024 * 1024 * 1024))
    if (( available - 64 * 1024 * 1024 < limit )); then
        limit=$((available - 64 * 1024 * 1024))
    fi
    (( limit > 0 )) || fail "Insufficient disk space to download the snapshot"
    "${rclone_command[@]}" cat --count "$((limit + 1))" "$src_remote$name" > "$temporary" ||
        fail "Snapshot download failed. Check Drive access and Google OAuth."
    (( $(stat -c '%s' "$temporary") <= limit )) || fail "Snapshot exceeds the download size limit"
    printf '%s  %s\n' "$hash" "$temporary" | sha256sum -c --status || fail "Snapshot checksum mismatch"
    mv -T -- "$temporary" "$destination"
    temporary=
}
if [[ -z $local_file ]]; then
    download "$snapshot" "$digest" "$archive" "$remote"
fi
stage_python=python3
stage_credentials=()
if [[ -n $password_registry ]]; then stage_credentials+=(--password-registry "$password_registry"); fi
if [[ -n $password_file ]]; then stage_credentials+=(--password-file "$password_file"); fi
if python3 - "$archive" <<'AES'
import sys
import zipfile

with open(sys.argv[1], "rb") as stream:
    record = zipfile._EndRecData(stream)
sys.exit(0 if record and record[zipfile._ECD_COMMENT].startswith(b"TX3-AES") else 1)
AES
then
    aes_install="$script_dir/../backup/aes-install.sh"
    if [[ -n ${TX3_BACKUP_PYTHON:-} ]]; then
        stage_python=$TX3_BACKUP_PYTHON
    elif [[ $EUID == 0 ]]; then
        bash "$aes_install"
        stage_python=$(bash "$aes_install" --path)
    fi
    "$stage_python" -c 'import pyzipper' ||
        fail "Provision the pinned AES runtime before reading AES snapshots"
    if [[ $mode == apply && -z $password_registry ]]; then
        fail "Supply the password history from a verified recovery bundle with --password-registry"
    fi
fi
stage_snapshot() {
    "$stage_python" "$script_dir/stage.py" "$archive" --sha256 "$digest" "${stage_credentials[@]}" "$@"
}
if [[ $mode == apply ]]; then
    if [[ ! -f "$state/apply.started" ]]; then
        for path in /opt/asf/ArchiSteamFarm /opt/tx3-panel/VERSION /opt/tx3-backup/backup.sh; do
            [[ ! -e $path ]] || fail "Resume requires a recovery started on a fresh TX3"
        done
    fi
    apply_stage=$(mktemp -d "$state/.apply.XXXXXX")
    trap '[[ -z $temporary ]] || rm -f -- "$temporary"; rm -rf -- "$apply_stage"' EXIT
    stage_snapshot --stage "$apply_stage/data"
    touch "$state/apply.started"
    checkpoint applying
    bash "$script_dir/apply.sh" "$apply_stage/data" "$state" "${conf:-}" "$archive" "$password_registry"
    checkpoint completed
    exit 0
fi
if [[ $mode == --stage-only ]]; then
    if [[ -e $staged || -L $staged ]]; then
        fail "Staging directory already exists: $staged"
    fi
    stage_snapshot --stage "$staged"
    checkpoint staged
    printf 'Staged at %s\n' "$staged"
else
    stage_snapshot
    checkpoint verified
fi
