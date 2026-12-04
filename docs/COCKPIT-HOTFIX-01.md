# COCKPIT-HOTFIX-01
Status: OWNER APPROVED — implementation and release pending
Baseline: 5794aaf2e14a8f54f159e42e03456a12ca791e65
Target: Cockpit 337 / TX3 ARM64 Debian 12
Reference: cockpit/mockups/cockpit-ux-prototype-v5.html
## A — UI and runtime
F01 sync actual Cockpit iframe theme; remove white backgrounds in dark mode.
F02 diagnose Maintenance unexpected error from actual stack; preserve CSP, no unsafe-eval.
F03 report actual Wi-Fi/Bluetooth state separately from optimization enabled state; no inverted switches.
F04 detect prior manual persistent journal config including 99-tx3-logging.conf and RAMLog state.
F05 format ASF .NET TimeSpan as readable days/hours/minutes, handle missing and invalid data.
F06 use real configured service management URLs, not redundant Cockpit Services links; no invented ASF public endpoint.
F07 Tailscale Admin only, no Device link or LAN web daemon.
F08 independent Control Panel section above System and Tools, Dashboard first; verify Cockpit 337 shell capabilities. No edits to APT-owned files or unstable DOM injection. If unsupported, document limitation and proposed supported fallback for owner decision.
## B — Backup and recovery
F09 update actual deployed backup registry/scripts and recovery contract for five extensions, versions, configuration, optimization provenance and correct journal paths. Restore independently of legacy CP. Preserve old archive compatibility.
F10 encryption ON/OFF: first enable prompts for password, disable affects future backups only, re-enable uses retained active password, rotation preserves prior generations. Support encrypted and unencrypted archives in verify, sync and restore. Show password IDs/counts not secrets. Delete only non-current/non-retained generations with proven zero references across complete local/cloud inventory, baseline and running jobs. Unknown/offline inventory blocks deletion. Warn when disabling encryption.
F12 separate authenticated encrypted recovery-key envelope with strong KDF and independent recovery password; preserve password registry generations, pins and active ID. Export/import and versioned verified cloud sync; do not replace last good envelope before verification. Handle locked/unavailable recovery password explicitly; never claim unattended sync possible without an available protected encryption mechanism. Never place plaintext registry or password in archives, logs, arguments or cloud. Recovery on fresh installation with manual cloud reauth, envelope import or individual archive password. Document offline recovery copy and loss implications.
## C — OTA and distribution
F11 dedicated GitHub Releases version/tag and signed artifact contract for Cockpit extensions, separate from old CP updates. Online version discovery, truthful offline/error states, release notes, download bounded artifacts, verify trusted signature and exact inventory before install. Durable job, locks, atomic snapshot, rollback on failure, installed version and post-install verification. Manual confirmed install, optional daily check without new daemon. No automatic installation without approval. Build once, package/sign/publish with existing trusted signing process if available; never fabricate signatures or bypass verification. Provide one pinned manual bootstrap update for current version if OTA unavailable, thereafter verify OTA end-to-end using signed release fixture and actual GitHub release.
## Acceptance
Parallel A/B/C, integrator owns shared contracts. Targeted browser tests for CSP/theme, V5 layout, status and menus; backup old/new fixtures, rotation and offline cleanup, fresh recovery; OTA tamper, failed install and rollback tests. Reuse valid prior evidence, single final build. Commit push verify SHA and actual release assets. Provide one command block for bootstrap and rollback. Preserve CP, ASF, AdGuard, Tailscale and timers; no production cutover before live owner acceptance. Record unresolved gates honestly.
