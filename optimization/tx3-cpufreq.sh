#!/bin/sh
# TX3 native CPUFreq optimization (scpi-cpufreq policy0, schedutil 100-1200 MHz).
set -eu

SCRIPT_DST="/usr/local/sbin/tx3-cpufreq.sh"
DROPIN="/etc/systemd/system/armbian-cpufreq.service.d/99-tx3-native.conf"
STATE="/var/lib/tx3-system-optimization/cpufreq-owned"
POLICY="/sys/devices/system/cpu/cpufreq/policy0"

case "${1:-}" in
  status)
    if [ ! -d "$POLICY" ]; then
      echo "state=unsupported"
      exit 0
    fi
    if [ -f "$STATE" ] && [ -f "$SCRIPT_DST" ] && [ -f "$DROPIN" ]; then
      echo "state=applied"
    elif [ -f "$DROPIN" ] && [ ! -f "$STATE" ]; then
      echo "state=unmanaged"
    elif [ -f "$SCRIPT_DST" ] || [ -f "$DROPIN" ] || [ -f "$STATE" ]; then
      echo "state=partial"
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
  [ -d "$POLICY" ] || { echo "Unsupported cpufreq policy0" >&2; exit 1; }
  grep -qw "schedutil" "$POLICY/scaling_available_governors" 2>/dev/null || { echo "schedutil unsupported" >&2; exit 1; }
  if [ -e "$DROPIN" ] && [ ! -f "$STATE" ]; then
    echo "Unmanaged drop-in exists; refusing to adopt" >&2
    exit 1
  fi
  install -d -m 700 /var/lib/tx3-system-optimization
  install -d -m 755 /usr/local/sbin /etc/systemd/system/armbian-cpufreq.service.d
  cat > "$SCRIPT_DST" <<'EOF'
#!/bin/sh
set -eu
P=/sys/devices/system/cpu/cpufreq/policy0
[ -d "$P" ] || exit 0
echo schedutil > "$P/scaling_governor"
echo 100000 > "$P/scaling_min_freq"
echo 1200000 > "$P/scaling_max_freq"
EOF
  chmod 755 "$SCRIPT_DST"
  cat > "$DROPIN" <<'EOF'
[Service]
ExecStart=
ExecStart=/usr/local/sbin/tx3-cpufreq.sh
TimeoutStartSec=10s
EOF
  chmod 644 "$DROPIN"
  printf 'owned=1\n' > "$STATE"
  chmod 600 "$STATE"
  systemctl daemon-reload
  "$SCRIPT_DST"
else
  [ -f "$STATE" ] || { echo "No installer ownership; unchanged"; exit 0; }
  rm -f -- "$DROPIN" "$SCRIPT_DST" "$STATE"
  systemctl daemon-reload
fi
