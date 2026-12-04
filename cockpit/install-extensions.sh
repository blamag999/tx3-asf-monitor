#!/bin/bash
# Independent installer, uninstaller, and rollback for TX3 Cockpit 337 extensions.
set -Eeuo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "$0")" && pwd)
DIST_DIR="$SCRIPT_DIR/dist"
HELPERS_SRC="$SCRIPT_DIR/helpers"
OPT_SRC="$SCRIPT_DIR/../optimization"

SCOPE="system"
PACKAGES="all"
ACTION="install"
VERIFY=1
DRY_RUN=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --scope) SCOPE=${2:?}; shift 2 ;;
    --packages) PACKAGES=${2:?}; shift 2 ;;
    --uninstall) ACTION="uninstall"; shift ;;
    --rollback) ACTION="rollback"; shift ;;
    --verify) VERIFY=1; shift ;;
    --no-verify) VERIFY=0; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    *) echo "Unknown flag: $1" >&2; exit 2 ;;
  esac
done

if [[ "$SCOPE" == "system" ]]; then
  COCKPIT_DST="/usr/local/share/cockpit"
  HELPER_DST="/usr/local/libexec/tx3-cockpit"
  OPT_DST="/usr/local/libexec/tx3-optimization"
  STATE_DIR="/var/lib/tx3-cockpit"
  [[ $DRY_RUN -eq 1 || $(id -u) -eq 0 ]] || { echo "Root required for system scope" >&2; exit 1; }
elif [[ "$SCOPE" == "user" ]]; then
  COCKPIT_DST="${XDG_DATA_HOME:-$HOME/.local/share}/cockpit"
  HELPER_DST="$HOME/.local/libexec/tx3-cockpit"
  OPT_DST="$HOME/.local/libexec/tx3-optimization"
  STATE_DIR="$HOME/.local/state/tx3-cockpit"
else
  echo "Invalid --scope: $SCOPE" >&2; exit 2
fi

ALL_PKGS=(cockpit-home-server cockpit-backup cockpit-optimization cockpit-maintenance)
if [[ "$PACKAGES" == "all" ]]; then
  TARGET_PKGS=("${ALL_PKGS[@]}")
else
  IFS=',' read -r -a TARGET_PKGS <<< "$PACKAGES"
fi

if [[ "$ACTION" == "rollback" ]]; then
  LATEST=$(ls -1dt "$STATE_DIR/rollback/"* 2>/dev/null | head -n1 || true)
  [[ -n "$LATEST" ]] || { echo "No rollback snapshot found" >&2; exit 1; }
  echo "Rolling back from $LATEST"
  [[ $DRY_RUN -eq 1 ]] && exit 0
  for pkg in "${ALL_PKGS[@]}"; do
    short="tx3-${pkg#cockpit-}"
    rm -rf -- "$COCKPIT_DST/$short"
    if [[ -d "$LATEST/$short" ]]; then
      cp -a "$LATEST/$short" "$COCKPIT_DST/$short"
    fi
  done
  exit 0
fi

if [[ "$ACTION" == "uninstall" ]]; then
  for pkg in "${TARGET_PKGS[@]}"; do
    short="tx3-${pkg#cockpit-}"
    echo "Removing $COCKPIT_DST/$short"
    [[ $DRY_RUN -eq 1 ]] || rm -rf -- "$COCKPIT_DST/$short"
  done
  exit 0
fi

if [[ $VERIFY -eq 1 && -f "$DIST_DIR/SHA256SUMS" ]]; then
  (cd "$DIST_DIR" && sha256sum -c --status SHA256SUMS)
fi

SNAP="$STATE_DIR/rollback/$(date +%Y%m%d_%H%M%S)"
if [[ $DRY_RUN -eq 0 ]]; then
  install -d -m 755 "$COCKPIT_DST" "$HELPER_DST" "$OPT_DST" "$STATE_DIR" "$SNAP"
  install -m 755 "$HELPERS_SRC"/*.py "$HELPER_DST/"
  install -m 755 "$SCRIPT_DIR/install-extensions.sh" "$HELPER_DST/"
  if [[ -d "$OPT_SRC" ]]; then
    install -m 755 "$OPT_SRC"/*.sh "$OPT_DST/"
  fi
fi

for pkg in "${TARGET_PKGS[@]}"; do
  short="tx3-${pkg#cockpit-}"
  src="$DIST_DIR/$pkg"
  [[ -d "$src" ]] || { echo "Missing built package: $src" >&2; exit 1; }
  echo "Installing $pkg -> $COCKPIT_DST/$short"
  if [[ $DRY_RUN -eq 0 ]]; then
    if [[ -d "$COCKPIT_DST/$short" ]]; then
      cp -a "$COCKPIT_DST/$short" "$SNAP/$short"
    fi
    rm -rf -- "$COCKPIT_DST/$short"
    cp -a "$src" "$COCKPIT_DST/$short"
    chmod -R a+rX "$COCKPIT_DST/$short"
  fi
done

if [[ $DRY_RUN -eq 0 ]]; then
  printf '{"installed_at":"%s","scope":"%s","packages":{"cockpit-home-server":{"state":"applied"},"cockpit-backup":{"state":"applied"},"cockpit-optimization":{"state":"applied"},"cockpit-maintenance":{"state":"applied"}}}\n' \
    "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$SCOPE" > "$STATE_DIR/installed.json"
fi
echo "Done."
