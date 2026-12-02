"""Automatic maintenance and disk hygiene for TX3 Control Panel."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import fcntl
except ImportError:  # Windows / non-POSIX
    fcntl = None  # type: ignore[assignment]

try:
    import cmdlog
except ImportError:  # pragma: no cover
    from . import cmdlog  # type: ignore[no-redef]

TIMER_UNIT = "tx3-maintenance.timer"
SYSTEMCTL = "/usr/bin/systemctl"
APT_GET = "/usr/bin/apt-get"
JOURNALCTL = "/usr/bin/journalctl"

DEFAULT_MAINTENANCE_LOCK = Path("/run/lock/tx3-maintenance.lock")
DEFAULT_BUSY_LOCKS = (
    Path("/run/lock/tx3-backup.lock"),
    Path("/run/lock/tx3-panel-install.lock"),
    Path("/run/lock/tx3-suite-install.lock"),
)
DEFAULT_APT_LOCKS = (
    Path("/var/lib/dpkg/lock"),
    Path("/var/lib/dpkg/lock-frontend"),
    Path("/var/lib/apt/lists/lock"),
    Path("/var/cache/apt/archives/lock"),
)
DEFAULT_STATUS_FILE = Path("/var/lib/tx3-panel/maintenance-status.json")

DEFAULT_TX3_TMP_DIRS = (Path("/var/lib/tx3-panel/tmp"),)
DEFAULT_INCOMPLETE_DIRS = (
    Path("/var/lib/tx3-panel-update"),
    Path("/var/lib/tx3-panel/downloads"),
)
DEFAULT_TMP_DIR = Path("/tmp")
DEFAULT_VAR_TMP_DIR = Path("/var/tmp")
DEFAULT_APT_CACHE_DIR = Path("/var/cache/apt/archives")
DEFAULT_BACKUPS_DIR = Path("/var/backups")

AGE_24H_SECONDS = 24 * 3600
TMP_WARN_BYTES = 50 * 1024 * 1024  # 50 MiB
APT_CLEAN_THRESHOLD_BYTES = 100 * 1024 * 1024  # 100 MiB
ROLLBACK_KEEP_COUNT = 2
ROLLBACK_PATTERNS = ("tx3-*-install.*", "tx3-suite-install.*")
INCOMPLETE_SUFFIXES = (".part", ".tmp", ".partial", ".extracting", ".incomplete")
PROTECTED_SUFFIXES = (
    ".db",
    ".sqlite",
    ".sqlite3",
    ".db-wal",
    ".db-shm",
    ".sqlite-wal",
    ".sqlite-shm",
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _status_file(status_file: str | Path | None = None) -> Path:
    if status_file is not None:
        return Path(status_file)
    return Path(os.environ.get("TX3_MAINTENANCE_STATUS", str(DEFAULT_STATUS_FILE)))


def _maintenance_lock_path(lock_path: str | Path | None = None) -> Path:
    if lock_path is not None:
        return Path(lock_path)
    return Path(os.environ.get("TX3_MAINTENANCE_LOCK", str(DEFAULT_MAINTENANCE_LOCK)))


def _busy_lock_paths(busy_locks: tuple[Path, ...] | list[Path] | None = None) -> list[Path]:
    if busy_locks is not None:
        return [Path(p) for p in busy_locks]
    env_val = os.environ.get("TX3_BUSY_LOCKS")
    if env_val:
        return [Path(p.strip()) for p in env_val.split(os.pathsep) if p.strip()]
    return list(DEFAULT_BUSY_LOCKS)


def _is_lock_held(path: Path) -> bool:
    """Check without blocking whether an flock-based lock file is currently held."""
    if not path.exists():
        return False
    if fcntl is None:
        # On non-POSIX systems (e.g. Windows tests without mocking), treat non-empty
        # or explicitly locked files only when mocked; existing empty file is not held.
        return False
    try:
        with path.open("a+", encoding="utf-8") as fp:
            try:
                fcntl.flock(fp.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                return True
            else:
                fcntl.flock(fp.fileno(), fcntl.LOCK_UN)
                return False
    except OSError:
        return False


def _acquire_exclusive_lock(path: Path):
    """Acquire non-blocking exclusive lock on path. Returns open file or None if busy."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fp = path.open("a+", encoding="utf-8")
    if fcntl is not None:
        try:
            fcntl.flock(fp.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            fp.close()
            return None
    return fp


def _release_lock(fp) -> None:
    if fp is None:
        return
    try:
        if fcntl is not None:
            try:
                fcntl.flock(fp.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
    finally:
        try:
            fp.close()
        except OSError:
            pass


def _is_protected_file(path: Path) -> bool:
    """Never delete baseline/pending backups or application databases."""
    name = path.name.lower()
    if "baseline" in name or "pending" in name:
        return True
    return name.endswith(PROTECTED_SUFFIXES)


def _is_within_allowlist(path: Path, allowlist: list[Path]) -> bool:
    """Verify path resolves strictly inside one of the allowlisted directories."""
    if path.is_symlink():
        return False
    try:
        resolved = path.resolve(strict=False)
    except OSError:
        return False
    for allowed in allowlist:
        try:
            allowed_resolved = allowed.resolve(strict=False)
            if resolved == allowed_resolved or resolved.is_relative_to(allowed_resolved):
                return True
        except OSError:
            continue
    return False


def _safe_dir_size(root: Path) -> int:
    """Compute directory size in bytes without following symlinks."""
    if not root.exists() or root.is_symlink() or not root.is_dir():
        return 0
    total = 0
    try:
        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            # Prune symlinked subdirectories
            dirnames[:] = [
                d for d in dirnames if not (Path(dirpath) / d).is_symlink()
            ]
            for fname in filenames:
                fpath = Path(dirpath) / fname
                if fpath.is_symlink():
                    continue
                try:
                    total += fpath.lstat().st_size
                except OSError:
                    continue
    except OSError:
        return total
    return total


def _safe_remove_path(path: Path, allowlist: list[Path], dry_run: bool) -> int:
    """Safely remove a file or directory within allowlist without following symlinks.

    Returns bytes reclaimed (or that would be reclaimed in dry_run).
    """
    if path.is_symlink() or not _is_within_allowlist(path, allowlist):
        return 0
    if _is_protected_file(path):
        return 0

    try:
        st = path.lstat()
    except OSError:
        return 0

    if path.is_dir():
        size = _safe_dir_size(path)
        if not dry_run:
            shutil.rmtree(path, ignore_errors=False)
        return size

    size = st.st_size
    if not dry_run:
        path.unlink(missing_ok=True)
    return size


def _active_job_ids(log_dir: str | Path | None = None) -> set[str]:
    """Return job IDs currently marked as running in cmdlog."""
    try:
        data = cmdlog.read_logs(errors_only=False, limit=100, log_dir=log_dir)
    except Exception:
        return set()
    active: set[str] = set()
    for entry in data.get("entries", []):
        if entry.get("status") == "running" and entry.get("job_id"):
            active.add(str(entry["job_id"]))
    return active


def _path_matches_running_job(path: Path, running_jobs: set[str]) -> bool:
    if not running_jobs:
        return False
    text = str(path)
    return any(job_id in text for job_id in running_jobs)


def _run_cmd(command: list[str], timeout: int = 10) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, "", str(exc)


def _systemd_timer_state() -> tuple[bool, bool, str | None]:
    rc_en, out_en, _ = _run_cmd([SYSTEMCTL, "is-enabled", TIMER_UNIT], timeout=5)
    enabled = rc_en == 0 and out_en.strip() in ("enabled", "static", "enabled-runtime")

    rc_act, out_act, _ = _run_cmd([SYSTEMCTL, "is-active", TIMER_UNIT], timeout=5)
    active = rc_act == 0 and out_act.strip() == "active"

    next_run: str | None = None
    rc_show, out_show, _ = _run_cmd(
        [SYSTEMCTL, "show", TIMER_UNIT, "-p", "NextElapseUSecRealtime", "--value"],
        timeout=5,
    )
    if rc_show == 0 and out_show and out_show not in ("n/a", "0", ""):
        next_run = out_show
    return enabled, active, next_run


def _journal_disk_usage_bytes() -> int:
    rc, out, _ = _run_cmd([JOURNALCTL, "--disk-usage"], timeout=5)
    if rc != 0 or not out:
        return 0
    match = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*([KMGTP]?B?)", out, re.IGNORECASE)
    if not match:
        return 0
    value = float(match.group(1))
    unit = match.group(2).upper()
    multipliers = {
        "": 1,
        "B": 1,
        "K": 1024,
        "KB": 1024,
        "M": 1024 ** 2,
        "MB": 1024 ** 2,
        "G": 1024 ** 3,
        "GB": 1024 ** 3,
        "T": 1024 ** 4,
        "TB": 1024 ** 4,
    }
    return int(value * multipliers.get(unit, 1))


def _find_old_tx3_tmp(
    tx3_tmp_dirs: list[Path],
    now: float,
    running_jobs: set[str],
) -> list[Path]:
    candidates: list[Path] = []
    for base in tx3_tmp_dirs:
        if not base.exists() or base.is_symlink() or not base.is_dir():
            continue
        for item in base.iterdir():
            if item.is_symlink() or _is_protected_file(item):
                continue
            if _path_matches_running_job(item, running_jobs):
                continue
            try:
                mtime = item.lstat().st_mtime
            except OSError:
                continue
            if now - mtime >= AGE_24H_SECONDS:
                candidates.append(item)
    return candidates


def _find_old_incomplete(
    incomplete_dirs: list[Path],
    now: float,
    running_jobs: set[str],
) -> list[Path]:
    candidates: list[Path] = []
    for base in incomplete_dirs:
        if not base.exists() or base.is_symlink() or not base.is_dir():
            continue
        for item in base.iterdir():
            if item.is_symlink() or _is_protected_file(item):
                continue
            if _path_matches_running_job(item, running_jobs):
                continue
            if not any(item.name.lower().endswith(sfx) for sfx in INCOMPLETE_SUFFIXES):
                continue
            try:
                mtime = item.lstat().st_mtime
            except OSError:
                continue
            if now - mtime >= AGE_24H_SECONDS:
                candidates.append(item)
    return candidates


def _find_prunable_rollbacks(backups_dir: Path, keep: int = ROLLBACK_KEEP_COUNT) -> list[Path]:
    if not backups_dir.exists() or backups_dir.is_symlink() or not backups_dir.is_dir():
        return []

    seen: dict[Path, float] = {}
    for pattern in ROLLBACK_PATTERNS:
        for item in backups_dir.glob(pattern):
            if item.is_symlink() or _is_protected_file(item):
                continue
            try:
                st = item.lstat()
            except OSError:
                continue
            # Valid rollback: non-empty file or existing directory
            if item.is_file() and st.st_size <= 0:
                continue
            if not (item.is_file() or item.is_dir()):
                continue
            seen[item] = st.st_mtime

    ordered = sorted(seen.items(), key=lambda pair: (pair[1], pair[0].name), reverse=True)
    return [item for item, _ in ordered[keep:]]


def _apt_cache_size(apt_cache_dir: Path) -> int:
    if not apt_cache_dir.exists() or apt_cache_dir.is_symlink() or not apt_cache_dir.is_dir():
        return 0
    total = 0
    for item in apt_cache_dir.iterdir():
        if item.is_symlink() or not item.is_file():
            continue
        if item.name == "lock":
            continue
        try:
            total += item.lstat().st_size
        except OSError:
            continue
    return total


def _tmp_warnings(tmp_bytes: int, var_tmp_bytes: int) -> list[str]:
    warnings: list[str] = []
    if tmp_bytes > TMP_WARN_BYTES:
        mb = round(tmp_bytes / (1024 * 1024), 1)
        warnings.append(f"/tmp usage is {mb} MiB (exceeds 50 MiB threshold)")
    if var_tmp_bytes > TMP_WARN_BYTES:
        mb = round(var_tmp_bytes / (1024 * 1024), 1)
        warnings.append(f"/var/tmp usage is {mb} MiB (exceeds 50 MiB threshold)")
    return warnings


def _load_last_run(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _write_last_run(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp_path, path)


def status(
    *,
    status_file: str | Path | None = None,
    tx3_tmp_dirs: list[Path] | None = None,
    incomplete_dirs: list[Path] | None = None,
    tmp_dir: Path = DEFAULT_TMP_DIR,
    var_tmp_dir: Path = DEFAULT_VAR_TMP_DIR,
    apt_cache_dir: Path = DEFAULT_APT_CACHE_DIR,
    backups_dir: Path = DEFAULT_BACKUPS_DIR,
    log_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Return current maintenance timer state, last run info, disk usage, and warnings."""
    now = time.time()
    tx3_dirs = list(tx3_tmp_dirs) if tx3_tmp_dirs is not None else list(DEFAULT_TX3_TMP_DIRS)
    inc_dirs = list(incomplete_dirs) if incomplete_dirs is not None else list(DEFAULT_INCOMPLETE_DIRS)
    running_jobs = _active_job_ids(log_dir=log_dir)

    enabled, active, next_run = _systemd_timer_state()
    last_run = _load_last_run(_status_file(status_file))

    tx3_tmp_bytes = sum(_safe_dir_size(d) for d in tx3_dirs)
    incomplete_bytes = 0
    for d in inc_dirs:
        if d.exists() and not d.is_symlink() and d.is_dir():
            for item in d.iterdir():
                if not item.is_symlink() and any(
                    item.name.lower().endswith(sfx) for sfx in INCOMPLETE_SUFFIXES
                ):
                    incomplete_bytes += _safe_dir_size(item) if item.is_dir() else item.lstat().st_size

    tmp_bytes = _safe_dir_size(tmp_dir)
    var_tmp_bytes = _safe_dir_size(var_tmp_dir)
    apt_cache_bytes = _apt_cache_size(apt_cache_dir)
    journal_bytes = _journal_disk_usage_bytes()

    reclaimable = 0
    for item in _find_old_tx3_tmp(tx3_dirs, now, running_jobs):
        reclaimable += _safe_dir_size(item) if item.is_dir() else item.lstat().st_size
    for item in _find_old_incomplete(inc_dirs, now, running_jobs):
        reclaimable += _safe_dir_size(item) if item.is_dir() else item.lstat().st_size
    for item in _find_prunable_rollbacks(backups_dir):
        reclaimable += _safe_dir_size(item) if item.is_dir() else item.lstat().st_size
    if apt_cache_bytes > APT_CLEAN_THRESHOLD_BYTES:
        reclaimable += apt_cache_bytes

    warnings = _tmp_warnings(tmp_bytes, var_tmp_bytes)

    return {
        "enabled": enabled,
        "active": active,
        "next_run": next_run,
        "last_run": last_run,
        "usage": {
            "tx3_tmp_bytes": tx3_tmp_bytes,
            "incomplete_bytes": incomplete_bytes,
            "tmp_bytes": tmp_bytes,
            "var_tmp_bytes": var_tmp_bytes,
            "apt_cache_bytes": apt_cache_bytes,
            "journal_bytes": journal_bytes,
            "reclaimable_bytes": reclaimable,
        },
        "warnings": warnings,
    }


def run(
    dry_run: bool = False,
    *,
    maintenance_lock: str | Path | None = None,
    busy_locks: tuple[Path, ...] | list[Path] | None = None,
    apt_locks: tuple[Path, ...] | list[Path] | None = None,
    status_file: str | Path | None = None,
    tx3_tmp_dirs: list[Path] | None = None,
    incomplete_dirs: list[Path] | None = None,
    tmp_dir: Path = DEFAULT_TMP_DIR,
    var_tmp_dir: Path = DEFAULT_VAR_TMP_DIR,
    apt_cache_dir: Path = DEFAULT_APT_CACHE_DIR,
    backups_dir: Path = DEFAULT_BACKUPS_DIR,
    log_dir: str | Path | None = None,
    active_job_ids: set[str] | None = None,
) -> dict[str, Any]:
    """Run (or dry-run) TX3 automatic maintenance with lock and symlink safety."""
    started = time.monotonic()

    # Check busy locks first without blocking
    for b_lock in _busy_lock_paths(busy_locks):
        if _is_lock_held(b_lock):
            return {
                "status": "skipped_busy",
                "reason": "busy_lock_held",
                "lock": str(b_lock),
                "dry_run": dry_run,
            }

    maint_lock_path = _maintenance_lock_path(maintenance_lock)
    lock_fp = _acquire_exclusive_lock(maint_lock_path)
    if lock_fp is None:
        return {
            "status": "skipped_busy",
            "reason": "maintenance_lock_held",
            "lock": str(maint_lock_path),
            "dry_run": dry_run,
        }

    try:
        now = time.time()
        tx3_dirs = list(tx3_tmp_dirs) if tx3_tmp_dirs is not None else list(DEFAULT_TX3_TMP_DIRS)
        inc_dirs = list(incomplete_dirs) if incomplete_dirs is not None else list(DEFAULT_INCOMPLETE_DIRS)
        running_jobs = set(active_job_ids) if active_job_ids is not None else _active_job_ids(log_dir=log_dir)

        reclaimed_bytes = 0
        actions: list[str] = []
        errors: list[str] = []

        # 1. TX3 temp files older than 24h (not in running job)
        tx3_removed = 0
        for item in _find_old_tx3_tmp(tx3_dirs, now, running_jobs):
            try:
                reclaimed_bytes += _safe_remove_path(item, tx3_dirs, dry_run=dry_run)
                tx3_removed += 1
            except OSError as exc:
                errors.append(f"tx3_tmp {item}: {exc}")
        actions.append(f"tx3_tmp: {tx3_removed} item(s)")

        # 2. Incomplete download/extract files older than 24h
        inc_removed = 0
        for item in _find_old_incomplete(inc_dirs, now, running_jobs):
            try:
                reclaimed_bytes += _safe_remove_path(item, inc_dirs, dry_run=dry_run)
                inc_removed += 1
            except OSError as exc:
                errors.append(f"incomplete {item}: {exc}")
        actions.append(f"incomplete: {inc_removed} item(s)")

        # 3. /tmp and /var/tmp: warn only, NEVER blindly delete
        tmp_bytes = _safe_dir_size(tmp_dir)
        var_tmp_bytes = _safe_dir_size(var_tmp_dir)
        warnings = _tmp_warnings(tmp_bytes, var_tmp_bytes)

        # 4. APT cache: clean only if > 100 MiB and no APT/dpkg lock is held
        apt_bytes = _apt_cache_size(apt_cache_dir)
        apt_lock_list = list(apt_locks) if apt_locks is not None else list(DEFAULT_APT_LOCKS)
        apt_locked = any(_is_lock_held(p) for p in apt_lock_list)
        if apt_bytes > APT_CLEAN_THRESHOLD_BYTES and not apt_locked:
            if dry_run:
                reclaimed_bytes += apt_bytes
                actions.append(f"apt_cache: would clean {apt_bytes} bytes")
            else:
                rc, _, err = _run_cmd([APT_GET, "clean"], timeout=60)
                if rc == 0:
                    reclaimed_bytes += apt_bytes
                    actions.append(f"apt_cache: cleaned {apt_bytes} bytes")
                else:
                    errors.append(f"apt-get clean failed: {err}")
        elif apt_bytes > APT_CLEAN_THRESHOLD_BYTES and apt_locked:
            actions.append("apt_cache: skipped (apt/dpkg lock held)")

        # 5. Journal vacuum
        if not dry_run:
            rc, out, err = _run_cmd(
                [JOURNALCTL, "--vacuum-time=30d", "--vacuum-size=50M"],
                timeout=30,
            )
            if rc == 0:
                actions.append("journal: vacuumed")
            elif out or err:
                actions.append(f"journal: skipped/unavailable ({err or out})")
        else:
            actions.append("journal: would vacuum (30d / 50M)")

        # 6. Command Log rotation
        if not dry_run:
            rotated = cmdlog.rotate_if_needed(log_dir=log_dir)
            actions.append(f"cmdlog: {'rotated' if rotated else 'ok'}")
        else:
            actions.append("cmdlog: checked rotation")

        # 7. Old rollbacks: keep 2 most recent valid, prune older
        pruned_rollbacks = 0
        for item in _find_prunable_rollbacks(backups_dir, keep=ROLLBACK_KEEP_COUNT):
            try:
                reclaimed_bytes += _safe_remove_path(item, [backups_dir], dry_run=dry_run)
                pruned_rollbacks += 1
            except OSError as exc:
                errors.append(f"rollback {item}: {exc}")
        actions.append(f"rollbacks_pruned: {pruned_rollbacks}")

        duration_ms = int((time.monotonic() - started) * 1000)
        final_status = "failed" if errors else "succeeded"
        result: dict[str, Any] = {
            "ts": _now_iso(),
            "status": final_status,
            "dry_run": dry_run,
            "reclaimed_bytes": reclaimed_bytes,
            "actions": actions,
            "warnings": warnings,
            "errors": errors,
            "duration_ms": duration_ms,
        }

        if not dry_run:
            _write_last_run(_status_file(status_file), result)

        cmdlog.record(
            action="maintenance",
            command="maintenance.py run --dry-run" if dry_run else "maintenance.py run",
            status=final_status,
            exit_code=1 if errors else 0,
            duration_ms=duration_ms,
            output=json.dumps(
                {
                    "dry_run": dry_run,
                    "reclaimed_bytes": reclaimed_bytes,
                    "warnings": warnings,
                    "errors": errors,
                }
            ),
            log_dir=log_dir,
        )
        return result
    finally:
        _release_lock(lock_fp)


def toggle(enabled: bool) -> dict[str, Any]:
    """Enable or disable tx3-maintenance.timer via systemctl."""
    verb = "enable" if enabled else "disable"
    rc, out, err = _run_cmd([SYSTEMCTL, verb, "--now", TIMER_UNIT], timeout=15)
    cur_enabled, cur_active, next_run = _systemd_timer_state()
    return {
        "ok": rc == 0,
        "enabled": cur_enabled,
        "active": cur_active,
        "next_run": next_run,
        "output": out or err,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="TX3 Automatic Maintenance CLI")
    parser.add_argument(
        "command",
        nargs="?",
        default="status",
        choices=("status", "check", "run"),
        help="Maintenance command",
    )
    parser.add_argument("--dry-run", action="store_true", help="Preview actions without deleting")
    args = parser.parse_args(argv)

    if args.command == "status":
        payload = status()
        print(json.dumps(payload, indent=2))
        return 0
    if args.command == "check":
        payload = run(dry_run=True)
        print(json.dumps(payload, indent=2))
        return 0 if payload.get("status") != "failed" else 1
    if args.command == "run":
        payload = run(dry_run=args.dry_run)
        print(json.dumps(payload, indent=2))
        return 0 if payload.get("status") != "failed" else 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
