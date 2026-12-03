# TX3 Security Review — Decision Register

Status: SECURITY DESIGN / HOLD IMPLEMENTATION / NO RELEASE / NO DEPLOY
Owner decision 2026-12-03: evaluate alternatives until the best balanced design is agreed; only implement after explicit owner approval.

## Scope and authorization
Allowed: read-only repository/history and device evidence, threat modelling, alternative comparison, documentation commits and pushes.
Prohibited: runtime or source changes, installers/workflows, credential rotation, backup migration, branch deletion/history rewrite, build/release/deploy. Do not treat a recommendation as approval.

## Baseline
Static review baseline 9503adc25f384b86c922c9ada6fc48c43fb7361c. Review is PARTIAL, not a security certification. No confirmed compromise. No live penetration tests, dependency CVE scan, full history scan, cloud ACL or device permission verification completed.

## Findings register
| ID | Topic | Preliminary priority | Evidence / limitation |
|---|---|---|---|
| SEC-01 | Ordinary ZIP backup confidentiality | High candidate | backup/backup.sh; inspect exact sensitive inventory and cloud access before rating |
| SEC-02 | Separate rclone recovery configuration | High candidate | recovery copy contains OAuth/crypt material; verify sharing and threat model |
| SEC-03 | Device-specific hardcoded values | Medium candidate | collector, adguard, backup, restore; private IP/user are not credentials |
| SEC-04 | Git history and old release secrets | Unassessed | full scan pending; do not assert leak |
| SEC-05 | Tailnet grants and service exposure | Unassessed | actual ACL/Funnel/device evidence pending |
| SEC-06 | Proxy trust and session isolation | Medium candidate | server.py exact host/origin; negative tests pending |
| SEC-07 | AdGuard API transport/redirect | Medium candidate | adguard.py; inspect redirect handling and local threat model |
| SEC-08 | Optional credential failure isolation | Medium candidate | adguard_toggle.py required credential may prevent monitor startup |
| SEC-09 | Login rate limiting | Medium candidate | one-second global interval; compare backoff vs lockout DoS |
| SEC-10 | Ingest resource bounds | Medium candidate | Protocol.gs and Storage.gs; quota/payload limits |
| SEC-11 | Release assurance | Medium candidate | signed packages; regression tests opt-in; compare mandatory structural checks |
| SEC-12 | IPv6 DNS/firewall scope | Unassessed | device evidence pending |

Severity is provisional; missing evidence is not a confirmed vulnerability.

## Proposed decision criteria (not yet approved)
Security 30%, stability 25%, recovery 20%, operational simplicity 15%, resource overhead 10%. Reject options that break existing access, failover, backup recovery or module isolation regardless of score.

## Evaluation sequence
1. Inventory assets, trust boundaries, secrets and exact backup inclusion/exclusion. Scan current tree, history and published assets without printing secret values.
2. Compare backup designs: existing private Drive with account hardening; selective encrypted secret bundle with independent recovery key; full archive encryption. Assess loss of key, offline recovery, rotation and migration.
3. Review remote access: existing Serve with least-privilege grants vs dedicated proxy or subnet access; preserve application authentication, no Funnel. Check SSH and IPv4/IPv6 firewall with read-only evidence.
4. Review application and supply chain: root helper, proxy/session, optional telemetry, ingest quotas, signed package validation, dependency CVEs and recovery.
5. Consolidate alternatives, costs, residual risks, acceptance criteria, rollback and owner decision. No implementation until explicit approval.

## Decision log
All remediation options OPEN. No implementation approved. Keep ordinary ZIP and existing services unchanged during evaluation. Use anonymized examples in all public documentation; do not publish actual device identifiers, raw credential evidence or cloud account identifiers.

## Device evidence — 2026-12-03 (anonymized)
Owner supplied read-only output after separately enabling AdGuard Serve. Armbian 26.11.4 Bookworm, kernel 6.12.120-ophub; cached APT lists two upgrades (armbian-config, base-files), not proof of CVE coverage. No failed systemd units. Monitor and backup inactive at snapshot, consistent with oneshot design but timers/results not verified.

- Listeners: SSH TCP 22 wildcard IPv4/IPv6; DNS 53 TCP/UDP LAN; panel LAN 80/443/9443 and loopback 8780; ASF loopback 1242 IPv4/IPv6; AdGuard LAN 3003; tailnet 5252/8443/8444/9443 and unidentified TCP 42081; Tailscale transport UDP 41641 wildcard. Serve reports tailnet-only ASF TLS-terminated TCP, panel HTTPS and AdGuard HTTPS. AdGuard LAN backend accepted by installed Serve; listener confirmed, remote login not evidenced. No router WAN or grants verification.
- SSH: root and empty passwords disabled, MaxAuthTries 3, single allowed user, password and public key enabled, X11 and TCP forwarding enabled. Candidate: disable unused X11, preserve password and tunnel access; verify effective Match rules and Tailscale SSH separately.
- Panel dedicated user, CAP_NET_BIND_SERVICE, strict filesystem, private tmp, protected home, no new privileges. Monitor DynamicUser and similar sandbox; full capability output truncated. ASF ordinary user, NoNewPrivileges yes, other listed sandbox settings off. AdGuard, backup and tailscaled default root, listed sandbox settings off. Root is not by itself a vulnerability; assess least privilege per service, avoid disrupting DNS, backup or networking.
- IPv4 INPUT/FORWARD/OUTPUT ACCEPT; ts-input precedes DNS guard and accepts tailscale0, so tailnet traffic can bypass later DNS guard subject to Tailscale policy. LAN DNS guard allows router on LAN interface, drops other matching DNS traffic. IPv6 filter table ACCEPT with no listed rules; other nftables tables and router firewall not inspected. Do not infer WAN exposure from bind addresses alone.
- Credential directories 700 root or 750 root:panel group; password/CA private key/ASF IPC/monitor config 600 root; server key and AdGuard credentials 640 root:panel group. Backup directory 700 root. Archive and rclone file permissions/cloud sharing not evidenced.

### Preliminary design comparison: network and service hardening
A: retain existing configuration, tighten tailnet grants and disable unused X11 after approval. Lowest operational risk, residual LAN/IPv6 exposure.
B: A plus narrowly scoped host firewall for management and DNS, preserve established traffic, LAN rescue, Tailscale transport and subnet routing. Prefer staged rules with timed rollback and independent recovery access; verify nftables/iptables backend and IPv6 first. Candidate preferred, not approved.
C: broad default-deny firewall plus extensive service isolation/user migration. Greater regression risk, not justified before threat model and compatibility checks.
AdGuard: compare existing root service with incremental systemd sandbox versus dedicated service user and minimal capabilities. Prefer incremental compatible hardening first; preserve writable configuration/filter paths, DNS and update behavior. No extra daemon. ASF similarly evaluate minimal sandbox; backup root access and tailscaled vendor unit should not be blindly restricted.

Next read-only evidence: full firewall backend/rules, global IPv6 presence (redacted), Tailscale grants and router WAN forwarding, timer status and last result, archive/rclone metadata, ASF authentication state, service unit capabilities. No raw identifiers or secrets in public docs. HOLD IMPLEMENTATION.

## Backup design alternative — password-protected ZIP (owner proposal)
Status: preferred candidate for evaluation, NOT approved for implementation.
Use interoperable WinZip AES-256 ZIP, not legacy ZipCrypto. Keep ordinary rclone upload and existing schedule, retention, local verification and legacy restore. Encrypt separate rclone recovery copy too; independent offline password recovery is essential. ZIP filenames/metadata remain visible; use generic names. Password must not appear in argv, logs, Git, cloud folder or archive. Root-only credential, independent password manager/offline copy, retain old passwords for old archives. Do not delete old backups automatically.
Implementation feasibility pending: Python stdlib zipfile cannot create AES ZIP or decrypt WinZip AES; compare maintained AES ZIP library (e.g. pyzipper) with CLI tools, including safe secret input, ARM64 availability, dependency maintenance, streaming memory, authenticated extraction, corruption/wrong-password handling, and compatibility with 7-Zip. Existing checksum is not independent authenticity if stored beside archive; preserve trusted digest verification. Check exact backup exclusions and recovery bootstrap, including no circular dependency on rclone config. Verify full restore on clean environment before migration; old unencrypted cloud copies remain a confidentiality risk until owner-approved retention cleanup. No changes to source or device.

## Backup/recovery detailed review — design only
Sources: backup/install.sh, backup/registry.json, backup/rclone-recovery.py, recovery/stage.py, recovery/restore-data.py. Additional findings:
- SEC-13: installer requires a specific historical archive and digest even before fresh installation; remove device-specific baseline dependency in candidate design, preserve verification of selected archive.
- SEC-14: registry and restore hardcode a login account; parameterize identity and validate ownership mapping.
- SEC-15: ZIP testzip runs before expanded-size/free-space checks; bound entry count, individual/aggregate sizes and decompression before expensive verification, including verify-only mode.
- SEC-16: inventory validation reads whole files into memory; stream SHA-256, bound metadata reads and reject duplicate/missing inventory records.
- SEC-17: archives include executable monitor/backup code and systemd units; authenticated archive does not establish code provenance. Prefer trusted signed installer for executable code and units, restore validated data/config separately; review overrides and SSH authorized keys before activation.
- SEC-18: registry pending inventory includes cron, rc-local, custom scripts, VPN/Tailscale. Inventory actual usage before extending backup; preserve deliberate exclusions and reauthentication requirements. Do not automatically restore machine identity or CA private key.

Preferred candidate: direct streaming AES-256 ZIP creation, Deflate level 6 initially, no plaintext intermediate archive, fail closed if password unavailable. Evaluate pyzipper maintenance and ARM64 dependency availability before selecting it. Keep legacy ZIP/tar restore. Validate encryption of every regular file, password/authentication, path allowlist, size budgets and complete inventory before modifying live services. SHA-256 sidecar is corruption detection, not independent authenticity; trusted digest or authenticated provenance required for privileged restore.

Rclone recovery already checks owner-only folder and object permissions, verifies uploaded bytes and retains current/previous. Preserve those protections. Random AES salt means encrypted bytes change even for identical plaintext; use protected local content fingerprint and password-generation identifier for deduplication, ciphertext digest for remote verification. Retain dedicated recovery folder and versioned objects; no plaintext upload fallback. Preserve old copies until explicit cleanup approval. Verify independent access to Drive and password on clean machine; no circular dependency on rclone configuration. Password loss is unrecoverable. Existing registry excludes certain panel/CA and Tailscale identity credentials; preserve reauthentication rather than silently expanding scope.

Recovery candidate: trusted bootstrap, choose archive, enter password via protected input, verify and stage, validate config and identity, restore selected modules, health check and rollback. No service stop before preflight passes. Benchmark peak RSS, elapsed time, disk space and restore compatibility using representative nonsecret fixtures after implementation approval. No source/device changes or release authorized.

## Password policy refinement — owner proposal, pending final approval
Supersedes earlier proposed mandatory 24-character minimum. Candidate: owner-selected password, minimum 8 characters as usability compromise, recommend at least 12 and preferably a longer random password or multiword passphrase; warn on weak/common passwords. No mandatory composition or periodic rotation. AES ZIP permits offline guessing; short predictable passwords remain unsafe regardless of AES key size. Evaluate strength guidance and cross-platform encoding compatibility.
Keep only current password on TX3 in root-only credential; owner retains previous passwords independently. Nonsecret password generation identifiers (e.g. k01, k02) may be included in archive filenames/metadata, not password hashes or hints. Filename grammar changes require compatibility review of backup discovery, retention, verification and restore; alternatively use existing filenames plus nonsecret metadata. Generation identifiers are hints, not authentication. Recovery detects actual archive format, supports legacy plain ZIP/tar and AES ZIP with current or manually supplied historical password, never falls back to plaintext creation. Old archives remain unchanged; compatibility does not recover forgotten passwords. Rotation must preserve old recovery objects and create/verify new encrypted rclone recovery object even if source config unchanged. Failed rotation must not destroy last verified recovery path. No implementation approved.

## Password history retention — revised owner proposal
Supersedes candidate current-password-only retention. Owner wants to remember only latest password; TX3 retains historical passwords while referenced by backups. Candidate: root-only local password registry plus AES-256 password-recovery ZIP encrypted with latest password, stored in private Drive recovery location. No new daemon. Latest password unlocks history on clean-machine recovery without old TX3 or rclone credentials. Tradeoff: compromise of latest password plus recovery archive exposes retained historical passwords; rotation does not revoke access to previously copied archives or recovery bundles. Never log passwords or expose history through ordinary UI.
Rotation must be crash-recoverable: stage new credential and recovery bundle, upload versioned object, verify remote bytes and decryptability, preserve prior verified recovery path, then commit local active generation and report success. Coordinate locks with backup/recovery and reconcile interrupted transactions. Do not overwrite sole recovery object in place. Verify owner-only ACL. No plaintext fallback. Garbage collect old passwords only after complete successful local/remote/queue/recovery-object inventory confirms no references; unavailable inventory means retain. Manual pin for offline copies outside managed scope; communicate that deleted passwords cannot be recovered. Update and verify recovery bundle before retiring local history; old remote bundles/trash and copies may retain passwords. No automatic deletion of legacy archives authorized. Evaluate combining password history and rclone recovery into one encrypted bootstrap bundle to reduce duplication, preserving independent access and legacy compatibility. Pending owner approval and implementation tests.

## Owner decision — Backup & Recovery
APPROVED DESIGN: owner confirmed preceding password-history proposal including combined encrypted recovery bundle, latest-password-only user workflow, reference-aware retention and legacy compatibility. Approval is design only; HOLD IMPLEMENTATION / NO RELEASE / NO DEPLOY remains. Detailed dependency selection and transaction acceptance tests remain implementation planning items.

## Network access design — next candidate
Reviewed extensions/home-server/firewall.sh and tailscale/README.md against supplied device evidence. Existing dedicated DNS chain, lock and noflush update are useful. Repeated start inserts duplicate INPUT jumps; Tailscale chain ordering observed on device can bypass DNS guard. Device-specific IP/interface values are hardcoded. Candidate: retain existing firewall backend if compatible, separate persistent management protection from AdGuard lifecycle, idempotent owned chains, IPv4/IPv6 parity, preserve Tailscale-managed chains and subnet forwarding. Restrict DNS to router on LAN; deny direct tailnet DNS unless explicitly needed. Preserve LAN rescue and authorized tailnet SSH/panel/AdGuard, ASF loopback and Serve, existing Tailscale web client pending necessity review. No public WAN forwarding/Funnel. Keep password SSH, public key option, port 22, single allowed user and MaxAuthTries 3; disable unused X11, verify GatewayPorts off, preserve required tunnels. Prefer grants/ACL least privilege and application authentication; actual policy not yet inspected. Do not install additional firewall daemon or Fail2ban by default. Firewall changes require staged timed rollback, second independent SSH session, IPv4/IPv6 and DNS failover tests, Tailscale reconnect/reboot and rule-order tests. No implementation approved.
