#!/bin/sh
# TX3 PCP 6.0.3 local-only metrics history configuration (PMCD_LOCAL=1, PMLOGGER_LOCAL=1, CULLAFTER=7).
set -eu

PMCD_DEF="/etc/default/pmcd"
PMLOGGER_LOCAL="/etc/pcp/pmlogger/control.d/local"
STATE="/var/lib/tx3-system-optimization/pcp-owned"

case "${1:-}" in
  status)
    if [ -f "$STATE" ] && grep -q '^PMCD_LOCAL=1' "$PMCD_DEF" 2>/dev/null; then
      echo "state=applied"
    elif grep -q '^PMCD_LOCAL=1' "$PMCD_DEF" 2>/dev/null && [ ! -f "$STATE" ]; then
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
  install -d -m 700 /var/lib/tx3-system-optimization
  [ -f "$PMCD_DEF" ] && [ ! -f "${STATE}.pmcd.bak" ] && cp -p "$PMCD_DEF" "${STATE}.pmcd.bak"
  [ -f "$PMLOGGER_LOCAL" ] && [ ! -f "${STATE}.pmlogger.bak" ] && cp -p "$PMLOGGER_LOCAL" "${STATE}.pmlogger.bak"
  printf 'PMCD_LOCAL=1\n' > "$PMCD_DEF"
  chmod 644 "$PMCD_DEF"
  install -d -m 755 /etc/pcp/pmlogger/control.d
  cat > "$PMLOGGER_LOCAL" <<'EOF'
$PMLOGGER_LOCAL=1
$PCP_CULLAFTER=7
EOF
  chmod 644 "$PMLOGGER_LOCAL"
  systemctl disable --now pmie.service pmproxy.service 2>/dev/null || true
  systemctl enable --now pmcd.service pmlogger.service pmlogger_farm.service
  printf 'owned=1\n' > "$STATE"
  chmod 600 "$STATE"
else
  [ -f "$STATE" ] || { echo "No installer ownership; unchanged"; exit 0; }
  [ -f "${STATE}.pmcd.bak" ] && mv -f "${STATE}.pmcd.bak" "$PMCD_DEF"
  [ -f "${STATE}.pmlogger.bak" ] && mv -f "${STATE}.pmlogger.bak" "$PMLOGGER_LOCAL"
  rm -f -- "$STATE"
  systemctl restart pmcd.service pmlogger.service 2>/dev/null || true
fi
