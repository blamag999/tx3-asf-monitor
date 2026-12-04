# COCKPIT-EXTENSIONS-01 — Frozen G0 Contract

Date: 2026-12-04
Integration branch: `task/COCKPIT-EXTENSIONS-01`
Base `origin/main`: `dc3b69b73161eddc0227c01f411cd94a29700d4b`
Reference `origin/task/CP-MODULAR-01-C-system`: `fd9c6788e99781ea7adac0182495af0e3abdf055`

## 1. Platform Baseline (Confirmed)
- Device: TX3 Mini (S905W, ARM64, 2 GB RAM)
- OS: Armbian 26.11.4, Debian 12 (Bookworm)
- Cockpit: `337` (bridge protocol 1, PatternFly 6)
- Python: `3.11.2`, systemd: `252.39`, PCP: `6.0.3`
- No Node.js runtime on TX3; all extension UIs are prebuilt off-device into static `cockpit/dist/<pkg>/`.

## 2. Inventory: Native Cockpit vs Reused vs New
- **Replaced by native Cockpit 337**: Overview & PCP Metrics History, Services (`systemctl`), Logs (`journalctl`), Terminal, Accounts, Hostname/Time, PAM Auth & Superuser escalation.
- **Reused from repository**:
  - `control-panel/asf_summary.py`, `control-panel/adguard.py`
  - `control-panel/maintenance.py`, `control-panel/cmdlog.py`, `control-panel/update.py`
  - `control-panel/admin.py` (rclone config/summary/save/delete/setup-recovery helpers)
  - `backup/backup.sh`, `backup/aes_archive.py`, `backup/rclone-recovery.py`, `backup/registry.json`
  - `recovery/stage.py`, `recovery/restore-data.py`
  - `task/CP-MODULAR-01-C-system`: `scripts/tx3-journal-nocow.sh`, `scripts/tx3-radio.sh` (hardened)
- **Newly added**:
  - 4 independent Cockpit packages: `cockpit-home-server`, `cockpit-backup`, `cockpit-optimization`, `cockpit-maintenance`
  - Narrow CLI helpers under `/usr/local/libexec/tx3-cockpit/`
  - Optimization scripts under `/usr/local/libexec/tx3-optimization/` (`tx3-cpufreq.sh`, `tx3-journal-persistent.sh`, `tx3-journal-nocow.sh`, `tx3-radio.sh`, `tx3-pcp.sh`)
  - Independent installer/uninstaller/rollback (`cockpit/install-extensions.sh`) and release packager (`cockpit/pack-release.sh`)

## 3. Pinned Frontend Dependencies (Build-Time Only)
- `react@18.3.1`, `react-dom@18.3.1`
- `@patternfly/react-core@6.1.0`, `@patternfly/react-icons@6.1.0`, `@patternfly/react-table@6.1.0`
- `esbuild@0.24.2`

## 4. Package Manifest Contract
Each package under `/usr/local/share/cockpit/tx3-<name>/manifest.json`:
- `"version": 0`
- `"requires": { "cockpit": "337" }`
- `"menu": { "index": { "label": "...", "order": 10|20|30|40 } }`
- `"content-security-policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'"`

## 5. Narrow CLI Helper & Privilege Contract
- Helpers live in `/usr/local/libexec/tx3-cockpit/` and are invoked via `cockpit.spawn(["/usr/bin/python3", "-B", "/usr/local/libexec/tx3-cockpit/<helper>.py", "<subcommand>", ...])`.
- Fixed argv allowlist only; no arbitrary shell, URL, unit, or path execution.
- Mutating subcommands require `superuser: "require"` in `cockpit.spawn` and enforce `os.geteuid() == 0` in Python.
- Payloads passed via stdin JSON (max 16 KiB); responses are bounded sanitized JSON on stdout (max 256 KiB).
- Credentials, API keys, rclone tokens, and backup passphrases are never returned to the frontend.

## 6. Lock Coordination & Durable Jobs
- Shared locks: `/run/lock/tx3-backup.lock`, `/run/lock/tx3-maintenance.lock`, `/run/lock/tx3-panel-install.lock`, `/run/lock/tx3-suite-install.lock`, `/run/lock/tx3-optimization.lock`.
- Long-running jobs (`backup`, `check`, `restore-apply`, `maintenance-run`, `update-apply`) are launched via `systemd-run --unit=tx3-cockpit-<job> --collect` and persist status/results in `/var/lib/tx3-cockpit/jobs/<job>.json` so closing the browser never interrupts them.

## 7. Shared File Ownership (Integrator)
- `cockpit/package.json`, `cockpit/build.mjs`, `cockpit/shared/*`
- `cockpit/helpers/tx3-cockpit-common.py`
- `cockpit/install-extensions.sh`, `cockpit/pack-release.sh`
- `backup/backup.sh`, `backup/registry.json`
