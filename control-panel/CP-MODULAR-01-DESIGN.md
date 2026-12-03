# CP-MODULAR-01 — Modular Home Server Control Panel

Date: 2026-12-03
Status: Design direction approved; implementation and UI mockups pending.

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
P0: inspect current main and existing release/update contracts; build registry and shared renderer; migrate ASF/AdGuard/CR8806/Tailscale views without losing functionality; settings toggles and custom links; optional Cockpit link disabled by default; integrate approved UI.
P1: ordering if simple. Defer fuzzy search, discovery, marketplace, container manager, multi-host management, third-party executable plugins and unused service integrations.
Reuse existing files under control-panel/ (server.py, resources.py, asf_summary.py, adguard.py, static/index.html, dashboard.js, admin.js, dashboard.css) where appropriate. Avoid unrelated refactors and new dependencies.

## 5. Migration and acceptance
- Existing installation upgrades with current modules enabled and existing settings/data preserved; optional new modules disabled by default. Include registry configuration in backup/restore and rollback compatibility.
- Verify all existing functions, auth, update/rollback, backup/recovery, service links and bilingual light/dark responsive layouts.
- Verify toggle persistence after restart, no module-specific polling when disabled, no empty groups, custom link validation, missing-service and adapter-failure isolation.
- Compare CPU/RAM and request frequency against current baseline on TX3 2 GB; no material regression. Record actual measurements rather than invented targets.
- Run focused regression tests and reuse valid evidence; package a single release after approval. No deployment or implementation authorized by this document alone.

## 6. References and decisions
Homer references: [configuration](https://github.com/homer-dashboard/homer/blob/main/docs/configuration.md), [smart cards](https://github.com/homer-dashboard/homer/blob/main/docs/customservices.md), [service grouping](https://github.com/homer-dashboard/homer/blob/main/src/components/ServiceGroup.vue).
Visual inspiration only; independent implementation. Existing CP remains the foundation. No code changes, build or deployment in this documentation checkpoint.
