#!/bin/bash
set -Eeuo pipefail
umask 077
DIR=${TX3_BACKUP_DIR:-/var/backups/tx3}
fallback_conf=/home/hung/.config/rclone/rclone.conf
if [[ -r /etc/tx3-backup/rclone.conf ]]; then fallback_conf=/etc/tx3-backup/rclone.conf; fi
CONF=${TX3_RCLONE_CONF:-$fallback_conf}
REMOTE=backupcrypt:
BASE=tx3-2026-12-02_030000.tar.gz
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
test -f "$DIR/$BASE"
test ! -L "$DIR/$BASE"
echo "bd2c440f8de3ae5db05dd93852e0b24454a104eca1d7186c9927139fca927841  $DIR/$BASE" | sha256sum -c -
R=(rclone --config "$CONF" --tpslimit 1 --tpslimit-burst 1 --retries 3 --retries-sleep 60s --low-level-retries 5 --contimeout 15s --timeout 60s)
A=0
M=0
D=0
TMP=
META=
restore() {
    local rc=0
    if (( A )); then systemctl start asf.service && A=0 || rc=1; fi
    if (( M )); then systemctl start tx3-asf-monitor.timer && M=0 || rc=1; fi
    if (( D )); then systemctl start AdGuardHome.service && D=0 || rc=1; fi
    return "$rc"
}
cleanup() {
    rc=$?
    trap - EXIT
    restore || rc=1
    if [[ -n "$TMP" ]]; then rm -f -- "$TMP"; fi
    if [[ -n "$META" ]]; then rm -rf -- "$META"; fi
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
    FILE="$DIR/tx3-$(date +%Y-%m-%d_%H%M%S).tar.gz"
    [[ ! -e "$FILE" && ! -L "$FILE" ]]
    TMP=$(mktemp "$DIR/.archive.XXXXXX")
    META=$(mktemp -d "$DIR/.metadata.XXXXXX")
    mkdir "$META/.tx3"
    cp -- "$registry" "$META/.tx3/registry.json"
    python3 - "$META/.tx3/manifest.json" "$registry" "${FILE##*/}" "${files[@]}" <<'MANIFEST'
import datetime
import json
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
manifest = {
    "schema": 1,
    "archive": archive,
    "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "paths": paths,
    "units": units,
}
with open(destination, "w", encoding="utf-8") as output:
    json.dump(manifest, output, indent=2)
    output.write("\n")
MANIFEST
    monitor_state=$(systemctl show -p ActiveState --value tx3-asf-monitor.timer)
    asf_state=$(systemctl show -p ActiveState --value asf.service)
    adguard_state=$(systemctl show -p ActiveState --value AdGuardHome.service)
    for state in "$monitor_state" "$asf_state" "$adguard_state"; do
        case "$state" in active|inactive|failed) ;; *) echo "Unexpected service state: $state" >&2; exit 1;; esac
    done
    if [[ "$monitor_state" == active ]]; then M=1; systemctl stop tx3-asf-monitor.timer; fi
    systemctl stop tx3-asf-monitor.service
    if [[ "$asf_state" == active ]]; then A=1; systemctl stop asf.service; fi
    # AdGuard rewrites its YAML and filter files at runtime. Keep the firewall
    # loaded while taking a consistent snapshot, then restore the prior state.
    if [[ "$adguard_state" == active ]]; then D=1; systemctl stop AdGuardHome.service; fi
    tar --exclude='__pycache__' --exclude='*.pyc' --exclude='*.log' \
        --exclude='opt/asf/config/logs' -czf "$TMP" -C / "${files[@]}" -C "$META" .tx3
    tar -tzf "$TMP" >/dev/null
    mv -T -- "$TMP" "$FILE"
    TMP=
    restore
fi
# Reject duplicate archive names, directory collisions and a missing baseline
# before trusting any remote path. JSON preserves names containing newlines.
inventory() {
    "${R[@]}" lsjson "$REMOTE" | python3 -c '
import json
import re
import sys

baseline = sys.argv[1]
pattern = r"tx3-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}\.tar\.gz"
names = set()
for item in json.load(sys.stdin):
    name = item["Name"]
    if re.fullmatch(pattern, name):
        if name in names or item["IsDir"] or item["Path"] != name:
            sys.exit(f"Ambiguous cloud archive: {name}")
        names.add(name)
if baseline not in names:
    sys.exit(f"Missing cloud baseline: {baseline}")
print(*sorted(names, reverse=True), sep="\n")
' "$BASE"
}

export LC_ALL=C
shopt -s nullglob
local_names=()
for p in "$DIR"/tx3-*.tar.gz; do
    n=${p##*/}
    [[ "$n" =~ ^tx3-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}\.tar\.gz$ ]] || continue
    [[ -f "$p" && ! -L "$p" ]] || exit 1
    gzip -t -- "$p"
    tar -tzf "$p" >/dev/null
    local_names+=("$n")
done

remote_inventory=$(inventory)
if [[ "$MODE" != verify ]]; then
    for n in "${local_names[@]}"; do
        "${R[@]}" copyto --immutable "$DIR/$n" "$REMOTE$n"
    done
    remote_inventory=$(inventory)
fi

declare -A verified=() digests=()
for n in "${local_names[@]}"; do
    grep -Fxq -- "$n" <<< "$remote_inventory"
    "${R[@]}" cat "$REMOTE$n" | cmp - "$DIR/$n"
    verified["$n"]=1
    if [[ $MODE == backup ]]; then
        hash=$(sha256sum -- "$DIR/$n")
        digests["$n"]=${hash%% *}
    fi
done
# Validate every cloud-only archive before pruning either tier. Crypt verifies
# the download, then gzip and tar validate the complete archive.
mapfile -t remote_names <<< "$remote_inventory"
for n in "${remote_names[@]}"; do
    if [[ -n "${verified[$n]:-}" ]]; then continue; fi
    TMP=$(mktemp "$DIR/.verify.XXXXXX")
    "${R[@]}" cat "$REMOTE$n" > "$TMP"
    gzip -t -- "$TMP"
    tar -tzf "$TMP" >/dev/null
    if [[ $MODE == backup ]]; then
        hash=$(sha256sum -- "$TMP")
        digests["$n"]=${hash%% *}
    fi
    rm -- "$TMP"
    TMP=
done
if [[ $MODE == backup ]]; then
    TMP=$(mktemp "$DIR/.catalog.XXXXXX")
    for n in "${remote_names[@]}"; do
        printf '%s %s\n' "${digests[$n]}" "$n"
    done > "$TMP"
    # Publish only fully verified digests. Recovery intersects this catalog with
    # the live Crypt listing, so retention may safely remove older archives.
    "${R[@]}" copyto --ignore-times "$TMP" "${REMOTE}verified.sha256"
    "${R[@]}" cat "${REMOTE}verified.sha256" | cmp - "$TMP"
    rm -- "$TMP"
    TMP=
fi
echo "All local and cloud archives verified"
publish_status() {
    TMP=$(mktemp "$DIR/.status.XXXXXX")
    python3 - "$TMP" "$@" <<'STATUS'
import datetime
import json
import sys

with open(sys.argv[1], "w", encoding="utf-8") as output:
    json.dump({
        "verified_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "cloud": sys.argv[2:],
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
    exit 0
fi

count=0
for ((i=${#local_names[@]}-1; i>=0; i--)); do
    n=${local_names[i]}
    [[ "$n" == "$BASE" ]] && continue
    count=$((count+1))
    if (( count > 2 )); then rm -- "$DIR/$n"; fi
done

retained_cloud=("$BASE")
count=0
for n in "${remote_names[@]}"; do
    [[ "$n" == "$BASE" ]] && continue
    count=$((count+1))
    if (( count > 3 )) && [[ ! -e "$DIR/$n" && ! -L "$DIR/$n" ]]; then
        "${R[@]}" deletefile "$REMOTE$n"
    else
        retained_cloud+=("$n")
    fi
done
publish_status "${retained_cloud[@]}"
echo "Retention complete"
