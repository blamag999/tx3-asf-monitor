#!/bin/sh
# TX3 persistent journal optimization (20M/10M, compress, disable RAMLog).
set -eu

JOURNALD_DIR="${TX3_JOURNALD_DIR:-/etc/systemd/journald.conf.d}"
JOURNALD_CONF="${TX3_JOURNALD_CONF:-/etc/systemd/journald.conf}"
DROPIN="$JOURNALD_DIR/99-tx3-persistent.conf"
RAMLOG="${TX3_RAMLOG_FILE:-/etc/default/armbian-ramlog}"
STATE_DIR="${TX3_OPT_STATE_DIR:-/var/lib/tx3-system-optimization}"
STATE="$STATE_DIR/journal-persistent-owned"

has_persistent_storage() {
  [ -f "$1" ] && grep -Eq '^[[:space:]]*Storage=persistent([[:space:]]|$)' "$1" 2>/dev/null
}

ramlog_state() {
  if [ ! -f "$RAMLOG" ]; then
    echo "absent"
  elif grep -Eq '^[[:space:]]*ENABLED=false([[:space:]]|$)' "$RAMLOG" 2>/dev/null; then
    echo "false"
  elif grep -Eq '^[[:space:]]*ENABLED=true([[:space:]]|$)' "$RAMLOG" 2>/dev/null; then
    echo "true"
  else
    echo "unknown"
  fi
}

find_unmanaged_source() {
  if [ -f "$JOURNALD_DIR/99-tx3-logging.conf" ] && has_persistent_storage "$JOURNALD_DIR/99-tx3-logging.conf"; then
    echo "$JOURNALD_DIR/99-tx3-logging.conf"
    return 0
  fi
  if [ -d "$JOURNALD_DIR" ]; then
    for f in "$JOURNALD_DIR"/*.conf; do
      [ -f "$f" ] || continue
      if [ "$f" = "$DROPIN" ] && [ -f "$STATE" ]; then
        continue
      fi
      if has_persistent_storage "$f"; then
        echo "$f"
        return 0
      fi
    done
  fi
  if has_persistent_storage "$JOURNALD_CONF"; then
    echo "$JOURNALD_CONF"
    return 0
  fi
  return 1
}

case "${1:-}" in
  status)
    rl=$(ramlog_state)
    echo "ramlog_enabled=$rl"
    if [ -f "$STATE" ] && [ -f "$DROPIN" ]; then
      echo "source=$DROPIN"
      echo "state=applied"
    elif src=$(find_unmanaged_source); then
      echo "source=$src"
      echo "state=unmanaged"
    elif [ -f "$DROPIN" ] && [ ! -f "$STATE" ]; then
      echo "source=$DROPIN"
      echo "state=unmanaged"
    else
      echo "state=not_applied"
    fi
    exit 0
    ;;
  apply|rollback) ;;
  *) echo "Usage: $0 status|apply|rollback" >&2; exit 2 ;;
esac

[ "$(id -u)" = 0 ] || { echo "Root required" >&2; exit 1; }

if [ "$1" = "apply" ]; then
  if [ -e "$DROPIN" ] && [ ! -f "$STATE" ]; then
    echo "Unmanaged journald drop-in exists" >&2
    exit 1
  fi
  if find_unmanaged_source >/dev/null 2>&1; then
    echo "Unmanaged persistent journal configuration exists" >&2
    exit 1
  fi
  install -d -m 700 "$STATE_DIR"
  install -d -m 755 "$JOURNALD_DIR"
  if [ -f "$RAMLOG" ] && [ ! -f "${STATE}.ramlog.bak" ]; then
    cp -p "$RAMLOG" "${STATE}.ramlog.bak"
    sed -i 's/^ENABLED=.*/ENABLED=false/' "$RAMLOG" || true
  fi
  cat > "$DROPIN" <<'EOF'
[Journal]
Storage=persistent
SystemMaxUse=20M
RuntimeMaxUse=10M
Compress=yes
EOF
  chmod 644 "$DROPIN"
  printf 'owned=1\n' > "$STATE"
  chmod 600 "$STATE"
  systemctl restart systemd-journald
else
  [ -f "$STATE" ] || { echo "No installer ownership; unchanged"; exit 0; }
  rm -f -- "$DROPIN" "$STATE"
  if [ -f "${STATE}.ramlog.bak" ]; then
    mv -f "${STATE}.ramlog.bak" "$RAMLOG"
  fi
  systemctl restart systemd-journald
fi
