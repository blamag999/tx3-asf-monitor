# TX3 Home Server extension — trial
HOLD MERGE / NO RELEASE. See INSTALL-ACCEPTANCE.md for single device test session.
Run from this directory:
- sudo bash install-test.sh /absolute/path/to/verified/blocky TRUSTED_SHA256
- bash test-device.sh
- python3 status.py
- python3 lan_tools.py --interface eth0 neighbors
- sh subnet-plan.sh ACTUAL_PRIVATE_LAN_CIDR (prints commands only)
- sudo bash uninstall-test.sh

Blocky trial listens only on loopback ports 5353/4000; no boot enable or host DNS change. Official compatible v0.34.0 binary and independently trusted digest required. Verify schema and version on TX3. Existing monitoring and backup untouched. Neighbor cache is incomplete; WOL requires authorized SSH administrator and target hardware support.

Pack from clean extension checkout using bash extensions/home-server/pack.sh /absolute/output.tar.gz. No production release.
Pending: persistent Blocky install and restricted LAN binding, router firmware adapter/supervisor, scheduled discovery, notification transport, dashboard ingest/rendering, recovery registry and restore. No live network cutover or merge until owner acceptance.
