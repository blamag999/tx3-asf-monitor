# CP-MODULAR-01 — Modular Home Server Control Panel

Date: 2026-12-03
Status: Design and combined release scope approved by owner; parallel implementation plan ready; mockup approval pending.

## 1. Objective
Evolve the existing TX3 Control Panel into a lightweight, modular home-server dashboard for current needs and future expansion. Learn visual hierarchy, grouping, spacing, responsive layout and card presentation from [Homer](https://github.com/homer-dashboard/homer). Implement all components independently; do not fork or copy Homer source/assets or introduce Vue, Bulma, Node runtime or Docker. Retain Python, native HTML/CSS/JS and systemd.

## 2. UI
- Preserve existing branding, authentication, Vietnamese/English, light/dark theme and approved ASF information (current game, remaining cards, ETA).
- Overview: compact CPU/RAM/temperature/storage/uptime strip; responsive groups of application cards. Suggested groups: Network (AdGuard, CR8806, Tailscale), Applications (ASF, Cockpit, custom links), Maintenance (backup/update).
- Keep historical charts separate from the overview; clearly label CR8806 connection quality. Preserve existing administration and maintenance functions; avoid duplicating controls.
- Use consistent icons, spacing, typography, status indicators and card dimensions. Show only enabled modules; hide empty groups and reflow the grid. Accessible keyboard interaction and mobile layout.
- Settings: module enable/disable, custom link management; ordering if inexpensive. Search deferred until useful.
- Before UI implementation, prepare light/dark/mobile mockups for owner approval. Exact navigation and visual layout remain subject to approval.

## 3. Architecture
Core (always available): authentication/access control, host resources, configuration, backup/recovery, update and existing maintenance.
Module registry -> shared card renderer -> Link, Status and Smart cards.
- Link: icon, name, description, destination (Cockpit and custom applications).
- Status: Link plus health indicator (e.g. Tailscale).
- Smart: Status plus selected metrics/actions (ASF, AdGuard, CR8806), using existing Python adapters.
- Use a small versioned JSON configuration stored server-side; stable IDs, enabled flag, group, order, type, display metadata and validated destination. Built-in adapter IDs are allowlisted. Custom links must not execute arbitrary commands or trigger arbitrary server-side URL requests.
- Persist authenticated configuration changes atomically; validate schema and URLs; do not expose credentials. Reuse existing authorization and privileged helper boundaries.
- Disabled modules are not rendered and do not initiate module-specific polling/API work. Disabling a CP module does not stop/uninstall the underlying service or interrupt independent telemetry, DNS, VPN or backup jobs.
- Isolate adapter errors/timeouts; show unavailable/unknown without blocking other cards. Missing services must not prevent CP startup. Reuse existing collection/cache where possible; no duplicate polling.
- Cockpit is optional, a link only for deep Linux administration; no automatic installation or recreation of terminal, storage or systemd administration. Use LAN/Tailscale access.

## 4. Implementation scope
P0: inspect current main and existing release/update contracts; build registry and shared renderer; migrate ASF/AdGuard/CR8806/Tailscale views without losing functionality; settings toggles and custom links; Cockpit link enabled on first initialization if installed, otherwise disabled; preserve explicit user choices; integrate approved UI.
P1: ordering if simple. Defer fuzzy search, discovery, marketplace, container manager, multi-host management, third-party executable plugins and unused service integrations.
Reuse existing files under control-panel/ (server.py, resources.py, asf_summary.py, adguard.py, static/index.html, dashboard.js, admin.js, dashboard.css) where appropriate. Avoid unrelated refactors and new dependencies.

## 5. Migration and acceptance
- Existing installation upgrades with current modules enabled and existing settings/data preserved; optional new modules disabled by default except detected Cockpit. Include registry configuration in backup/restore and rollback compatibility.
- Verify all existing functions, auth, update/rollback, backup/recovery, service links and bilingual light/dark responsive layouts.
- Verify toggle persistence after restart, no module-specific polling when disabled, no empty groups, custom link validation, missing-service and adapter-failure isolation.
- Compare CPU/RAM and request frequency against current baseline on TX3 2 GB; no material regression. Record actual measurements rather than invented targets.
- Run focused regression tests and reuse valid evidence; package a single release after approval. Implementation dispatch is defined in the parallel plan below; deployment requires explicit approval.

## 6. References and decisions
Homer references: [configuration](https://github.com/homer-dashboard/homer/blob/main/docs/configuration.md), [smart cards](https://github.com/homer-dashboard/homer/blob/main/docs/customservices.md), [service grouping](https://github.com/homer-dashboard/homer/blob/main/src/components/ServiceGroup.vue).
Visual inspiration only; independent implementation. Existing CP remains the foundation. No code changes, build or deployment in this documentation checkpoint.

## 7. Approved combined release and parallel dispatch (2026-12-03)
Owner approved Cockpit detection and bundling CPUFreq/logging/shutdown/recovery. Use one integration branch task/CP-MODULAR-01; four isolated worker branches/worktrees from a frozen contract commit, merge once into integration, one release. No production deployment without owner approval. Do not install Cockpit automatically; detect installed package/unit locally without activating socket; explicit saved enabled/disabled wins. Missing Cockpit is unavailable, not fatal. No speculative integrations: custom links suffice.

### Gate G0 — Planner/Integrator
Inspect current main, repository conventions, installer/update/recovery contracts; record exact base SHA. Freeze API/schema, config path, file ownership, migration and backup manifest paths before dispatch. Proposed contract: versioned registry, stable IDs, group/order/type/enabled, allowlisted adapter, validated http/https link; authenticated read/write via existing security boundary; disabled modules do not trigger CP-specific work. Confirm actual endpoint names and paths against code, not assumptions. Freeze shared-file edits with Integrator as sole owner of server routing, installer orchestration and release manifest conflicts. No secrets in evidence.

### Parallel streams
| Stream | Worker branch | Ownership / deliverable | Gate |
|---|---|---|---|
| A UI | task/CP-MODULAR-01-A-ui | static UI, native shared cards, Overview/Charts/Apps/Settings, bilingual theme, responsive; use contract fixtures | light/dark/mobile mockups committed for owner approval before final UI implementation; retain existing actions and ASF metrics |
| B Engine | task/CP-MODULAR-01-B-engine | registry, validation, persistence, adapter integration, Cockpit detection; provide fixture/API contract | toggles survive restart, disabled polling absent, failure isolation, auth, safe URLs, no arbitrary server fetch |
| C System | task/CP-MODULAR-01-C-system | native CPUFreq and logging configuration/install fragments, rollback, shutdown evidence | supported hardware guard, idempotency, preserve original units, no global timeout change |
| D Recovery | task/CP-MODULAR-01-D-recovery | backup/recovery manifest, migration and compatibility tests | preserve existing settings, modes/owners, old archives, rollback; no live destructive restore |
| E Integration | task/CP-MODULAR-01 | integrate A-D, shared wiring, release packaging | one focused integrated regression and owner approval |

A mockups, B and C start concurrently after G0; D starts as soon as paths/schema frozen, using fixtures without waiting for implementations. A can prepare fixture-driven scaffolding while awaiting visual approval, but not finalize unapproved UI. Each worker commits/pushes and verifies remote SHA; handoff includes changed paths, targeted test commands/results and unresolved issues. No duplicated full-suite runs, no independent release builds, no CI runs solely for intermediate checks. Integrator resolves shared-file changes and runs affected regressions once; no skipped mandatory gates represented as PASS.

### System evidence and scope
CPUFreq: see docs/TX3-CPUFREQ-FOLLOWUP.md. Live fix passed; boot 77.043 -> 34.463 s, subsequent 37.687 s. Preserve schedutil 100000–1200000 kHz on supported TX3 only. Include native script and 99-tx3-native.conf drop-in in recovery.
Logging: RAMLog service disabled/inactive but ENABLED=true allowed cron daily, logrotate and Armbian truncate scripts to call RAMLog/relinquish journal. Live change ENABLED=false and /etc/systemd/journald.conf.d/99-tx3-logging.conf with Storage=persistent, SystemMaxUse=20M, RuntimeMaxUse=10M, Compress=yes. Journal file descriptors verified on eMMC before and after reboot; previous shutdown log recovered, zero failed units. Preserve current journal symlink/layout; inspect truncate script condition and migration from other layouts. Persistent logs increase flash writes; size cap is not write endurance cap. Back up configuration, not journal history by default. Rollback must preserve prior settings and avoid re-enabling RAMLog blindly.
Shutdown: recorded interval 473.369278–476.758617 monotonic (~3.39 s), not full shutdown; ASF Stop() to stopped ~1.27 s, NetworkManager ~0.68 s, ZRAM swap ~0.029 s. Marker missing from tail excerpt; kernel/firmware duration unmeasured. No demonstrated shutdown bottleneck; no timeout, watchdog, unattended-upgrades, ZRAM, filesystem or DNS changes. No additional reboot solely to repeat existing evidence.
### Final acceptance
Verify existing auth, LAN/Tailscale access and ports, service actions, charts, update/recovery, backup schedule, module persistence/validation and no duplicate polling; responsive light/dark VI/EN UI against approved mockups. Test old and new archives using staging, update rollback and failure paths. Compare actual CPU/RAM/request frequency on TX3 with comparable baseline; do not invent measurements. Record zero failed units and core health on next authorized live verification. One package/release after integration; verify checksums, remote commit and release assets. HOLD DEPLOY until explicit owner authorization. No code/build/deployment in this planning checkpoint.

### TX3-RADIO-01 — approved optimization and rollback
Live evidence: Ethernet eth0 static 192.168.31.11, Wi-Fi disconnected, Bluetooth service inactive. Owner applied nmcli radio wifi off and rfkill block bluetooth. After reboot both radios remained soft-blocked, P2P timeout absent, zero failed units; boot 27.425 s (kernel 11.048, userspace 16.377), graphical 16.164, NM wait 7.763 s versus 12.308 s. Overall boot reduction from 77.043 s is 64.4%; single-run comparison, not causal benchmark. NM wait <3 s target not met; no further optimization required.
Stream C owns optional radio helper and rollback; D includes saved radio baseline/desired state in recovery, E wires only authenticated allowlisted actions if UI approved. No automatic application during update/restore, no driver blacklist, no firmware changes. Preserve user choice and refuse disabling Wi-Fi when any Wi-Fi connection is active or Ethernet is not connected. Explicit local-console recovery remains available. Watchdog remains unchanged pending diagnosis.
Standalone candidate helper and usage: docs/TX3-RADIO-01.md and scripts/tx3-radio.sh on task/CP-MODULAR-01-C-system; integrate after G0 and targeted tests. Live acceptance of commands does not establish acceptance of wrapper.

### System optimization closeout (owner approved)
Watchdog current process RR priority 1: PASS; no scheduler changes. Journal on ext4 via /var/log/journal -> /var/log.hdd/journal. Live override /etc/tmpfiles.d/journal-nocow.conf -> /dev/null verified, zero failed units; disappearance of warning pending next routine reboot. Manual rotate/vacuum freed 18.9 MiB archived logs; reported usage 34.9 -> 17.4 MiB. Keep 20M SystemMaxUse, no automatic vacuum or extra cron. C helper must guard ext4 and symlink layout, refuse conflicting overrides, preserve ownership provenance; D preserve symlink as symlink and rollback only owned changes. Existing manually created override must not be silently adopted. Candidate helper scripts/tx3-journal-nocow.sh on C branch. No further OS tuning, GPU/firmware/driver/watchdog/ZRAM changes. Focus on Homer-inspired CP; HOLD DEPLOY.
