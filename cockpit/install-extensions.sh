#!/bin/bash
# Independent installer, uninstaller, and isolated rollback for TX3 Cockpit 337 extensions.
set -Eeuo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "$0")" && pwd)
ROOT_DIR=$(cd -- "$SCRIPT_DIR/.." && pwd)
DIST_DIR="$SCRIPT_DIR/dist"
HELPERS_SRC="$SCRIPT_DIR/helpers"
OPT_SRC="$ROOT_DIR/optimization"
BACKUP_SRC="$ROOT_DIR/backup"
RECOVERY_SRC="$ROOT_DIR/recovery"

PYTHON_BIN=$(command -v python3 || command -v python || true)
[[ -n "$PYTHON_BIN" ]] || { echo "Python 3 is required" >&2; exit 1; }

SCOPE="system"
PACKAGES="all"
ACTION="install"
VERIFY=1
DRY_RUN=0
SIG_FILE=""
PUB_KEY=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --scope) SCOPE=${2:?}; shift 2 ;;
    --packages) PACKAGES=${2:?}; shift 2 ;;
    --uninstall) ACTION="uninstall"; shift ;;
    --rollback) ACTION="rollback"; shift ;;
    --verify) VERIFY=1; shift ;;
    --no-verify) VERIFY=0; shift ;;
    --signature) SIG_FILE=${2:?}; shift 2 ;;
    --pubkey) PUB_KEY=${2:?}; shift 2 ;;
    --dry-run) DRY_RUN=1; shift ;;
    *) echo "Unknown flag: $1" >&2; exit 2 ;;
  esac
done

if [[ "$SCOPE" == "system" ]]; then
  COCKPIT_DST="/usr/local/share/cockpit"
  HELPER_DST="/usr/local/libexec/tx3-cockpit"
  OPT_DST="/usr/local/libexec/tx3-optimization"
  BACKUP_DST="${TX3_BACKUP_DST:-/opt/tx3-backup}"
  RECOVERY_DST="${TX3_RECOVERY_DST:-/opt/tx3-recovery}"
  STATE_DIR="/var/lib/tx3-cockpit"
  [[ $DRY_RUN -eq 1 || $(id -u) -eq 0 ]] || { echo "Root required for system scope" >&2; exit 1; }
elif [[ "$SCOPE" == "user" ]]; then
  COCKPIT_DST="${XDG_DATA_HOME:-$HOME/.local/share}/cockpit"
  HELPER_DST="$HOME/.local/libexec/tx3-cockpit"
  OPT_DST="$HOME/.local/libexec/tx3-optimization"
  BACKUP_DST="${TX3_BACKUP_DST:-$HOME/.local/lib/tx3-backup}"
  RECOVERY_DST="${TX3_RECOVERY_DST:-$HOME/.local/lib/tx3-recovery}"
  STATE_DIR="$HOME/.local/state/tx3-cockpit"
else
  echo "Invalid --scope: $SCOPE" >&2; exit 2
fi

ALL_PKGS=(cockpit-compact-overview cockpit-home-server cockpit-backup cockpit-optimization cockpit-maintenance)
BACKUP_FILES=(registry.json backup.sh aes_archive.py password_lifecycle.py recovery_envelope.py)
RECOVERY_FILES=(stage.py restore-data.py)
RECOVERY_BACKUP_FILES=(registry.json aes_archive.py password_lifecycle.py recovery_envelope.py)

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
  local version="cockpit-v1.0.0"
  if [[ -f "$SCRIPT_DIR/VERSION" ]]; then
    version=$(tr -d '[:space:]' < "$SCRIPT_DIR/VERSION")
  fi
  "$PYTHON_BIN" - "$COCKPIT_DST" "$STATE_DIR/installed.json" "$SCOPE" "$version" "$BACKUP_DST" "$RECOVERY_DST" "${ALL_PKGS[@]}" <<'PY'
import datetime, json, sys
from pathlib import Path

cockpit_dst = Path(sys.argv[1])
out_file = Path(sys.argv[2])
scope = sys.argv[3]
version = sys.argv[4]
backup_dst = sys.argv[5]
recovery_dst = sys.argv[6]
all_pkgs = sys.argv[7:]
pkgs = {}
for pkg in all_pkgs:
    short = "tx3-" + pkg.removeprefix("cockpit-")
    if (cockpit_dst / short / "manifest.json").is_file():
        pkgs[pkg] = {"state": "applied", "dir": short, "version": version}
out_file.parent.mkdir(parents=True, exist_ok=True)
out_file.write_text(json.dumps({
    "version": version,
    "installed_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "scope": scope,
    "packages": pkgs,
    "backend": {
        "backup_dir": backup_dst,
        "recovery_dir": recovery_dst,
    },
}, indent=2) + "\n", encoding="utf-8")
PY
}

verify_distribution() {
  if [[ -n "$SIG_FILE" || -n "$PUB_KEY" ]]; then
    [[ -f "$SIG_FILE" && -f "$PUB_KEY" ]] || { echo "Missing signature or public key" >&2; exit 1; }
    openssl dgst -sha256 -verify "$PUB_KEY" -signature "$SIG_FILE" "$DIST_DIR/DISTRIBUTION.SHA256SUMS" >/dev/null
  fi
  "$PYTHON_BIN" - "$ROOT_DIR" "$DIST_DIR" "${TARGET_PKGS[@]}" <<'PY'
import hashlib, json, sys
from pathlib import Path

root_dir = Path(sys.argv[1])
dist_dir = Path(sys.argv[2])
targets = sys.argv[3:]

manifest_path = dist_dir / "release-manifest.json"
dist_sums_path = dist_dir / "DISTRIBUTION.SHA256SUMS"
if not manifest_path.is_file() or not dist_sums_path.is_file():
    sys.exit("Missing release-manifest.json or DISTRIBUTION.SHA256SUMS; refusing unverified install")

sums = {}
for line in dist_sums_path.read_text(encoding="utf-8").splitlines():
    if not line.strip():
        continue
    parts = line.split(None, 1)
    if len(parts) != 2:
        sys.exit("Malformed DISTRIBUTION.SHA256SUMS")
    sums[parts[1].strip()] = parts[0].strip()

def check_file(rel: str):
    if rel not in sums:
        sys.exit(f"Missing checksum entry: {rel}")
    p = root_dir / rel
    if p.is_symlink() or not p.is_file():
        sys.exit(f"Missing or symlinked distribution file: {rel}")
    actual = hashlib.sha256(p.read_bytes()).hexdigest()
    if actual != sums[rel]:
        sys.exit(f"Checksum mismatch: {rel}")

# Verify exact inventory of target packages (no missing, no extra unexpected files, no symlinks)
for pkg in targets:
    pkg_dir = dist_dir / pkg
    if pkg_dir.is_symlink() or not pkg_dir.is_dir():
        sys.exit(f"Missing package directory: {pkg}")
    expected_rels = {k for k in sums if k.startswith(f"cockpit/dist/{pkg}/")}
    actual_rels = {f"cockpit/dist/{pkg}/{f.name}" for f in pkg_dir.iterdir() if f.is_file() or f.is_symlink()}
    if expected_rels != actual_rels:
        sys.exit(f"Inventory mismatch in {pkg}: expected={sorted(expected_rels)} actual={sorted(actual_rels)}")
    for rel in sorted(expected_rels):
        check_file(rel)

# Verify exact inventory of helpers and optimization scripts
for prefix, folder in (("cockpit/helpers/", root_dir / "cockpit" / "helpers"), ("optimization/", root_dir / "optimization")):
    expected_rels = {k for k in sums if k.startswith(prefix)}
    actual_rels = {f"{prefix}{f.name}" for f in folder.iterdir() if (f.is_file() or f.is_symlink()) and f.name != "__pycache__"}
    if expected_rels != actual_rels:
        sys.exit(f"Inventory mismatch in {prefix}: expected={sorted(expected_rels)} actual={sorted(actual_rels)}")
    for rel in sorted(expected_rels):
        check_file(rel)
check_file("cockpit/install-extensions.sh")
if (root_dir / "cockpit" / "VERSION").is_file():
    check_file("cockpit/VERSION")

required_backend = {
    "backup/registry.json",
    "backup/backup.sh",
    "backup/aes_archive.py",
    "backup/password_lifecycle.py",
    "backup/recovery_envelope.py",
    "recovery/stage.py",
    "recovery/restore-data.py",
}
actual_backend_sums = {k for k in sums if k.startswith(("backup/", "recovery/"))}
if actual_backend_sums != required_backend:
    sys.exit(f"Inventory mismatch in backend: expected={sorted(required_backend)} actual={sorted(actual_backend_sums)}")
for rel in sorted(required_backend):
    check_file(rel)
PY
}

if [[ "$ACTION" == "rollback" ]]; then
  LATEST=$(ls -1dt "$STATE_DIR/rollback/"* 2>/dev/null | grep -v '\.applied$' | head -n1 || true)
  [[ -n "$LATEST" ]] || { echo "No rollback snapshot found" >&2; exit 1; }
  echo "Rolling back from $LATEST"
  [[ $DRY_RUN -eq 1 ]] && exit 0
  if [[ -f "$LATEST/touched-packages.txt" ]]; then
    while IFS= read -r pkg; do
      [[ -n "$pkg" ]] || continue
      short="tx3-${pkg#cockpit-}"
      rm -rf -- "$COCKPIT_DST/$short"
      if [[ -d "$LATEST/cockpit/$short" ]]; then
        cp -a "$LATEST/cockpit/$short" "$COCKPIT_DST/$short"
      fi
    done < "$LATEST/touched-packages.txt"
  fi
  if [[ -f "$LATEST/.had-helpers" && -d "$LATEST/helpers" ]]; then
    rm -rf -- "$HELPER_DST"
    cp -a "$LATEST/helpers" "$HELPER_DST"
  else
    rm -rf -- "$HELPER_DST"
  fi
  if [[ -f "$LATEST/.had-opt" && -d "$LATEST/optimization" ]]; then
    rm -rf -- "$OPT_DST"
    cp -a "$LATEST/optimization" "$OPT_DST"
  else
    rm -rf -- "$OPT_DST"
  fi
  if [[ -f "$LATEST/.had-installed-json" && -f "$LATEST/installed.json" ]]; then
    cp -a "$LATEST/installed.json" "$STATE_DIR/installed.json"
  else
    rm -f -- "$STATE_DIR/installed.json"
  fi
  if [[ -f "$LATEST/managed-backend.txt" ]]; then
    while IFS='|' read -r kind rel existed; do
      [[ -n "$kind" && -n "$rel" ]] || continue
      if [[ "$kind" == "backup" ]]; then
        if [[ "$existed" == "1" && -f "$LATEST/backup/$rel" ]]; then
          mkdir -p "$BACKUP_DST"
          cp -a "$LATEST/backup/$rel" "$BACKUP_DST/$rel"
        else
          rm -f -- "$BACKUP_DST/$rel"
        fi
      elif [[ "$kind" == "recovery" ]]; then
        if [[ "$existed" == "1" && -f "$LATEST/recovery-root/$rel" ]]; then
          mkdir -p "$(dirname "$RECOVERY_DST/$rel")"
          cp -a "$LATEST/recovery-root/$rel" "$RECOVERY_DST/$rel"
        else
          rm -f -- "$RECOVERY_DST/$rel"
        fi
      fi
    done < "$LATEST/managed-backend.txt"
  fi
  mv "$LATEST" "${LATEST}.applied"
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
  verify_distribution
fi

SNAP="$STATE_DIR/rollback/$(date +%Y%m%d_%H%M%S)_$$"
if [[ $DRY_RUN -eq 0 ]]; then
  install -d -m 755 "$COCKPIT_DST" "$HELPER_DST" "$OPT_DST" "$STATE_DIR" "$SNAP/cockpit"
  printf '%s\n' "${TARGET_PKGS[@]}" > "$SNAP/touched-packages.txt"
  if [[ -d "$HELPER_DST" ]] && [[ -n "$(ls -A "$HELPER_DST" 2>/dev/null || true)" ]]; then
    cp -a "$HELPER_DST" "$SNAP/helpers"
    touch "$SNAP/.had-helpers"
  fi
  if [[ -d "$OPT_DST" ]] && [[ -n "$(ls -A "$OPT_DST" 2>/dev/null || true)" ]]; then
    cp -a "$OPT_DST" "$SNAP/optimization"
    touch "$SNAP/.had-opt"
  fi
  if [[ -f "$STATE_DIR/installed.json" ]]; then
    cp -a "$STATE_DIR/installed.json" "$SNAP/installed.json"
    touch "$SNAP/.had-installed-json"
  fi
  install -m 755 "$HELPERS_SRC"/*.py "$HELPER_DST/"
  install -m 755 "$SCRIPT_DIR/install-extensions.sh" "$HELPER_DST/"
  if [[ -d "$OPT_SRC" ]]; then
    install -m 755 "$OPT_SRC"/*.sh "$OPT_DST/"
  fi
  : > "$SNAP/managed-backend.txt"
  for f in "${BACKUP_FILES[@]}"; do
    if [[ -e "$BACKUP_DST/$f" ]]; then
      mkdir -p "$SNAP/backup"
      cp -a "$BACKUP_DST/$f" "$SNAP/backup/$f"
      printf 'backup|%s|1\n' "$f" >> "$SNAP/managed-backend.txt"
    else
      printf 'backup|%s|0\n' "$f" >> "$SNAP/managed-backend.txt"
    fi
  done
  for f in "${RECOVERY_FILES[@]}"; do
    if [[ -e "$RECOVERY_DST/recovery/$f" ]]; then
      mkdir -p "$SNAP/recovery-root/recovery"
      cp -a "$RECOVERY_DST/recovery/$f" "$SNAP/recovery-root/recovery/$f"
      printf 'recovery|recovery/%s|1\n' "$f" >> "$SNAP/managed-backend.txt"
    else
      printf 'recovery|recovery/%s|0\n' "$f" >> "$SNAP/managed-backend.txt"
    fi
  done
  for f in "${RECOVERY_BACKUP_FILES[@]}"; do
    if [[ -e "$RECOVERY_DST/backup/$f" ]]; then
      mkdir -p "$SNAP/recovery-root/backup"
      cp -a "$RECOVERY_DST/backup/$f" "$SNAP/recovery-root/backup/$f"
      printf 'recovery|backup/%s|1\n' "$f" >> "$SNAP/managed-backend.txt"
    else
      printf 'recovery|backup/%s|0\n' "$f" >> "$SNAP/managed-backend.txt"
    fi
  done
  [[ -d "$BACKUP_DST" ]] || { mkdir -p "$BACKUP_DST" && chmod 700 "$BACKUP_DST"; }
  install -m 700 "$BACKUP_SRC/backup.sh" "$BACKUP_DST/backup.sh"
  install -m 644 "$BACKUP_SRC"/{registry.json,aes_archive.py,password_lifecycle.py,recovery_envelope.py} "$BACKUP_DST/"
  install -d -m 755 "$RECOVERY_DST/recovery" "$RECOVERY_DST/backup"
  install -m 644 "$RECOVERY_SRC"/{stage.py,restore-data.py} "$RECOVERY_DST/recovery/"
  install -m 644 "$BACKUP_SRC"/{registry.json,aes_archive.py,password_lifecycle.py,recovery_envelope.py} "$RECOVERY_DST/backup/"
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
