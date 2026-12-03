> Báo cáo lịch sử nghiệm thu; địa chỉ và tên người dùng đã thay bằng ví dụ, không phải cấu hình thực. Các lệnh HOLD dưới đây thuộc thời điểm nghiệm thu, không phải trạng thái nhánh hiện tại.

# AdGuard Home / CR8806 — hardware UAT baseline
2026-12-02, owner-provided SSH evidence. Supersedes Blocky design. HOLD MERGE / NO RELEASE.

TX3: native ARM64 AdGuard Home v1.0.1, /opt/AdGuardHome, DNS 192.168.50.10:53 TCP/UDP, web 192.168.50.10:3003, HaGeZi Normal, configured Cloudflare DoH and 4 MiB DNS cache, observed RAM 54.16 MiB. Blocky service and firewall removed. ASF/Tailscale/monitor/backup remained active. Host systemd-resolved loopback preserved. Dedicated TX3_ADGUARD iptables chain before ts-input permits router 192.168.50.1 on eth0, drops other DNS clients; firewall systemd dependency enabled. Actual rules verified; repeat negative-client and reboot tests for AdGuard.

CR8806: dnsmasq 2.80 START=19; failover procd START=15. Dedicated /tmp/tx3-dns/resolv.conf; original /tmp/resolv.conf.auto contains 94.140.14.14 and 94.140.15.15. Two states primary/fallback, 2 failures/3 successes. No periodic flash writes, no dnsmasq restart during ordinary transition intended. BusyBox 1.25.1 timeout -t SECS (exit 143 on TERM); nc IP PORT; hexdump -v -e '1/1 "%u "' available; od/logread absent. nslookup produced false positives during confirmed DNS service outage (22:24:48–22:25:19); NAT OUTPUT had no redirect rules. Root cause of nslookup behavior unresolved. Replacement direct TCP DNS frame validates length, ID, response flag, RCODE, question and answer count. Fixed-name probe may mask upstream failures via cache.

## Measured transition evidence
- 22:31:41 primary, good=3 bad=0
- 22:31:50 AdGuard stopped, inactive
- 22:31:56 fallback, good=0 bad=2; nameservers 94.140.14.14/94.140.15.15
- 22:32:21 AdGuard start requested
- 22:32:35 primary, good=3 bad=0; nameserver 192.168.50.10
- 22:32:46 AdGuard active
Mode transition PASS: 6s failover, 14s recovery. Actual uncached DNS through router during fallback, IPv6 client DNS advertisement, dnsmasq PID continuity, independent watchdog, firewall reboot/reload, full reboot and rollback remain unverified. Do not label full system accepted.

## Remaining integration
Reconcile feature branches against main, remove obsolete Blocky components only after checking shared dependencies, preserve installed configuration without credentials in Git, provide reproducible installers and protected backups, panel summary via authenticated read-only usage of AdGuard API (no browser credentials), bounded runtime probes and safe rollback. LF packaging. No live changes until operator authorizes UAT. Verify commit and remote branch tip.

## Backup/recovery implementation gate

The backup registry now treats AdGuard YAML, filter data, both systemd units and
the firewall program as required, includes both unit drop-in directories when
present, and excludes Blocky. Snapshot creation briefly stops AdGuard while
leaving the firewall applied. Recovery is limited to a checksum-pinned official
v1.0.1 Linux ARM64 asset and a previously verified snapshot; it restores
root-only credentials/filter permissions and starts the firewall before DNS.
Repository tests may prove archive selection, checksum failure and rollback,
but they do not replace the remaining hardware reboot and negative-client UAT.

## Candidate hardware UAT — 2026-12-02

Hardware evidence supplied by the Owner, 2026-12-02 (+07). The active acceptance scope was IPv4. DNS over IPv6 remains unverified: the Windows Ethernet adapter had a link-local address but no IPv6 resolver. HOLD MERGE MAIN / NO RELEASE. Restore on TX3 remains deferred at the Owner's request.

- Source: `5e429e510b92329e887260ce21327f9f39df83a2`. Panel SHA-256 `21fea58c9160f54d443a64706d58d745eead73a98535d150c2d90d631f0d73da`; Home Server SHA-256 `d51caa36a555c853cfbb756010d7126ea46ba1cbfb3a36df177afe5f5e3162f7`.
- Pre-upgrade backup PASS: protected configuration archive verified and AdGuard restarted. Archive SHA-256 `9b2f51b9fe41020c9cbc62685fa973a94b80d408e2e742be875d27442d4f7c1e`.
- Panel and Home Server activation PASS. Home Server archive shell scripts contained CRLF and the installer stopped on line 3. The operator normalized staged text files to LF before installation. The original archive checksum still identifies the input artifact. Official packaging must produce LF and verify raw bytes before use.
- Authenticated Panel API PASS after configuring the backend credential: HTTP 200, AdGuard Home v1.0.1, running and protection enabled, 2,119 total queries and 109 blocked at observation. AdGuard and firewall active.
- Firewall negative-client PASS before and after TX3 reboot: direct LAN-client UDP and TCP requests to TX3 failed, and both transports via CR8806 returned A records. The TX3 drop counter increased by seven packets (379 bytes) in each observation.
- TX3 reboot PASS: boot ID changed from `48ca1e0a-a53d-499a-8724-7afa82bddf19` to `e9c732c3-5888-465d-b4a5-5467b7635a70`. Panel, AdGuard and firewall active after boot. At 23:45:50 CR8806 was primary, using TX3, with dnsmasq PID 2432.
- Backup verification and staging PASS: the 03:00 legacy snapshot was correctly refused because required AdGuard entries were missing. New snapshot `tx3-2026-12-02_234833.tar.gz` passed local/cloud verification and recovery staging. Live restore was deferred.
- Router fallback, watchdog, reboot and rollback evidence is recorded in the CR8806 candidate UAT document.
