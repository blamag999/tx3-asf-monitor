#!/bin/bash
set -Eeuo pipefail
umask 077
DIR=${TX3_BACKUP_DIR:-/var/backups/tx3}
CONF=${TX3_RCLONE_CONF:-/home/hung/.config/rclone/rclone.conf}
REMOTE=backupcrypt:
BASE=tx3-2026-12-02_030000.tar.gz
MODE=${1:-backup}
case "$MODE" in backup|sync|verify) ;; *) echo "Usage: $0 [backup|sync|verify]" >&2; exit 2;; esac
[[ $# -le 1 ]] || exit 2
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
TMP=
restore() {
    local rc=0
    if (( A )); then systemctl start asf.service && A=0 || rc=1; fi
    if (( M )); then systemctl start tx3-asf-monitor.timer && M=0 || rc=1; fi
    return "$rc"
}
cleanup() {
    rc=$?
    trap - EXIT
    restore || rc=1
    if [[ -n "$TMP" ]]; then rm -f -- "$TMP"; fi
    exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
if [[ "$MODE" == backup ]]; then
    required=(opt/asf/config opt/tx3-asf-monitor etc/tx3-asf-monitor var/lib/private/tx3-asf-monitor etc/systemd/system/asf.service etc/systemd/system/tx3-asf-monitor.service etc/systemd/system/tx3-asf-monitor.timer)
    optional=(etc/ssh/sshd_config.d home/hung/.ssh/authorized_keys etc/systemd/resolved.conf.d etc/hostname etc/hosts opt/tx3-backup etc/systemd/system/tx3-backup.service etc/systemd/system/tx3-backup.timer)
    files=()
    for p in "${required[@]}"; do test -e "/$p"; files+=("$p"); done
    for p in "${optional[@]}"; do if [[ -e "/$p" ]]; then files+=("$p"); fi; done
    FILE="$DIR/tx3-$(date +%Y-%m-%d_%H%M%S).tar.gz"
    [[ ! -e "$FILE" && ! -L "$FILE" ]]
    TMP=$(mktemp "$DIR/.archive.XXXXXX")
    monitor_state=$(systemctl show -p ActiveState --value tx3-asf-monitor.timer)
    asf_state=$(systemctl show -p ActiveState --value asf.service)
    for state in "$monitor_state" "$asf_state"; do
        case "$state" in active|inactive|failed) ;; *) echo "Unexpected service state: $state" >&2; exit 1;; esac
    done
    if [[ "$monitor_state" == active ]]; then M=1; systemctl stop tx3-asf-monitor.timer; fi
    systemctl stop tx3-asf-monitor.service
    if [[ "$asf_state" == active ]]; then A=1; systemctl stop asf.service; fi
    tar -czf "$TMP" -C / "${files[@]}"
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

declare -A verified=()
for n in "${local_names[@]}"; do
    grep -Fxq -- "$n" <<< "$remote_inventory"
    "${R[@]}" cat "$REMOTE$n" | cmp - "$DIR/$n"
    verified["$n"]=1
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
    rm -- "$TMP"
    TMP=
done
echo "All local and cloud archives verified"
if [[ "$MODE" == verify || "$PRUNE" == 0 ]]; then exit 0; fi

count=0
for ((i=${#local_names[@]}-1; i>=0; i--)); do
    n=${local_names[i]}
    [[ "$n" == "$BASE" ]] && continue
    count=$((count+1))
    if (( count > 2 )); then rm -- "$DIR/$n"; fi
done

count=0
for n in "${remote_names[@]}"; do
    [[ "$n" == "$BASE" ]] && continue
    count=$((count+1))
    if (( count > 3 )) && [[ ! -e "$DIR/$n" && ! -L "$DIR/$n" ]]; then
        "${R[@]}" deletefile "$REMOTE$n"
    fi
done
echo "Retention complete"
