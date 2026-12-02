#!/bin/bash
set -Eeuo pipefail
umask 077
DIR=${TX3_BACKUP_DIR:-/var/backups/tx3}
fallback_conf=/home/hung/.config/rclone/rclone.conf
if [[ -r /etc/tx3-backup/rclone.conf ]]; then fallback_conf=/etc/tx3-backup/rclone.conf; fi
CONF=${TX3_RCLONE_CONF:-$fallback_conf}
BASE=${TX3_BASELINE:-tx3-2026-12-02_030000.tar.gz}
BASE_LEGACY=tx3-2026-12-02_030000.tar.gz
BASE_LEGACY_SHA=bd2c440f8de3ae5db05dd93852e0b24454a104eca1d7186c9927139fca927841
MODE=${1:-backup}
case "$MODE" in backup|sync|verify|request|queued) ;; *) echo "Usage: $0 [backup|sync|verify|request|queued]" >&2; exit 2;; esac
[[ $# -le 1 ]] || exit 2
if [[ $MODE == request || $MODE == queued ]]; then
    queue="$DIR/.pending-backup"
    exec 8>"$DIR/.queue-lock"
    flock 8
    now=$(date +%s)
    pending=
    if [[ -f $queue ]]; then read -r pending < "$queue"; fi
    first=${pending%% *}
    [[ -z $first || $first =~ ^[0-9]{1,12}$ ]] || { echo "Invalid backup request" >&2; exit 1; }
    if [[ $MODE == request ]]; then
        temp=$(mktemp "$DIR/.request.XXXXXX")
        trap 'rm -f -- "$temp"' EXIT
        printf '%s %s\n' "${first:-$now}" "$(cat /proc/sys/kernel/random/uuid)" > "$temp"
        mv -T -- "$temp" "$queue"
        exit 0
    fi
    [[ -n $first ]] && (( now >= first + 900 )) || exit 0
    flock -u 8
    bash "$0" backup 8>&-
    flock 8
    if [[ $(cat -- "$queue") == "$pending" ]]; then rm -- "$queue"; fi
    exit 0
fi
PRUNE=${TX3_PRUNE:-1}
[[ "$PRUNE" == 0 || "$PRUNE" == 1 ]] || exit 2
exec 9>"${TX3_LOCK:-/run/lock/tx3-backup.lock}"
flock -w "${TX3_LOCK_WAIT:-0}" 9 || { echo "TX3 backup lock is busy" >&2; exit 1; }
test -r "$CONF"
if [[ -e "$DIR/$BASE" ]]; then
    test -f "$DIR/$BASE"
    test ! -L "$DIR/$BASE"
    if [[ "$BASE" == "$BASE_LEGACY" ]]; then
        echo "$BASE_LEGACY_SHA  $DIR/$BASE" | sha256sum -c -
    fi
fi

R=(rclone --config "$CONF" --tpslimit 1 --tpslimit-burst 1 --retries 3 --retries-sleep 60s --low-level-retries 5 --contimeout 15s --timeout 60s)

detect_drive_remote() {
    if [[ -n "${TX3_GDRIVE_REMOTE:-}" ]]; then
        local r=$TX3_GDRIVE_REMOTE
        [[ "$r" == *:* ]] || r="${r}:"
        printf '%s\n' "$r"
        return 0
    fi
    "${R[@]}" config dump 2>/dev/null | python3 -c '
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
    "${R[@]}" config dump 2>/dev/null | python3 -c '
import json, sys
try:
    cfg = json.load(sys.stdin)
except Exception:
    cfg = {}
sys.exit(0 if "backupcrypt" in cfg else 1)
'
}

DRIVE_REMOTE=$(detect_drive_remote)
LEGACY_REMOTE=""
if has_crypt_remote; then
    LEGACY_REMOTE="backupcrypt:"
fi

log_cmd() {
    local status=$1 detail=$2 mapped=succeeded rc=0
    if [[ "$status" == error || "$status" == failed ]]; then
        mapped=failed
        rc=1
    fi
    if [[ -f /opt/tx3-panel/cmdlog.py ]]; then
        python3 -B /opt/tx3-panel/cmdlog.py log --action "backup-$MODE" --status "$mapped" \
            --exit-code "$rc" --command "backup.sh $MODE" --output "$detail" >/dev/null 2>&1 || true
    fi
}

A=0
M=0
D=0
V=0
TMP=
META=
COMPLETED=0
restore() {
    local rc=0
    if (( A )); then systemctl start asf.service && A=0 || rc=1; fi
    if (( M )); then systemctl start tx3-asf-monitor.timer && M=0 || rc=1; fi
    if (( D )); then systemctl start AdGuardHome.service && D=0 || rc=1; fi
    if (( V )); then systemctl start vnstat.service && V=0 || rc=1; fi
    return "$rc"
}
cleanup() {
    rc=$?
    trap - EXIT
    restore || rc=1
    if [[ -n "$TMP" ]]; then rm -f -- "$TMP"; fi
    if [[ -n "$META" ]]; then rm -rf -- "$META"; fi
    if (( rc != 0 && COMPLETED == 0 )); then
        log_cmd "error" "backup $MODE failed (rc=$rc)"
    fi
    exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

if [[ "$MODE" == backup ]]; then
    registry=$(dirname -- "$0")/registry.json
    paths=$(python3 - "$registry" <<'REGISTRY'
import json
import re
import sys

with open(sys.argv[1], encoding="utf-8") as source:
    registry = json.load(source)
if registry["schema"] != 1:
    sys.exit("Unsupported backup registry schema")
for service in registry["services"].values():
    for policy in ("required", "optional"):
        for path in service[policy]:
            if not re.fullmatch(r"(?:[a-zA-Z0-9_@.-]+/)*[a-zA-Z0-9_@.-]+", path) or any(
                component in {".", ".."} for component in path.split("/")
            ):
                sys.exit("Invalid backup registry path")
            print(policy, path)
REGISTRY
    )
    files=()
    while read -r policy p; do
        if [[ -e "/$p" ]]; then
            files+=("$p")
        elif [[ "$policy" == required ]]; then
            echo "Missing required backup path: $p" >&2
            exit 1
        fi
    done <<< "$paths"
    (( ${#files[@]} > 0 ))
    FILE="$DIR/tx3-$(date +%Y-%m-%d_%H%M%S).zip"
    [[ ! -e "$FILE" && ! -L "$FILE" ]]
    TMP=$(mktemp "$DIR/.archive.XXXXXX.zip")
    META=$(mktemp -d "$DIR/.metadata.XXXXXX")
    mkdir "$META/.tx3"
    cp -- "$registry" "$META/.tx3/registry.json"
    python3 - "$META/.tx3/manifest.json" "$registry" "${FILE##*/}" "${files[@]}" <<'MANIFEST'
import datetime
import json
from pathlib import Path
import subprocess
import sys

destination, registry_file, archive, *paths = sys.argv[1:]
with open(registry_file, encoding="utf-8") as source:
    registry = json.load(source)
units = {}
for service in registry["services"].values():
    for unit in service["units"]:
        result = subprocess.run(
            ["systemctl", "show", "--property=LoadState,UnitFileState,ActiveState,User,DynamicUser", unit],
            capture_output=True, text=True, check=False,
        )
        units[unit] = dict(
            line.split("=", 1) for line in result.stdout.splitlines() if "=" in line
        )
versions = {}
for label, vfile in (
    ("panel", "/opt/tx3-panel/VERSION"),
    ("monitor", "/opt/tx3-asf-monitor/VERSION"),
    ("backup", "/opt/tx3-backup/VERSION"),
):
    vp = Path(vfile)
    if vp.is_file():
        versions[label] = vp.read_text(encoding="utf-8").strip()

manifest = {
    "schema": 1,
    "archive": archive,
    "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "versions": versions,
    "paths": paths,
    "units": units,
    "reauth_required": registry.get("reauth_required", []),
}
with open(destination, "w", encoding="utf-8") as output:
    json.dump(manifest, output, indent=2)
    output.write("\n")
MANIFEST
    monitor_state=$(systemctl show -p ActiveState --value tx3-asf-monitor.timer)
    asf_state=$(systemctl show -p ActiveState --value asf.service)
    adguard_state=$(systemctl show -p ActiveState --value AdGuardHome.service)
    vnstat_state=$(systemctl show -p ActiveState --value vnstat.service 2>/dev/null || echo inactive)
    vnstat_state=${vnstat_state:-inactive}
    for state in "$monitor_state" "$asf_state" "$adguard_state" "$vnstat_state"; do
        case "$state" in active|inactive|failed) ;; *) echo "Unexpected service state: $state" >&2; exit 1;; esac
    done
    if [[ "$monitor_state" == active ]]; then M=1; systemctl stop tx3-asf-monitor.timer; fi
    systemctl stop tx3-asf-monitor.service
    if [[ "$asf_state" == active ]]; then A=1; systemctl stop asf.service; fi
    # AdGuard rewrites its YAML and filter files at runtime. Keep the firewall
    # loaded while taking a consistent snapshot, then restore the prior state.
    if [[ "$adguard_state" == active ]]; then D=1; systemctl stop AdGuardHome.service; fi
    if [[ "$vnstat_state" == active ]]; then V=1; systemctl stop vnstat.service; fi

    python3 - "/" "$TMP" "$META" "${files[@]}" <<'ZIPBACKUP'
import fnmatch
import hashlib
import os
from pathlib import Path, PurePosixPath
import stat
import sys
import zipfile

root = Path(sys.argv[1])
out_zip = Path(sys.argv[2])
meta_dir = Path(sys.argv[3])
req_paths = sys.argv[4:]

SENSITIVE_OR_BINARY = {
    "etc/tx3-panel/panel-password",
    "etc/tx3-panel-lan/ca.key",
    "var/lib/tailscale",
    "opt/asf/ArchiSteamFarm",
    "opt/AdGuardHome/AdGuardHome",
    "opt/asf/config/logs",
}

def is_excluded(rel_posix: str, name: str) -> bool:
    if name == "__pycache__" or name == "rclone.conf":
        return True
    if fnmatch.fnmatch(name, "*.pyc") or fnmatch.fnmatch(name, "*.log"):
        return True
    for blocked in SENSITIVE_OR_BINARY:
        if rel_posix == blocked or rel_posix.startswith(blocked + "/"):
            return True
    return False

seen_entries = set()
inventory_lines = []

def write_dir_entry(zf: zipfile.ZipFile, arcname: str, st_mode: int):
    arc_dir = arcname.rstrip("/") + "/"
    if arc_dir in seen_entries:
        return
    seen_entries.add(arc_dir)
    info = zipfile.ZipInfo(arc_dir)
    info.external_attr = ((st_mode & 0xFFFF) << 16) | 0x10
    zf.writestr(info, b"")

def write_file_entry(zf: zipfile.ZipFile, src: Path, arcname: str, record_sha: bool):
    if arcname in seen_entries:
        return
    seen_entries.add(arcname)
    st = src.lstat()
    info = zipfile.ZipInfo.from_file(src, arcname)
    info.external_attr = (st.st_mode & 0xFFFF) << 16
    h = hashlib.sha256()
    with src.open("rb") as f, zf.open(info, "w") as dst:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            if record_sha:
                h.update(chunk)
            dst.write(chunk)
    if record_sha:
        inventory_lines.append((arcname, h.hexdigest()))

with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
    for rel in req_paths:
        rel_clean = PurePosixPath(rel).as_posix().strip("/")
        if is_excluded(rel_clean, PurePosixPath(rel_clean).name):
            continue
        target = root / rel_clean
        if target.is_symlink():
            continue
        if target.is_file():
            write_file_entry(zf, target, rel_clean, record_sha=True)
        elif target.is_dir():
            write_dir_entry(zf, rel_clean, target.lstat().st_mode)
            for dirpath, dirnames, filenames in os.walk(target, followlinks=False):
                dp = Path(dirpath)
                rel_dp = dp.relative_to(root).as_posix()
                kept_dirs = []
                for d in sorted(dirnames):
                    sub_rel = f"{rel_dp}/{d}"
                    sub_path = dp / d
                    if sub_path.is_symlink() or is_excluded(sub_rel, d):
                        continue
                    write_dir_entry(zf, sub_rel, sub_path.lstat().st_mode)
                    kept_dirs.append(d)
                dirnames[:] = kept_dirs
                for fn in sorted(filenames):
                    file_rel = f"{rel_dp}/{fn}"
                    file_path = dp / fn
                    if file_path.is_symlink() or not file_path.is_file() or is_excluded(file_rel, fn):
                        continue
                    write_file_entry(zf, file_path, file_rel, record_sha=True)

    inventory_text = "".join(f"{digest}  {name}\n" for name, digest in sorted(inventory_lines))
    (meta_dir / ".tx3" / "inventory.sha256").write_text(inventory_text, encoding="utf-8")

    tx3_dir = meta_dir / ".tx3"
    write_dir_entry(zf, ".tx3", tx3_dir.lstat().st_mode)
    for fn in sorted(("manifest.json", "registry.json", "inventory.sha256")):
        write_file_entry(zf, tx3_dir / fn, f".tx3/{fn}", record_sha=False)

with zipfile.ZipFile(out_zip, "r") as zf:
    bad = zf.testzip()
    if bad is not None:
        sys.exit(f"Local ZIP verification failed on entry: {bad}")
ZIPBACKUP

    mv -T -- "$TMP" "$FILE"
    TMP=
    restore
fi

verify_local_archive() {
    local path=$1
    if [[ "$path" == *.zip ]]; then
        python3 - "$path" <<'VERIFYZIP'
import sys, zipfile
with zipfile.ZipFile(sys.argv[1], "r") as zf:
    bad = zf.testzip()
    if bad is not None:
        sys.exit(f"Corrupt ZIP entry {bad} in {sys.argv[1]}")
VERIFYZIP
    else
        gzip -t -- "$path"
        tar -tzf "$path" >/dev/null
    fi
}

# Reject duplicate archive names, directory collisions and a missing baseline
# before trusting any remote path. JSON preserves names containing newlines.
inventory_remote() {
    local remote=$1 require_base=$2
    "${R[@]}" lsjson "$remote" | python3 -c '
import json
import re
import sys

baseline = sys.argv[1]
require_base = sys.argv[2] == "1"
pattern = r"tx3-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}\.(?:zip|tar\.gz)"
names = set()
for item in json.load(sys.stdin):
    name = item["Name"]
    if re.fullmatch(pattern, name):
        if name in names or item["IsDir"] or item["Path"] != name:
            sys.exit(f"Ambiguous cloud archive: {name}")
        names.add(name)
if require_base and baseline not in names:
    sys.exit(f"Missing cloud baseline: {baseline}")
print(*sorted(names, reverse=True), sep="\n")
' "$BASE" "$require_base"
}

export LC_ALL=C
shopt -s nullglob
local_names=()
for p in "$DIR"/tx3-*.zip "$DIR"/tx3-*.tar.gz; do
    n=${p##*/}
    [[ "$n" =~ ^tx3-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}\.(zip|tar\.gz)$ ]] || continue
    [[ -f "$p" && ! -L "$p" ]] || exit 1
    verify_local_archive "$p"
    local_names+=("$n")
done
if (( ${#local_names[@]} > 0 )); then
    mapfile -t local_names < <(printf '%s\n' "${local_names[@]}" | sort -r)
fi

require_drive_base=0
if [[ -f "$DIR/$BASE" && "$BASE" == *.zip ]]; then
    require_drive_base=1
fi
remote_inventory=$(inventory_remote "$DRIVE_REMOTE" "$require_drive_base")
if [[ "$MODE" != verify ]]; then
    for n in "${local_names[@]}"; do
        if [[ "$n" == *.zip ]]; then
            "${R[@]}" copyto --immutable "$DIR/$n" "$DRIVE_REMOTE$n"
        fi
    done
    remote_inventory=$(inventory_remote "$DRIVE_REMOTE" "$require_drive_base")
fi

declare -A verified=() digests=()
for n in "${local_names[@]}"; do
    if [[ "$n" == *.zip ]]; then
        grep -Fxq -- "$n" <<< "$remote_inventory"
        "${R[@]}" cat "$DRIVE_REMOTE$n" | cmp - "$DIR/$n"
        verified["$n"]=1
        if [[ $MODE == backup ]]; then
            hash=$(sha256sum -- "$DIR/$n")
            digests["$n"]=${hash%% *}
        fi
    elif [[ -n "$LEGACY_REMOTE" ]]; then
        if "${R[@]}" lsjson "$LEGACY_REMOTE" >/dev/null 2>&1; then
            legacy_list=$(inventory_remote "$LEGACY_REMOTE" 0)
            if grep -Fxq -- "$n" <<< "$legacy_list"; then
                "${R[@]}" cat "$LEGACY_REMOTE$n" | cmp - "$DIR/$n"
                verified["$n"]=1
            fi
        fi
    fi
done

# Validate every cloud-only archive on Drive remote before pruning either tier.
mapfile -t remote_names <<< "$remote_inventory"
clean_remote_names=()
for n in "${remote_names[@]}"; do
    [[ -n "$n" ]] || continue
    clean_remote_names+=("$n")
    if [[ -n "${verified[$n]:-}" ]]; then continue; fi
    TMP=$(mktemp "$DIR/.verify.XXXXXX")
    "${R[@]}" cat "$DRIVE_REMOTE$n" > "$TMP"
    verify_local_archive "$TMP"
    verified["$n"]=1
    if [[ $MODE == backup ]]; then
        hash=$(sha256sum -- "$TMP")
        digests["$n"]=${hash%% *}
    fi
    rm -- "$TMP"
    TMP=
done
remote_names=("${clean_remote_names[@]}")

if [[ $MODE == backup && ${#remote_names[@]} -gt 0 ]]; then
    TMP=$(mktemp "$DIR/.catalog.XXXXXX")
    for n in "${remote_names[@]}"; do
        printf '%s %s\n' "${digests[$n]}" "$n"
    done > "$TMP"
    # Publish only fully verified digests. Recovery intersects this catalog with
    # the live remote listing, so retention may safely remove older archives.
    "${R[@]}" copyto --ignore-times "$TMP" "${DRIVE_REMOTE}verified.sha256"
    "${R[@]}" cat "${DRIVE_REMOTE}verified.sha256" | cmp - "$TMP"
    rm -- "$TMP"
    TMP=
fi
echo "All local and cloud archives verified"
publish_status() {
    TMP=$(mktemp "$DIR/.status.XXXXXX")
    python3 - "$TMP" "$DRIVE_REMOTE" "$@" <<'STATUS'
import datetime
import json
import sys

with open(sys.argv[1], "w", encoding="utf-8") as output:
    json.dump({
        "verified_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "remote": sys.argv[2],
        "cloud": sys.argv[3:],
    }, output)
    output.write("\n")
STATUS
    mv -T -- "$TMP" "$DIR/status.json"
    TMP=
}
recovery_sync=$(dirname -- "$0")/rclone-recovery.py
if [[ "$MODE" == backup && -f "$recovery_sync" ]]; then
    python3 "$recovery_sync" "$CONF" "$DIR" ||
        { echo "Rclone recovery copy failed. Check Drive folder permissions and OAuth." >&2; exit 1; }
fi
if [[ "$MODE" == verify || "$PRUNE" == 0 ]]; then
    publish_status "${remote_names[@]}"
    COMPLETED=1
    log_cmd "ok" "backup $MODE verified (${#remote_names[@]} cloud archives)"
    exit 0
fi

count=0
for n in "${local_names[@]}"; do
    [[ "$n" == "$BASE" ]] && continue
    [[ -n "${verified[$n]:-}" ]] || continue
    count=$((count+1))
    if (( count > 2 )); then rm -- "$DIR/$n"; fi
done

retained_cloud=()
for n in "${remote_names[@]}"; do
    if [[ "$n" == "$BASE" ]]; then
        retained_cloud+=("$n")
    fi
done
count=0
for n in "${remote_names[@]}"; do
    [[ "$n" == "$BASE" ]] && continue
    count=$((count+1))
    if (( count > 3 )) && [[ ! -e "$DIR/$n" && ! -L "$DIR/$n" ]] && [[ -n "${verified[$n]:-}" ]]; then
        "${R[@]}" deletefile "$DRIVE_REMOTE$n"
    else
        retained_cloud+=("$n")
    fi
done
publish_status "${retained_cloud[@]}"
COMPLETED=1
log_cmd "ok" "backup $MODE completed (${#retained_cloud[@]} cloud archives retained)"
echo "Retention complete"
