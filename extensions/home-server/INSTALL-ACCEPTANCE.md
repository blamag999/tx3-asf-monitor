# Single installation/UAT session
HOLD MERGE / NO RELEASE. All live steps require operator present.
1. Record uname -m, free -h, systemctl state of ASF, Tailscale, monitor and backup timers; record current DNS and router inventory.
2. Obtain official compatible Blocky binary v0.34.0 and independently trusted digest. Run install-test.sh with absolute binary path and SHA256. Capture output. Check version and config schema on real device. If failed, do not proceed.
3. Run status.py, lan_tools.py neighbors, and test WOL via authenticated SSH. Neighbor cache is not an online inventory. Test actual target wake. Run subnet-plan.sh with actual LAN; review old settings and ACL before applying any commands.
4. Measure baseline and test RSS, peak on list refresh, CPU and DNS timings. No host DNS changes in isolated trial.
5. Router phase is blocked until firmware inventory and production DNS adapter/supervisor are implemented and reviewed. Do not point router at loopback trial; do not advertise TX3 as DHCP DNS.
6. Production Blocky bind/firewall, notification integration, dashboard and recovery restore require additional implementation. No claim of completion or live acceptance.
7. Roll back trial with uninstall-test.sh. Verify existing timers/services and DNS remain functional.
