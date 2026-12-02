#!/bin/bash
set -Eeuo pipefail
umask 077
DIR=${TX3_BACKUP_DIR:-/var/backups/tx3}
CONF=${TX3_RCLONE_CONF:-/home/hung/.config/rclone/rclone.conf}
REMOTE=backupcrypt:
BASE=tx3-2026-12-02_030000.tar.gz
MODE=${1:-backup}
case "$MODE" in backup|sync|verify) ;; *) exit 2;; esac
exec 9>"${TX3_LOCK:-/run/lock/tx3-backup.lock}"
flock -n 9 || exit 1
test -r "$CONF"
test -f "$DIR/$BASE"
test ! -L "$DIR/$BASE"
echo "bd2c440f8de3ae5db05dd93852e0b24454a104eca1d7186c9927139fca927841  $DIR/$BASE" | sha256sum -c -
R=(rclone --config "$CONF" --tpslimit 1 --tpslimit-burst 1 --retries 3 --retries-sleep 60s --low-level-retries 5 --contimeout 15s --timeout 60s)
A=0
M=0
TMP=
restore() {
    if (( A )); then systemctl start asf.service && A=0 || return 1; fi
    if (( M )); then systemctl start tx3-asf-monitor.timer && M=0 || return 1; fi
}
cleanup() {
    rc=$?
    trap - EXIT
    if (( A )); then systemctl start asf.service || rc=1; fi
    if (( M )); then systemctl start tx3-asf-monitor.timer || rc=1; fi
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
    test ! -e "$FILE"
    TMP=$(mktemp "$DIR/.archive.XXXXXX")
    if systemctl is-active --quiet tx3-asf-monitor.timer; then M=1; systemctl stop tx3-asf-monitor.timer; fi
    systemctl stop tx3-asf-monitor.service
    if systemctl is-active --quiet asf.service; then A=1; systemctl stop asf.service; fi
    tar -czf "$TMP" -C / "${files[@]}"
    tar -tzf "$TMP" >/dev/null
    mv -T -- "$TMP" "$FILE"
    TMP=
    restore
fi
# Only exact archive names; never overwrite an existing remote archive.
shopt -s nullglob
local_names=()
for p in "$DIR"/tx3-*.tar.gz; do
    n=${p##*/}
    [[ "$n" =~ ^tx3-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}\.tar\.gz$ ]] || continue
    [[ -f "$p" && ! -L "$p" ]] || exit 1
    local_names+=("$n")
    tar -tzf "$p" >/dev/null
    if [[ "$MODE" != verify ]]; then
        "${R[@]}" copyto --immutable "$p" "$REMOTE$n"
    fi
    # Byte-level verification even when crypt remote cannot expose hashes.
    "${R[@]}" cat "$REMOTE$n" | cmp - "$p"
done
echo "All local archives verified"
# Verify is read-only. Retention is deliberately opt-in until UAT.
if [[ "$MODE" == verify || "${TX3_PRUNE:-0}" != 1 ]]; then exit 0; fi
inventory=$("${R[@]}" lsf --files-only "$REMOTE")
grep -Fxq "$BASE" <<< "$inventory"
# Reject duplicate names (Drive permits them).
[[ -z "$(printf '%s\n' "$inventory" | sort | uniq -d)" ]] || exit 1
mapfile -t remote_names < <(printf '%s\n' "$inventory" | grep -E '^tx3-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}\.tar\.gz$' | LC_ALL=C sort -ru)
mapfile -t sorted < <(printf '%s\n' "${local_names[@]}" | LC_ALL=C sort -ru)
# Validate the three retained cloud archives before any deletion.
count=0
for n in "${remote_names[@]}"; do
    [[ "$n" == "$BASE" ]] && continue
    count=$((count+1))
    (( count <= 3 )) || break
    "${R[@]}" cat "$REMOTE$n" | tar -tzf - >/dev/null
done
# Remove older local copies only while their verified cloud copy exists.
count=0
for n in "${sorted[@]}"; do
    [[ "$n" == "$BASE" ]] && continue
    count=$((count+1))
    (( count > 2 )) || continue
    "${R[@]}" cat "$REMOTE$n" | cmp - "$DIR/$n"
    rm -- "$DIR/$n"
done
# Prune only cloud-only archives outside the retained set. Never remove
# a remote archive still present locally (e.g. clock skew).
count=0
for n in "${remote_names[@]}"; do
    [[ "$n" == "$BASE" ]] && continue
    count=$((count+1))
    (( count > 3 )) || continue
    [[ ! -e "$DIR/$n" ]] || continue
    "${R[@]}" deletefile "$REMOTE$n"
done
