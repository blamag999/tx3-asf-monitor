#!/bin/bash
set -Eeuo pipefail
umask 077
DIR=${TX3_BACKUP_DIR:-/var/backups/tx3}
CONF=${TX3_RCLONE_CONF:-/etc/tx3-backup/rclone.conf}
BASE=${TX3_BASELINE:-}
BASE_SHA=${TX3_BASELINE_SHA256:-}
BASE_ENV=${TX3_BASELINE_ENV:-/etc/tx3-backup/baseline.env}
if [[ -z "$BASE$BASE_SHA" && -f "$BASE_ENV" && ! -L "$BASE_ENV" && -O "$BASE_ENV" && $(stat -c '%a' "$BASE_ENV") == 600 ]]; then
    while IFS='=' read -r k v; do
        case "$k" in
            TX3_BASELINE) BASE=$v ;;
            TX3_BASELINE_SHA256) BASE_SHA=$v ;;
        esac
    done < "$BASE_ENV"
fi
KEYS=${TX3_PASSWORD_REGISTRY:-/etc/tx3-backup/passwords.json}
script_dir=$(cd -- "$(dirname -- "$0")" && pwd)
aes_python=${TX3_BACKUP_PYTHON:-/opt/tx3-backup-aes/pyzipper-0.4.0-pycryptodomex-3.24.2/bin/python}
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
# rclone can refresh its token, so keep the config owner-writeable.
[[ -f $CONF && ! -L $CONF && -O $CONF && $(stat -c '%a' "$CONF") == 600 ]] ||
    { echo "rclone config must be an owner-only regular file (mode 600)" >&2; exit 1; }
if [[ -n "$BASE$BASE_SHA" ]]; then
    [[ "$BASE" =~ ^tx3-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}\.(zip|tar\.gz)$ &&
        "$BASE_SHA" =~ ^[0-9a-f]{64}$ ]] || exit 1
    [[ -f "$DIR/$BASE" && ! -L "$DIR/$BASE" ]]
    printf '%s  %s\n' "$BASE_SHA" "$DIR/$BASE" | sha256sum -c --status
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
    ENC_CFG=${TX3_ENCRYPTION_CONFIG:-/etc/tx3-backup/encryption.json}
    ENC_ENABLED=$(python3 - "$script_dir" "$ENC_CFG" "$KEYS" <<'ENCCHK'
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import password_lifecycle as pl
print("1" if pl.get_encryption_enabled(Path(sys.argv[2]), Path(sys.argv[3])) else "0")
ENCCHK
    )
    if [[ "$ENC_ENABLED" == "1" ]]; then
        # Verify that a standalone recovery copy is ready before stopping services.
        "$aes_python" "$script_dir/rclone-recovery.py" "$CONF" "$DIR" --registry "$KEYS" --lock-held
    fi
    registry="$script_dir/registry.json"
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

    fingerprint=$("$aes_python" - "/" "$TMP" "$META" "$KEYS" "$script_dir" "$ENC_ENABLED" "${files[@]}" <<'ZIPBACKUP'
import fnmatch
import hashlib
import hmac
import json
import os
from pathlib import Path, PurePosixPath
import sys
import zipfile

root = Path(sys.argv[1])
out_zip = Path(sys.argv[2])
meta_dir = Path(sys.argv[3])
sys.path.insert(0, sys.argv[5])
enc_enabled = sys.argv[6] == "1"
from aes_archive import add_file, key_bytes, read_registry, verify, writer

req_paths = sys.argv[7:]
if enc_enabled:
    keys = read_registry(Path(sys.argv[4]))
    generation = keys["active"]
    fingerprint = hmac.new(bytes.fromhex(keys["fingerprint_key"]), digestmod=hashlib.sha256)
    fingerprint.update(generation.encode())
else:
    keys = None
    generation = "plain"
    fingerprint = hashlib.sha256()
    fingerprint.update(b"TX3-PLAIN1")
for name in ("manifest.json", "registry.json"):
    data = json.loads((meta_dir / ".tx3" / name).read_text(encoding="utf-8"))
    if name == "manifest.json":
        del data["created_at"]
        del data["archive"]
    fingerprint.update(json.dumps(data, sort_keys=True, separators=(",", ":")).encode())

SENSITIVE_OR_BINARY = {
    "etc/tx3-panel/panel-password",
    "etc/tx3-panel-lan/ca.key",
    "var/lib/tailscale",
    "opt/asf/ArchiSteamFarm",
    "opt/AdGuardHome/AdGuardHome",
    "opt/asf/config/logs",
    "etc/tx3-backup/passwords.json",
    "etc/tx3-backup/passwords.json.pending",
    "etc/tx3-backup/passwords.json.bundle",
    "etc/tx3-backup/recovery-key.enc",
}

def is_excluded(rel_posix: str, name: str) -> bool:
    if name in {"__pycache__", "rclone.conf", "tx3-release.key", "tx3-release.pem"}:
        return True
    if fnmatch.fnmatch(name, "*.pyc") or fnmatch.fnmatch(name, "*.log"):
        return True
    for blocked in SENSITIVE_OR_BINARY:
        if rel_posix == blocked or rel_posix.startswith(blocked + "/"):
            return True
    return False

seen_entries = set()
inventory_lines = []

def record_mode(name, mode, digest=None):
    if any(ord(character) < 32 for character in name):
        raise ValueError("Invalid control character in backup path")
    fingerprint.update(json.dumps([name, mode & 0o777, digest]).encode())


def write_dir_entry(zf, arcname, st_mode):
    arc_dir = arcname.rstrip("/") + "/"
    if arc_dir in seen_entries:
        return
    seen_entries.add(arc_dir)
    info = zf.zipinfo_cls(arc_dir)
    info.external_attr = ((st_mode & 0xFFFF) << 16) | 0x10
    zf.writestr(info, b"", compress_type=zf.compression, compresslevel=zf.compresslevel)
    record_mode(arc_dir, st_mode)


def write_file_entry(zf, src, arcname, record_sha):
    if arcname in seen_entries:
        return
    seen_entries.add(arcname)
    digest = add_file(zf, src, arcname)
    if record_sha:
        inventory_lines.append((arcname, digest))
        record_mode(arcname, src.stat().st_mode, digest)


def _open_archive():
    if enc_enabled:
        return writer(out_zip, generation, key_bytes(keys["passwords"][generation]))
    zf_plain = zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=3)
    zf_plain.comment = b"TX3-PLAIN1"
    zf_plain.zipinfo_cls = zipfile.ZipInfo
    zf_plain.compresslevel = 3
    return zf_plain

with _open_archive() as zf:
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

verify(out_zip, Path(sys.argv[4]))
print(fingerprint.hexdigest())
ZIPBACKUP
    )
    # Hash the candidate's ciphertext before publishing the dedup pointer.
    # A missing or changed prior archive forces a fresh archive.
    digest=$(sha256sum -- "$TMP")
    cache="$DIR/.last-aes-snapshot"
    prior_fingerprint= prior_name= prior_digest=
    if [[ -f "$cache" && ! -L "$cache" && -O "$cache" &&
          $(stat -c '%a' "$cache") == 600 ]]; then
        read -r prior_fingerprint prior_name prior_digest < "$cache" || true
    fi
    if [[ "$fingerprint" == "$prior_fingerprint" &&
          "$prior_name" =~ ^tx3-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}\.zip$ &&
          "$prior_digest" =~ ^[0-9a-f]{64}$ &&
          -f "$DIR/$prior_name" && ! -L "$DIR/$prior_name" ]] &&
        printf '%s  %s\n' "$prior_digest" "$DIR/$prior_name" | sha256sum -c --status; then
        rm -- "$TMP"
    else
        mv -T -- "$TMP" "$FILE"
        TMP=$(mktemp "$DIR/.dedup.XXXXXX")
        printf '%s %s %s\n' "$fingerprint" "${FILE##*/}" "${digest%% *}" > "$TMP"
        mv -T -- "$TMP" "$cache"
    fi
    TMP=
    restore
fi

verify_local_archive() {
    local path=$1 name=$2
    if [[ "$name" == *.zip ]]; then
        "$aes_python" "$script_dir/aes_archive.py" verify "$path" --registry "$KEYS"
    else
        gzip -t -- "$path" || return
        tar -tzf "$path" >/dev/null || return
        echo legacy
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
declare -A kinds=()
local_names=()
for p in "$DIR"/tx3-*.zip "$DIR"/tx3-*.tar.gz; do
    n=${p##*/}
    [[ "$n" =~ ^tx3-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}\.(zip|tar\.gz)$ ]] || continue
    [[ -f "$p" && ! -L "$p" ]] || exit 1
    kinds["$n"]=$(verify_local_archive "$p" "$n")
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
        if [[ "${kinds[$n]}" != legacy ]]; then
            "${R[@]}" copyto --immutable "$DIR/$n" "$DRIVE_REMOTE$n"
        fi
    done
    remote_inventory=$(inventory_remote "$DRIVE_REMOTE" "$require_drive_base")
fi

declare -A verified=() digests=()
for n in "${local_names[@]}"; do
    if [[ "$n" == *.zip ]]; then
        if ! grep -Fxq -- "$n" <<< "$remote_inventory"; then
            [[ "${kinds[$n]}" == legacy ]] && continue
            exit 1
        fi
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
    free=$(df -PB1 -- "$DIR" | awk 'END {print $4}')
    limit=$((16 * 1024 * 1024 * 1024))
    if (( free - 64 * 1024 * 1024 < limit )); then
        limit=$((free - 64 * 1024 * 1024))
    fi
    (( limit > 0 ))
    "${R[@]}" cat --count "$((limit + 1))" "$DRIVE_REMOTE$n" > "$TMP"
    (( $(stat -c '%s' "$TMP") <= limit ))
    kinds["$n"]=$(verify_local_archive "$TMP" "$n")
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
    local n
    local -a inventory=()
    for n in "$@"; do inventory+=("$n" "${kinds[$n]}"); done
    python3 - "$TMP" "$DRIVE_REMOTE" "$LEGACY_REMOTE" "${inventory[@]}" <<'STATUS'
import datetime
import json
import re
import sys

archives = dict(zip(sys.argv[4::2], sys.argv[5::2]))
generations = {}
formats = {}
for name, kind in archives.items():
    if re.fullmatch(r"[a-f0-9]{32}", kind):
        generations.setdefault(kind, []).append(name)
        formats[name] = "encrypted"
    else:
        formats[name] = "legacy" if name.endswith(".tar.gz") else "plain"
with open(sys.argv[1], "w", encoding="utf-8") as output:
    json.dump({
        "verified_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "remote": sys.argv[2],
        "cloud": list(archives),
        "archive_format": formats,
        "cloud_generations": None if sys.argv[3] else generations,
    }, output)
    output.write("\n")
STATUS
    mv -T -- "$TMP" "$DIR/status.json"
    TMP=
}
if [[ "$MODE" == verify || "$PRUNE" == 0 ]]; then
    publish_status "${remote_names[@]}"
    COMPLETED=1
    log_cmd "ok" "backup $MODE verified (${#remote_names[@]} cloud archives)"
    exit 0
fi

count=0
for n in "${local_names[@]}"; do
    [[ "$n" == "$BASE" || "${kinds[$n]}" == legacy ]] && continue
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
    if [[ "${kinds[$n]}" == legacy ]]; then
        retained_cloud+=("$n")
        continue
    fi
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
