"""Persistent, redacted, rotating JSONL command log for TX3 Control Panel."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import fcntl
except ImportError:  # Windows / non-POSIX
    fcntl = None  # type: ignore[assignment]

DEFAULT_LOG_DIR = Path("/var/lib/tx3-panel/logs")
LOG_FILENAME = "commands.jsonl"
LOCK_FILENAME = ".commands.lock"
MAX_BYTES = 1048576  # 1 MiB
MAX_ROTATED = 3
MAX_OUTPUT_CHARS = 4096
VALID_STATUSES = ("running", "succeeded", "failed")

_THREAD_LOCK = threading.Lock()

# Precompiled redaction patterns (applied in order)
_REDACT_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    # URLs with embedded credentials: scheme://user:pass@host
    (
        re.compile(r"([a-zA-Z][a-zA-Z0-9+.-]*://[^/\s:@]+:)([^\s@/]+)(@)"),
        r"\1[REDACTED]\3",
    ),
    # Authorization headers (e.g. Authorization: Bearer xxx, Authorization: Basic xxx)
    (
        re.compile(
            r"(?i)(\bauthorization\s*[:=]\s*(?:bearer|basic|token|digest)?\s*)([^\s\"'`,;]+(?:\s+[^\s\"'`,;]+)?)"
        ),
        r"\1[REDACTED]",
    ),
    # Cookie / Set-Cookie headers
    (
        re.compile(r"(?i)(\b(?:set-)?cookie\s*:\s*)([^\r\n\"']+)"),
        r"\1[REDACTED]",
    ),
    # Session cookies inline (e.g. tx3_session=..., session_id=...)
    (
        re.compile(r"(?i)(\b(?:tx3_session|session_id|sessionid|sid)\s*=\s*)([^\s;\"']+)"),
        r"\1[REDACTED]",
    ),
    # rclone.conf JSON token line: token = {"access_token": ...}
    (
        re.compile(r"(?im)^(\s*token\s*=\s*)(\{[^\r\n]*\})"),
        r"\1[REDACTED]",
    ),
    # rclone.conf / INI key = value secrets
    (
        re.compile(
            r"(?im)^(\s*(?:pass|password|password2|token|client_secret|secret_access_key|access_token|refresh_token|sas_url)\s*=\s*)([^\r\n]+)"
        ),
        r"\1[REDACTED]",
    ),
    # KEY_* environment/config secrets (e.g., KEY_API=..., KEY_TOKEN: ...)
    (
        re.compile(r"(\bKEY_[A-Z0-9_]+\s*[:=]\s*)(?:\"[^\"]*\"|'[^']*'|[^\s,;]+)"),
        r"\1[REDACTED]",
    ),
    # JSON key-value secrets ("password": "...", "token": "...", etc.)
    (
        re.compile(
            r'(?i)("(?:password|passwd|pass|token|access_token|refresh_token|client_secret|secret|api_key|apikey|cookie|authorization)"\s*:\s*")([^"]*)(")'
        ),
        r"\1[REDACTED]\3",
    ),
    # CLI flags: --password=..., --password ..., --token=..., --token ..., -p=...
    (
        re.compile(
            r"(?i)(--?(?:password|passwd|token|api-key|apikey|secret|auth-token|access-token|refresh-token|cookie)(?:=|\s+))(?:\"[^\"]*\"|'[^']*'|[^\s]+)"
        ),
        r"\1[REDACTED]",
    ),
    # Generic key=value or key: value for password/token/secret/api_key
    (
        re.compile(
            r"(?i)(\b(?:password|passwd|token|access_token|refresh_token|client_secret|api_key|apikey|secret)\s*[:=]\s*)(?:\"[^\"]*\"|'[^']*'|[^\s,;]+)"
        ),
        r"\1[REDACTED]",
    ),
    # Well-known token prefixes (GitHub, GitLab, Bearer standalone)
    (
        re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr|github_pat|glpat)_[A-Za-z0-9_]+\b"),
        "[REDACTED]",
    ),
    (
        re.compile(r"(?i)\b(Bearer\s+)([A-Za-z0-9._~+/-]+=*)"),
        r"\1[REDACTED]",
    ),
]


def get_log_dir(log_dir: str | Path | None = None) -> Path:
    """Return the configured persistent log directory."""
    if log_dir is not None:
        return Path(log_dir)
    return Path(os.environ.get("TX3_PANEL_LOG_DIR", str(DEFAULT_LOG_DIR)))


def redact(text: Any) -> str:
    """Redact passwords, tokens, auth headers, KEY_* secrets, rclone.conf secrets, and cookies."""
    if text is None:
        return ""
    if not isinstance(text, str):
        text = str(text)
    result = text
    for pattern, replacement in _REDACT_PATTERNS:
        result = pattern.sub(replacement, result)
    return result


def _bound_output(text: str, max_chars: int = MAX_OUTPUT_CHARS) -> str:
    if len(text) <= max_chars:
        return text
    suffix = "...[truncated]"
    keep = max(0, max_chars - len(suffix))
    return text[:keep] + suffix


def _with_lock(log_dir: Path):
    """Context manager acquiring thread lock and POSIX flock when available."""
    class _LockCtx:
        def __init__(self) -> None:
            self._fp = None

        def __enter__(self):
            _THREAD_LOCK.acquire()
            try:
                log_dir.mkdir(parents=True, exist_ok=True)
                if fcntl is not None:
                    lock_path = log_dir / LOCK_FILENAME
                    self._fp = lock_path.open("a+", encoding="utf-8")
                    fcntl.flock(self._fp.fileno(), fcntl.LOCK_EX)
            except BaseException:
                if self._fp is not None:
                    try:
                        self._fp.close()
                    except OSError:
                        pass
                    self._fp = None
                _THREAD_LOCK.release()
                raise
            return self

        def __exit__(self, exc_type, exc_val, exc_tb):
            try:
                if self._fp is not None:
                    if fcntl is not None:
                        try:
                            fcntl.flock(self._fp.fileno(), fcntl.LOCK_UN)
                        except OSError:
                            pass
                    try:
                        self._fp.close()
                    except OSError:
                        pass
            finally:
                _THREAD_LOCK.release()

    return _LockCtx()


def _rotate_unlocked(
    log_dir: Path,
    max_bytes: int = MAX_BYTES,
    max_rotated: int = MAX_ROTATED,
    incoming_bytes: int = 0,
) -> bool:
    """Rotate commands.jsonl -> .1 -> .2 -> .3 if needed. Caller must hold lock."""
    main_file = log_dir / LOG_FILENAME
    if not main_file.exists():
        return False
    try:
        size = main_file.stat().st_size
    except OSError:
        return False

    if size == 0:
        return False
    if size < max_bytes and (incoming_bytes <= 0 or size + incoming_bytes <= max_bytes):
        return False

    oldest = log_dir / f"{LOG_FILENAME}.{max_rotated}"
    if oldest.exists():
        oldest.unlink()

    for idx in range(max_rotated, 1, -1):
        src = log_dir / f"{LOG_FILENAME}.{idx - 1}"
        dst = log_dir / f"{LOG_FILENAME}.{idx}"
        if src.exists():
            os.replace(src, dst)

    os.replace(main_file, log_dir / f"{LOG_FILENAME}.1")
    return True


def rotate_if_needed(
    log_dir: str | Path | None = None,
    max_bytes: int = MAX_BYTES,
    max_rotated: int = MAX_ROTATED,
) -> bool:
    """Safely check and rotate commands.jsonl if it reached max_bytes."""
    target_dir = get_log_dir(log_dir)
    with _with_lock(target_dir):
        return _rotate_unlocked(target_dir, max_bytes=max_bytes, max_rotated=max_rotated)


def record(
    action: str,
    command: str | list[str] | tuple[str, ...],
    status: str,
    exit_code: int | None = None,
    duration_ms: int = 0,
    output: str = "",
    job_id: str | None = None,
    log_dir: str | Path | None = None,
    max_bytes: int = MAX_BYTES,
    max_rotated: int = MAX_ROTATED,
) -> dict[str, Any]:
    """Append a redacted JSONL command log entry, rotating if needed."""
    if status not in VALID_STATUSES:
        raise ValueError(f"Invalid status {status!r}; expected one of {VALID_STATUSES}")

    if isinstance(command, (list, tuple)):
        cmd_str = " ".join(str(part) for part in command)
    else:
        cmd_str = str(command) if command is not None else ""

    entry: dict[str, Any] = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "job_id": job_id,
        "action": str(action),
        "command": redact(cmd_str),
        "output": _bound_output(redact(output)),
        "exit_code": int(exit_code) if exit_code is not None else None,
        "duration_ms": int(duration_ms),
        "status": status,
    }
    line = json.dumps(entry, ensure_ascii=False) + "\n"
    encoded_len = len(line.encode("utf-8"))

    target_dir = get_log_dir(log_dir)
    with _with_lock(target_dir):
        _rotate_unlocked(
            target_dir,
            max_bytes=max_bytes,
            max_rotated=max_rotated,
            incoming_bytes=encoded_len,
        )
        main_file = target_dir / LOG_FILENAME
        with main_file.open("a", encoding="utf-8") as fp:
            fp.write(line)
            fp.flush()

    return entry


def _iter_log_files_newest_first(log_dir: Path, max_rotated: int = MAX_ROTATED) -> list[Path]:
    files: list[Path] = []
    main_file = log_dir / LOG_FILENAME
    if main_file.exists():
        files.append(main_file)
    for idx in range(1, max_rotated + 1):
        rotated = log_dir / f"{LOG_FILENAME}.{idx}"
        if rotated.exists():
            files.append(rotated)
    return files


def _is_error_entry(entry: dict[str, Any]) -> bool:
    if entry.get("status") == "failed":
        return True
    exit_code = entry.get("exit_code")
    return exit_code is not None and exit_code != 0


def read_logs(
    errors_only: bool = False,
    limit: int = 100,
    log_dir: str | Path | None = None,
    max_rotated: int = MAX_ROTATED,
) -> dict[str, Any]:
    """Read command log entries newest-first with optional error filtering."""
    target_dir = get_log_dir(log_dir)
    if not target_dir.exists():
        return {"entries": [], "total": 0}

    matched: list[dict[str, Any]] = []
    with _with_lock(target_dir):
        for path in _iter_log_files_newest_first(target_dir, max_rotated=max_rotated):
            try:
                lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            for raw in reversed(lines):
                raw = raw.strip()
                if not raw:
                    continue
                try:
                    entry = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                if not isinstance(entry, dict):
                    continue
                if errors_only and not _is_error_entry(entry):
                    continue
                matched.append(entry)

    total = len(matched)
    bounded_limit = max(0, int(limit))
    return {"entries": matched[:bounded_limit], "total": total}


def export_text(
    errors_only: bool = False,
    log_dir: str | Path | None = None,
    max_rotated: int = MAX_ROTATED,
) -> str:
    """Return redacted JSONL text of all matching log entries for download."""
    target_dir = get_log_dir(log_dir)
    if not target_dir.exists():
        return ""

    lines_out: list[str] = []
    with _with_lock(target_dir):
        for path in _iter_log_files_newest_first(target_dir, max_rotated=max_rotated):
            try:
                lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            for raw in reversed(lines):
                raw = raw.strip()
                if not raw:
                    continue
                try:
                    entry = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                if not isinstance(entry, dict):
                    continue
                if errors_only and not _is_error_entry(entry):
                    continue
                if "command" in entry:
                    entry["command"] = redact(entry["command"])
                if "output" in entry:
                    entry["output"] = redact(entry["output"])
                lines_out.append(json.dumps(entry, ensure_ascii=False))

    return ("\n".join(lines_out) + "\n") if lines_out else ""


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="TX3 command log CLI")
    sub = parser.add_subparsers(dest="subcommand", required=True)

    log_p = sub.add_parser("log", help="Record a command execution entry")
    log_p.add_argument("--action", required=True, help="Action name")
    log_p.add_argument("--status", required=True, choices=VALID_STATUSES, help="Execution status")
    log_p.add_argument("--exit-code", type=int, default=None, help="Process exit code")
    log_p.add_argument("--duration-ms", type=int, default=0, help="Duration in milliseconds")
    log_p.add_argument("--command", required=True, help="Command string")
    log_p.add_argument("--output", default="", help="Command output")
    log_p.add_argument("--job-id", default=None, help="Optional job ID")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.subcommand == "log":
        entry = record(
            action=args.action,
            command=args.command,
            status=args.status,
            exit_code=args.exit_code,
            duration_ms=args.duration_ms,
            output=args.output,
            job_id=args.job_id,
        )
        print(json.dumps(entry, ensure_ascii=False))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
