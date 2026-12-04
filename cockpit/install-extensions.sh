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

ALL_PKGS=(cockpit-compact-overview cockpit-home-server cockpit-backup cockpit-optimization cockpit-maintenance)

is_allowed_pkg() {
  local cand=$1
  for p in "${ALL_PKGS[@]}"; do
    [[ "$p" == "$cand" ]] && return 0
  done
  return 1
}

if [[ "$PACKAGES" == "all" ]]; then
  TARGET_PKGS=("${ALL_PKGS[@]}")
else
  IFS=',' read -r -a TARGET_PKGS <<< "$PACKAGES"
  [[ ${#TARGET_PKGS[@]} -gt 0 ]] || { echo "Empty --packages" >&2; exit 2; }
  for pkg in "${TARGET_PKGS[@]}"; do
    is_allowed_pkg "$pkg" || { echo "Unsupported package: $pkg" >&2; exit 2; }
  done
fi

write_installed_metadata() {
  python3 - "$COCKPIT_DST" "$STATE_DIR/installed.json" "$SCOPE" "${ALL_PKGS[@]}" <<'PY'
import datetime, json, sys
from pathlib import Path

cockpit_dst = Path(sys.argv[1])
out_file = Path(sys.argv[2])
scope = sys.argv[3]
all_pkgs = sys.argv[4:]
pkgs = {}
for pkg in all_pkgs:
    short = "tx3-" + pkg.removeprefix("cockpit-")
    if (cockpit_dst / short / "manifest.json").is_file():
        pkgs[pkg] = {"state": "applied", "dir": short}
out_file.parent.mkdir(parents=True, exist_ok=True)
out_file.write_text(json.dumps({
    "installed_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "scope": scope,
    "packages": pkgs,
}, indent=2) + "\n", encoding="utf-8")
PY
}

if [[ "$ACTION" == "rollback" ]]; then
  LATEST=$(ls -1dt "$STATE_DIR/rollback/"* 2>/dev/null | head -n1 || true)
  [[ -n "$LATEST" ]] || { echo "No rollback snapshot found" >&2; exit 1; }
  echo "Rolling back from $LATEST"
  [[ $DRY_RUN -eq 1 ]] && exit 0
  for pkg in "${ALL_PKGS[@]}"; do
    short="tx3-${pkg#cockpit-}"
    rm -rf -- "$COCKPIT_DST/$short"
    if [[ -d "$LATEST/cockpit/$short" ]]; then
      cp -a "$LATEST/cockpit/$short" "$COCKPIT_DST/$short"
    fi
  done
  if [[ -d "$LATEST/helpers" ]]; then
    rm -rf -- "$HELPER_DST"
    cp -a "$LATEST/helpers" "$HELPER_DST"
  fi
  if [[ -d "$LATEST/optimization" ]]; then
    rm -rf -- "$OPT_DST"
    cp -a "$LATEST/optimization" "$OPT_DST"
  fi
  if [[ -f "$LATEST/.had-installed-json" && -f "$LATEST/installed.json" ]]; then
    cp -a "$LATEST/installed.json" "$STATE_DIR/installed.json"
  else
    rm -f -- "$STATE_DIR/installed.json"
  fi
  exit 0
fi

if [[ "$ACTION" == "uninstall" ]]; then
  for pkg in "${TARGET_PKGS[@]}"; do
    short="tx3-${pkg#cockpit-}"
    echo "Removing $COCKPIT_DST/$short"
    [[ $DRY_RUN -eq 1 ]] || rm -rf -- "$COCKPIT_DST/$short"
  done
  [[ $DRY_RUN -eq 1 ]] || write_installed_metadata
  exit 0
fi

if [[ $VERIFY -eq 1 ]]; then
  [[ -s "$DIST_DIR/SHA256SUMS" ]] || { echo "Missing or empty SHA256SUMS; refusing unverified install" >&2; exit 1; }
  for pkg in "${TARGET_PKGS[@]}"; do
    grep -q "  ${pkg}/" "$DIST_DIR/SHA256SUMS" || { echo "Missing checksums for $pkg" >&2; exit 1; }
    (cd "$DIST_DIR" && grep "  ${pkg}/" SHA256SUMS | sha256sum -c --status)
  done
fi

SNAP="$STATE_DIR/rollback/$(date +%Y%m%d_%H%M%S)"
if [[ $DRY_RUN -eq 0 ]]; then
  install -d -m 755 "$COCKPIT_DST" "$HELPER_DST" "$OPT_DST" "$STATE_DIR" "$SNAP/cockpit"
  if [[ -d "$HELPER_DST" ]]; then cp -a "$HELPER_DST" "$SNAP/helpers"; fi
  if [[ -d "$OPT_DST" ]]; then cp -a "$OPT_DST" "$SNAP/optimization"; fi
  if [[ -f "$STATE_DIR/installed.json" ]]; then
    cp -a "$STATE_DIR/installed.json" "$SNAP/installed.json"
    touch "$SNAP/.had-installed-json"
  fi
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
      cp -a "$COCKPIT_DST/$short" "$SNAP/cockpit/$short"
    fi
    rm -rf -- "$COCKPIT_DST/$short"
    cp -a "$src" "$COCKPIT_DST/$short"
    chmod -R a+rX "$COCKPIT_DST/$short"
  fi
done

if [[ $DRY_RUN -eq 0 ]]; then
  write_installed_metadata
fi
echo "Done."
