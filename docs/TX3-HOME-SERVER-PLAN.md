# TX3 Home Server — extension plan
Status: PLANNED / HOLD MERGE / NO DEPLOY / NO RELEASE
Owner acceptance required before merge to main. No live LAN changes without separate test authorization.

## Scope
Preserve ASF, Tailscale, monitoring and recovery. Add native Blocky with HaGeZi Multi Light, bounded cache, no persistent query logs, local metrics; Tailscale subnet routing (not exit node), authenticated Wake-on-LAN, scheduled LAN discovery, event notifications, existing dashboard and recovery integration. No Docker, extra database, Grafana or Prometheus server. Keep modules independently stoppable. Do not duplicate existing functionality. Read repository README, recovery design/handoff and current implementation first. Pin compatible ARM binary and verify checksum; measure on actual device before selecting final config. No public DNS/API exposure; bind metrics locally; restrict DNS to trusted LAN; protect WOL and management endpoints, no secrets in repo.

## Network contract
CR8806 remains sole gateway, DHCP and client DNS; its local DNS survives TX3 outages. Blocky upstream must not point back to CR8806. Companion repo blamag999/xmir-patcher branch feature/tx3-dns-failover owns health checks and fallback. Do not change DHCP or route bulk traffic through TX3. IPv6 DNS behavior must be verified. Router forwarding may hide per-client identity; dashboard must not claim per-client metrics without evidence.

## Implementation order
1. Inventory recovery and current service interfaces, baseline RAM/CPU/disk and DNS latency.
2. Implement opt-in Blocky installation, config validation, update, rollback, backup and metrics; test on alternate port before LAN use.
3. Implement router companion failover and coordinated integration tests.
4. Add subnet routing, WOL, discovery and notifications using existing processes/timers where possible.
5. Integrate compact dashboard (Overview/Charts), recovery and uninstall. Preserve existing features.

## Acceptance
Test TX3 powered off, disconnected, starting, Blocky stopped/hung, upstream timeout, valid blocked response, router reboot, recovery and repeated flaps. Target DNS fallback within 12 s under measured conditions; report any DNS interruption, no promise of zero downtime. Verify DNS over UDP/TCP, IPv4/IPv6 where enabled, local names, WAN throughput unaffected, no resolver loop, no public open resolver. Verify backup/restore, WOL authorization, subnet ACL, resource peaks at list refresh and recovery, no regression of ASF/monitor. Record actual measurement, commands, exit status and candidate SHA. No fabricated PASS. Commit and verify remote SHA. Owner approves both branches explicitly before merge/release/deploy.
