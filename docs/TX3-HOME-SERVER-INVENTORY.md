# TX3 Home Server — measured baseline
Date: 2026-12-02. Source: owner SSH output. HOLD MERGE / NO RELEASE.
- aarch64/arm64; Armbian 26.11.4 Debian 12; kernel 6.12.120-ophub.
- RAM 1792 MiB, used 415, available 1376; swap 896 MiB unused; eMMC root 14G, 12G available.
- ASF MemoryCurrent 90103808 bytes; Tailscale 63102976 bytes. ASF, tailscaled, monitor and backup timers active.
- eth0 192.168.31.11/24; gateway 192.168.31.1. No global IPv6 shown in supplied inventory.
- systemd-resolved binds 127.0.0.53 and 127.0.0.54 TCP/UDP 53. Preserve stub and host DNS (9.9.9.9, 1.1.1.1 on eth0).
- iptables 1.8.9 nf_tables; INPUT/FORWARD/OUTPUT ACCEPT; existing ts-input/ts-forward chains. nft and dig absent; curl, python3, flock present.
- Tailscale 1.104.7; AdvertiseRoutes 192.168.31.0/24, RouteAll false, CorpDNS true, NoSNAT false, NetfilterMode 2; IPv4 and IPv6 forwarding already enabled. Do not modify; verify route approval in UAT.
## Binding implementation decisions
Native ARM64 Blocky, HaGeZi Light, isolated loopback trial 5353, metrics loopback 4000. LAN DNS binds only 192.168.31.11:53. Preserve systemd-resolved; reject conflicting wildcard or LAN sockets, not existing loopback stubs. Dedicated iptables chain before ts-input; allow only router source on eth0, deny other sources to LAN DNS TCP/UDP. Apply before service starts; no global flush. Persist via service lifecycle, verify reboot and firewall reload behavior. Install dig only as test dependency if needed. Router remains DHCP/gateway/client DNS. No Tailscale configuration change. Record actual RAM peaks and DNS latency during installation UAT.
Remaining: full installer, fail-safe firewall lifecycle, dashboard metrics, recovery and coordinated UAT. No live changes or main merge before owner acceptance.
