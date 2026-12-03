# TX3-CPUFREQ-01 — Follow-up plan

Date: 2026-12-03. Status: live fix PASS; reboot acceptance and repository implementation pending.

## Evidence
TX3 Mini S905W, scpi-cpufreq policy0; schedutil, 100000–1200000 kHz. Original armbian-cpufreq invokes armbian-config API with arithmetic syntax errors; critical chain showed 60.164 s, total boot 77.043 s. Owner applied native sysfs script `/usr/local/sbin/tx3-cpufreq.sh` and drop-in `/etc/systemd/system/armbian-cpufreq.service.d/99-tx3-native.conf` (ExecStart reset and replaced, TimeoutStartSec=10s). Restart succeeded at 23:24 +07; CPU time 41 ms (not elapsed time); governor and limits verified, current frequency 1000000 kHz. No post-reboot evidence yet.

## Planned work
1. Obtain post-reboot systemd-analyze, blame, critical-chain, failed units, CPU policy and core service health. Target CPUFreq elapsed <1 s, boot <45 s as a provisional goal, no new failures.
2. Version the exact native script and drop-in in repository; inspect existing installer/recovery contracts first. Validate supported policy/governor/frequencies before writes; preserve current 100–1200 MHz; handle incompatible hardware safely. Install idempotently, preserve original Armbian unit, provide rollback removing only owned files and reloading systemd. Do not apply blindly to other hardware.
3. Include both files in existing encrypted backup/recovery manifest and restore verification, preserving ownership/modes. Ensure recovery applies daemon-reload and verifies configuration without unnecessary reboot. Check compatibility with old archives and update/rollback.
4. Focused tests: script validation, installer idempotency, backup/restore inclusion, rollback and service health. Reuse existing evidence; no unrelated service changes.
5. Coordinate with next TX3 maintenance release; do not block or silently expand CP-MODULAR-01. Owner approval before implementation/deployment. Keep ASF, AdGuard, Tailscale, Cockpit, firewall, ZRAM and backup schedule unchanged.

Documentation only; no code/build/deployment in this checkpoint.
