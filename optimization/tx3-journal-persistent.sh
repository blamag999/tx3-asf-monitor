#!/bin/sh
# TX3 persistent journal optimization (20M/10M, compress, disable RAMLog).
set -eu

DROPIN="/etc/systemd/journald.conf.d/99-tx3-persistent.conf"
RAMLOG="/etc/default/armbian-ramlog"
STATE="/var/lib/tx3-system-optimization/journal-persistent-owned"

case "${1:-}" in
  status)
    if [ -f "$STATE" ] && [ -f "$DROPIN" ]; then
      echo "state=applied"
    elif [ -f "$DROPIN" ] && [ ! -f "$STATE" ]; then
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
  install -d -m 700 /var/lib/tx3-system-optimization
  install -d -m 755 /etc/systemd/journald.conf.d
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
