#!/usr/bin/env python3
"""Narrow Cockpit 337 helper for TX3 Maintenance, Extension Updates & Migration."""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import sys
import tarfile
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path, PurePosixPath
from typing import Any

HELPER_DIR = Path(__file__).resolve().parent
_common_spec = importlib.util.spec_from_file_location(
    "tx3_cockpit_common", HELPER_DIR / "tx3-cockpit-common.py"
)
common = importlib.util.module_from_spec(_common_spec)  # type: ignore[arg-type]
_common_spec.loader.exec_module(common)  # type: ignore[union-attr]

PANEL_DIR = Path(os.environ.get("TX3_PANEL_DIR", "/opt/tx3-panel"))
if not PANEL_DIR.is_dir():
    PANEL_DIR = HELPER_DIR.parent.parent / "control-panel"

INSTALLED_JSON = Path(os.environ.get("TX3_COCKPIT_INSTALLED", "/var/lib/tx3-cockpit/installed.json"))
INSTALLER_PATH = Path(os.environ.get("TX3_COCKPIT_INSTALLER", "/usr/local/libexec/tx3-cockpit/install-extensions.sh"))
UPDATES_DIR = Path(os.environ.get("TX3_COCKPIT_UPDATES_DIR", "/var/lib/tx3-cockpit/updates"))
RELEASE_PUBKEY = Path(os.environ.get("TX3_RELEASE_PUBKEY", "/etc/tx3-panel-release.pub"))
RELEASES_API_URL = os.environ.get(
    "TX3_COCKPIT_RELEASES_URL",
    "https://api.github.com/repos/blamag999/tx3-asf-monitor/releases?per_page=20",
)
ARCHIVE_NAME_RE = re.compile(r"^tx3-cockpit-extensions(?:-[A-Za-z0-9._-]+)?\.tar\.gz$")
COCKPIT_TAG_RE = re.compile(r"^cockpit-v(\d+)\.(\d+)\.(\d+)$")
ALLOWED_TAR_ROOTS = (
    "cockpit/VERSION",
    "cockpit/dist/",
    "cockpit/helpers/",
    "cockpit/install-extensions.sh",
    "optimization/",
    "backup/",
    "recovery/",
)
MAX_API_BYTES = 512 * 1024
MAX_ARCHIVE_BYTES = 32 * 1024 * 1024
MAX_SIG_BYTES = 4096


def _installed_extensions() -> dict[str, Any]:
    if INSTALLED_JSON.is_file():
        try:
            return json.loads(INSTALLED_JSON.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    return {"packages": {}}


def _unit_active(unit: str) -> str:
    res = common.run_cmd(
        ["/usr/bin/systemctl", "show", "--no-pager", "-p", "ActiveState", "--value", unit],
        timeout=2.0,
    )
    return res.stdout.strip() or "unknown"


def cmd_status() -> None:
    if str(PANEL_DIR) not in sys.path:
        sys.path.insert(0, str(PANEL_DIR))
    import maintenance as maint  # type: ignore

    maint_status = maint.status() if hasattr(maint, "status") else {}
    if isinstance(maint_status, dict):
        maint_status = {
            **maint_status,
            "enabled": bool(maint_status.get("enabled")),
            "timer_enabled": bool(maint_status.get("enabled")),
        }
    common.emit_json(
        {
            "ok": True,
            "collected_at": common.now_iso(),
            "maintenance": maint_status,
            "extensions": _installed_extensions(),
            "migration": {
                "cockpit_socket": _unit_active("cockpit.socket"),
                "legacy_cp": _unit_active("tx3-panel.service"),
                "hold_deploy": True,
            },
            "job": common.read_job_status("maintenance"),
        }
    )


def cmd_run() -> None:
    common.require_root()
    payload = common.read_json_stdin()
    if payload.get("confirm") is not True:
        raise ValueError("Confirmation required")
    rec = common.launch_systemd_job(
        "maintenance",
        ["/usr/bin/python3", "-B", str(PANEL_DIR / "maintenance.py"), "run"],
        runtime_max_sec=300,
        meta={"action": "maintenance-run"},
    )
    common.emit_json({"ok": True, "job": rec})


def cmd_schedule_set() -> None:
    common.require_root()
    payload = common.read_json_stdin()
    enabled = payload.get("enabled")
    if payload.get("confirm") is not True or type(enabled) is not bool:
        raise ValueError("Expected {'enabled': bool, 'confirm': true}")
    op = "enable" if enabled else "disable"
    res = common.run_cmd(["/usr/bin/systemctl", op, "--now", "tx3-maintenance.timer"], timeout=10.0)
    if res.returncode != 0:
        raise RuntimeError(common.redact_secrets(res.stderr.strip() or "Failed to update timer"))
    common.emit_json({"ok": True, "enabled": enabled})


def _parse_cockpit_semver(tag: Any) -> tuple[int, int, int] | None:
    if not isinstance(tag, str):
        return None
    m = COCKPIT_TAG_RE.fullmatch(tag.strip())
    if not m:
        return None
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def _fetch_bounded(url: str, max_bytes: int, timeout: float = 10.0) -> bytes:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme not in ("https", "http") or not parsed.hostname:
        raise ValueError("Invalid release URL")
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "tx3-cockpit-ota/1.0", "Accept": "application/vnd.github+json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError("Response exceeds size limit")
    return data


def _discover_online_release(installed_version: str | None) -> dict[str, Any]:
    try:
        raw = _fetch_bounded(RELEASES_API_URL, MAX_API_BYTES, timeout=10.0)
        releases = json.loads(raw.decode("utf-8"))
        if not isinstance(releases, list):
            raise ValueError("Invalid releases payload")
    except urllib.error.URLError as exc:
        return {"online_status": "offline", "online_error": str(exc.reason or exc), "latest_release": None, "update_available": False}
    except Exception as exc:
        return {"online_status": "error", "online_error": common.redact_secrets(str(exc)), "latest_release": None, "update_available": False}

    candidates = []
    for rel in releases:
        if not isinstance(rel, dict) or rel.get("draft"):
            continue
        ver = _parse_cockpit_semver(rel.get("tag_name"))
        if not ver:
            continue
        assets = {a.get("name"): a.get("browser_download_url") for a in rel.get("assets") or [] if isinstance(a, dict)}
        tag = rel["tag_name"].strip()
        archive_name = f"tx3-cockpit-extensions-{tag}.tar.gz"
        if archive_name not in assets:
            archive_name = next((n for n in assets if ARCHIVE_NAME_RE.fullmatch(n or "")), "")
        sig_name = f"{archive_name}.sig" if archive_name else ""
        if not archive_name or sig_name not in assets:
            continue
        candidates.append((ver, rel, archive_name, assets[archive_name], assets[sig_name]))

    if not candidates:
        return {"online_status": "ok", "online_error": None, "latest_release": None, "update_available": False}

    candidates.sort(key=lambda x: x[0], reverse=True)
    best_ver, rel, archive_name, archive_url, sig_url = candidates[0]
    inst_ver = _parse_cockpit_semver(installed_version)
    update_available = inst_ver is None or best_ver > inst_ver
    return {
        "online_status": "ok",
        "online_error": None,
        "update_available": update_available,
        "latest_release": {
            "tag": rel["tag_name"].strip(),
            "name": rel.get("name") or rel["tag_name"].strip(),
            "published_at": rel.get("published_at"),
            "notes": (rel.get("body") or "")[:2000],
            "archive_name": archive_name,
            "archive_url": archive_url,
            "sig_url": sig_url,
        },
    }


def cmd_update_check() -> None:
    installed = _installed_extensions()
    installed_version = installed.get("version")
    staged = []
    if UPDATES_DIR.is_dir():
        for p in sorted(UPDATES_DIR.iterdir(), reverse=True):
            if ARCHIVE_NAME_RE.fullmatch(p.name) and p.is_file() and not p.is_symlink():
                sig = Path(str(p) + ".sig")
                staged.append({"archive": p.name, "signed": sig.is_file()})
    online = _discover_online_release(installed_version)
    common.emit_json(
        {
            "ok": True,
            "installed_version": installed_version,
            "installed": installed,
            "staged_updates": staged,
            "pubkey_ready": RELEASE_PUBKEY.is_file(),
            **online,
        }
    )


def _safe_unpack_extension_archive(archive: Path, dest: Path) -> None:
    with tarfile.open(archive, "r:gz") as tf:
        for idx, member in enumerate(tf):
            if idx >= 1000:
                raise ValueError("Archive exceeds member limit")
            name = PurePosixPath(member.name)
            if member.name.startswith("/") or ".." in name.parts or member.issym() or member.islnk():
                raise ValueError(f"Unsafe archive member: {member.name}")
            if member.isdir():
                continue
            if not member.isfile():
                raise ValueError(f"Unsupported member type: {member.name}")
            if not any(member.name == r or member.name.startswith(r) for r in ALLOWED_TAR_ROOTS):
                raise ValueError(f"Unexpected path in extension archive: {member.name}")
            out = dest.joinpath(*name.parts)
            out.parent.mkdir(parents=True, exist_ok=True)
            with tf.extractfile(member) as src, out.open("wb") as dst:
                shutil.copyfileobj(src, dst)


def cmd_update_apply() -> None:
    common.require_root()
    payload = common.read_json_stdin()
    archive_name = payload.get("archive", "")
    tag = payload.get("tag")
    packages = payload.get("packages", "all")
    scope = payload.get("scope", "system")
    if payload.get("confirm") is not True:
        raise ValueError("Confirmation required")
    if scope not in ("system", "user"):
        raise ValueError("Invalid scope")
    if common.is_lock_held(common.LOCK_DIR / "tx3-panel-install.lock") or common.is_lock_held(
        common.LOCK_DIR / "tx3-suite-install.lock"
    ):
        raise RuntimeError("Install lock is currently held")
    if not RELEASE_PUBKEY.is_file():
        raise FileNotFoundError("Missing release public key")

    ota_lock = common.acquire_lock(common.LOCK_DIR / "tx3-cockpit-update.lock")
    if ota_lock is None:
        raise RuntimeError("Cockpit update lock is busy")
    try:
        with tempfile.TemporaryDirectory(prefix="tx3-cockpit-upd-") as td:
            tmp = Path(td)
            if isinstance(tag, str) and tag.strip():
                online = _discover_online_release(None)
                rel = online.get("latest_release")
                if not rel or rel.get("tag") != tag.strip():
                    raise ValueError(f"Requested release {tag} not found")
                archive_name = rel["archive_name"]
                archive = tmp / archive_name
                sig = tmp / f"{archive_name}.sig"
                archive.write_bytes(_fetch_bounded(rel["archive_url"], MAX_ARCHIVE_BYTES, timeout=30.0))
                sig.write_bytes(_fetch_bounded(rel["sig_url"], MAX_SIG_BYTES, timeout=10.0))
            else:
                if not isinstance(archive_name, str) or not ARCHIVE_NAME_RE.fullmatch(archive_name):
                    raise ValueError("Expected {'archive': 'tx3-cockpit-extensions*.tar.gz'} or {'tag': 'cockpit-vX.Y.Z'}")
                archive = UPDATES_DIR / archive_name
                sig = Path(str(archive) + ".sig")
                if not archive.is_file() or not sig.is_file():
                    raise FileNotFoundError("Missing extension archive or signature")

            v = common.run_cmd(
                ["/usr/bin/openssl", "dgst", "-sha256", "-verify", str(RELEASE_PUBKEY), "-signature", str(sig), str(archive)],
                timeout=10.0,
            )
            if v.returncode != 0:
                raise PermissionError("Release signature verification failed")

            extract_dir = tmp / "src"
            extract_dir.mkdir(parents=True, exist_ok=True)
            _safe_unpack_extension_archive(archive, extract_dir)
            installer = extract_dir / "cockpit" / "install-extensions.sh"
            if not installer.is_file():
                raise ValueError("Extension archive missing cockpit/install-extensions.sh")
            res = common.run_cmd(
                ["/bin/bash", str(installer), "--scope", scope, "--packages", str(packages), "--verify"],
                timeout=120.0,
            )
            if res.returncode != 0:
                rollback_installer = installer if installer.is_file() else INSTALLER_PATH
                if rollback_installer.is_file():
                    common.run_cmd(["/bin/bash", str(rollback_installer), "--scope", scope, "--rollback"], timeout=60.0)
                raise RuntimeError(common.redact_secrets(res.stderr.strip() or "Extension update install failed; rolled back"))

        common.atomic_write_json(
            common.JOB_DIR / "update-apply.json",
            {
                "job_id": "update-apply",
                "state": "succeeded",
                "updated": archive_name,
                "finished_at": common.now_iso(),
            },
            mode=0o644,
        )
        common.emit_json({"ok": True, "updated": archive_name, "packages": packages})
    finally:
        common.release_lock(ota_lock)


def cmd_logs() -> None:
    entries = []
    if str(PANEL_DIR) not in sys.path:
        sys.path.insert(0, str(PANEL_DIR))
    try:
        import cmdlog  # type: ignore

        if hasattr(cmdlog, "read_logs"):
            raw_entries = cmdlog.read_logs(errors_only=False, limit=25).get("entries", [])
            entries = [
                {
                    "action": e.get("action") or "task",
                    "at": e.get("ts") or e.get("at"),
                    "status": e.get("status") or "ok",
                    "exit_code": e.get("exit_code"),
                }
                for e in raw_entries
                if isinstance(e, dict)
            ]
        elif hasattr(cmdlog, "recent"):
            entries = cmdlog.recent(limit=25)
    except Exception:
        entries = []
    common.emit_json({"ok": True, "logs": entries, "update_job": common.read_job_status("update-apply")})


def cmd_rollback() -> None:
    common.require_root()
    payload = common.read_json_stdin()
    if payload.get("confirm") is not True:
        raise ValueError("Confirmation required")
    res = common.run_cmd(["/bin/bash", str(INSTALLER_PATH), "--rollback"], timeout=60.0)
    if res.returncode != 0:
        raise RuntimeError(common.redact_secrets(res.stderr.strip() or "Rollback failed"))
    common.emit_json({"ok": True, "rolled_back": True})


def main() -> None:
    if len(sys.argv) != 2:
        common.emit_error("usage", "Usage: tx3-cockpit-maintenance.py <subcommand>", exit_code=2)
    cmd = sys.argv[1]
    try:
        if cmd == "status":
            cmd_status()
        elif cmd == "run":
            cmd_run()
        elif cmd == "schedule-set":
            cmd_schedule_set()
        elif cmd == "update-check":
            cmd_update_check()
        elif cmd == "update-apply":
            cmd_update_apply()
        elif cmd == "logs":
            cmd_logs()
        elif cmd == "rollback":
            cmd_rollback()
        else:
            common.emit_error("usage", f"Unknown subcommand: {cmd}", exit_code=2)
    except PermissionError as exc:
        common.emit_error("forbidden", str(exc), exit_code=1)
    except Exception as exc:
        common.emit_error("failed", str(exc), exit_code=1)


if __name__ == "__main__":
    main()
