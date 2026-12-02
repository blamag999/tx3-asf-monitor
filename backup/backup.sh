#!/bin/bash
set -Eeuo pipefail
umask 077
DIR=/var/backups/tx3
CONF=/home/hung/.config/rclone/rclone.conf
REMOTE=backupcrypt:
BASE=tx3-2026-12-02_030000.tar.gz
MODE=${1:-backup}
case "$MODE" in backup|sync|verify) ;; *) exit 2;; esac
exec 9>/run/lock/tx3-backup.lock
flock -n 9 || exit 1
test -r "$CONF"
test -f "$DIR/$BASE"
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
printf '%s\n' "$inventory" | grep -Fxq "$BASE"
mapfile -t remote_names < <(printf '%s\n' "$inventory" | grep -E '^tx3-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}\.tar\.gz$' | LC_ALL=C sort -ru)
# Retain newest three cloud archives, plus baseline. Only delete cloud
# candidates whose local bytes were verified in this run.
count=0
for n in "${remote_names[@]}"; do
    [[ "$n" == "$BASE" ]] && continue
    count=$((count+1))
    (( count > 3 )) || continue
    if [[ -f "$DIR/$n" ]]; then
        "${R[@]}" cat "$REMOTE$n" | cmp - "$DIR/$n"
        "${R[@]}" deletefile "$REMOTE$n"
    fi
done
mapfile -t sorted < <(printf '%s\n' "${local_names[@]}" | LC_ALL=C sort -ru)
count=0
for n in "${sorted[@]}"; do
    [[ "$n" == "$BASE" ]] && continue
    count=$((count+1))
    (( count > 2 )) || continue
    # Never remove a local archive without a currently verified cloud copy.
    "${R[@]}" cat "$REMOTE$n" | cmp - "$DIR/$n"
    rm -- "$DIR/$n"
done
