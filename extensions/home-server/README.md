# TX3 extension candidate (not installed)
HOLD MERGE / NO DEPLOY.
## Local utilities
Run python3 -m unittest discover -s extensions/home-server -v from repo root.
Read-only: python3 extensions/home-server/lan_tools.py --interface eth0 neighbors
Neighbor cache is incomplete and STALE does not prove online status.
Wake via authenticated administrator SSH:
sudo python3 extensions/home-server/lan_tools.py --interface eth0 wake --mac 02:11:22:33:44:55 --network 192.168.1.0/24
Replace sample MAC and network. No web control endpoint.
## Blocky isolated experiment
Configuration targets documented v0.34.0 schema; verify compatible official binary and trusted release SHA256 before use. Start with blocky-test.yml on 127.0.0.1:5353, metrics on 127.0.0.1:4000. Never advertise this address via DHCP. Confirm ports free; run as unprivileged user. Test with dig @127.0.0.1 -p 5353 example.com and +tcp, compare allowed and known blocked domains, inspect metrics with curl localhost:4000/metrics, measure RSS and peak during list refresh. Stop process after experiment. No persistent query logs, no database. Reference https://0xerr0r.github.io/blocky/v0.34.0/configuration/
## Remaining
Native version-pinned installer, firewall, service, safe rollback, recovery registry/restore, DNS metrics adapter, notification and DHCP discovery integration, dashboard and subnet ACL are not completed. No live changes until explicitly authorized for testing.
