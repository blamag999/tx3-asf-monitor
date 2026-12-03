# TX3-SECURITY-HARDENING-01 implementation report

HOLD MERGE MAIN / NO RELEASE / NO DEPLOY. Main at source baseline `1912aa93e051c310af9e8e1b97d2d93d791e54ab`. Implementation dispatch `e5c68711a297a66327c7eac26f99f82d0dbf8e39`.

| Workstream | Implementation | Candidate |
| --- | --- | --- |
| SEC-A | Encrypted backup and trusted recovery | `ace3d0b3677b333b041448ac2d4087067385f160` |
| SEC-B | IPv4/IPv6 DNS guard before Tailscale filtering, independent management guard, X11 disabled by scoped drop-in | `eeb746a96cae59fdc7773d1fcfad888b1d6136dd` |
| SEC-C | ASF and AdGuard Home hardening drop-ins with standard application directories writable | `a963872c5caa66b21d9897451a4bb9ca6f560a6f` |
| SEC-D | Per-source login backoff, strict HTTP framing, local-only AdGuard API, optional telemetry isolation, ASF ingest bounds | `ff9b7fea9edadee79b8cfcc59868cf0c7d5ff478` |
| SEC-E | Pre-sign source and package guard, exact release inventory, pinned signed bootstrap instructions | `43e0caef3e30aec68b7e975305f6e89c13de462f` |

## Outcome

**BLOCKED.** The offline candidate passed consolidated acceptance. G02 still needs an owner-only Drive round trip and real ACL verification. G03 now has a documented full-storage rollback procedure validated on offline fixture images. A clean Armbian ARM64 restore, boot and full rollback drill still require owner-authorized UAT. Recovery readiness is required before network activation.

Integration merge `82b1813e0027b772dd7ccac44a6da7fd2dc04336` retains all five task tips. Tested candidate `80b85bd37d10e1d53da28a3ae0ebf05ad06e8564`. Integration requires all six new runtime files in the applicable package manifests. Shared installers track the new drop-ins and recovery runtime in rollback. The unified restore command forwards the protected registry and optional trusted digest, and selects the signed full suite or the pinned legacy nested layout as appropriate. Fresh backup installation stages its timers. Upgrades require a root-owned 0600 rclone configuration and an initialized registry before replacing the backup runtime.

## Acceptance

One consolidated offline round passed 26 backup, 7 recovery, 47 panel, 5 collector and 3 LAN-tool tests. The Node in-memory Apps Script ingestion harness, tracked Bash syntax and `git diff --check` passed. After remediation, affected recovery, backup and package checks passed. A synthetic signed full suite reached AdGuard preflight, where the harness intentionally stopped before live changes. The unified restore fixture forwarded the snapshot, digest, rclone configuration and protected registry intact.

| Gate | Status | Evidence and remaining work |
| --- | --- | --- |
| G01 | PASS | AES-256 AE-2 strength 3, Deflate level 3, streaming authenticated read, correct and wrong passwords, and corrupted ciphertext tested. On Cloud x86_64, 68,114,432 synthetic bytes produced 33,808,447 ciphertext bytes in 1.243 s wall for write plus authenticated read (1.093 s user, 0.104 s system, 18,796 kB peak RSS, 96% of one CPU). ARM64 dependency wheel hash checked. Repeat on the device for performance evidence. |
| G02 | BLOCKED | Mocked Drive rotation covers interruptions, reconciliation, upload readback, decryption, ACL rejection, prior recovery retention and manual pins. The independent-download audit test checks the file digest, remote bytes, folder/object ACL and AES authentication without publishing or extracting. A real owner download and live ACL observation require separate Drive authorization. History and legacy snapshots are retained. Password garbage collection has no complete reference inventory and therefore remains disabled. |
| G03 | BLOCKED | Legacy ZIP/TAR and local rclone Crypt coverage, bounded staging, exact inventory and trusted bootstrap checks passed. Offline fixtures restored two images byte-for-byte after simulated partial writes and rejected a corrupt image. Clean-device apply, service checks and real storage rollback remain unverified. Legacy SSH keys and overrides require stage review. |
| G04 | DEFERRED — DEVICE UAT | Local tests exercise protected input and config checks. Verify effective ASF/rclone ownership and permissions. Migrate a previous user-owned rclone config and initialize the verified recovery bundle before enabling timers. Inventory cron, rc-local, custom units and VPN state before expanding backup scope. |
| G05 | DEFERRED — DEVICE UAT | Mocked nft-backed IPv4/IPv6 restore validates mangle precedence, idempotence, legacy jump retirement and independent teardown. Cloud lacked network namespace capabilities. Arm and exercise timed rollback with an independent rescue session. |
| G06 | DEFERRED — DEVICE UAT | Confirm LAN rescue, non-root sudo, password/key SSH and TCP forwarding, Tailscale transport and reconnects, subnet and Serve access, router-only DNS, IPv6 denial, failover and reboot. Tailnet root and grants remain subject to separate owner verification. |
| G07 | DEFERRED — DEVICE UAT | Static drop-in settings and install/rollback modes passed. Cloud system scope could not run systemd verification. Inspect effective unit paths and capabilities, then confirm ASF IPC/farming/updater and AdGuard DNS/filter/config/updater compatibility. |
| G08 | PASS offline | Bounded source-scoped backoff, proxy/origin/session/CSRF and request framing covered. Synthetic 0600 raw panel migration retained the passphrase, rolled back on restart failure and was idempotent. Real Serve identity and owner migration remain device UAT. |
| G09 | PASS offline | Optional AdGuard failure and nonfinite queued data did not block core upload or queue drain. HMAC, schema, dedup and ASF bounds passed the in-memory ingestion harness. Production queue, Apps Script and Hub compatibility remain separate UAT. |
| G10 | PASS offline | Redacted history and release scan, package inventory and signature/checksum checks completed. Device package inventory, device trust anchor and the real storage rollback drill remain deferred. |
| G11 | PASS offline | Shared installer syntax and diff checks passed. Suite fixture verifies normal installation and rollback of previously existing and new drop-ins and AES runtime files. |
| G12 | PASS | One unpublished full suite retained, with 99 files verified against Git. The companion 50-file panel layout and source scan of 127 tracked files passed. An ephemeral test key verified the suite signature. No production signing key was used. |

## Release evidence

The redacted scan covered 18 Git tags, 472 unique reachable blobs, and all 23 downloadable release archives across 18 release records. It read 1,115 regular entries without skips. Strong credential and private-key indicators yielded zero findings. The URL heuristic identified a command-log redaction fixture repeated in 12 archives. Other heuristic hits were placeholders, literals, or fixtures. No exposure was confirmed within this scan's coverage.

All 23 detached signatures and 17 available checksum entries verified. Published public key files yielded one unique key and matched the repository-pinned recovery fingerprint. Verification against the owner-provisioned device trust anchor remains device UAT.

The dependency check covered pyzipper 0.4.0 (CVE-2026-44722 fixed), pycryptodomex 3.24.2 (above the 3.19.1 fix for CVE-2023-52323) and pinned ASF 6.3.11.7 (above the 6.3.10.4 fix for GHSA-638f-693r-f7qr). The historical Rclone 1.60.1 inventory requires rechecking against Bookworm advisories CVE-2024-52522 and CVE-2026-93986. The repository avoids `--links`/`--metadata` and downloads with `rclone cat` into a caller-chosen file. Active Armbian, OpenSSL, OpenSSH, Python, Rclone, Tailscale and AdGuard versions and backports need device inventory. [Debian tracker](https://security-tracker.debian.org/tracker/source-package/rclone) · [Tailscale bulletins](https://tailscale.com/security-bulletins) · [AdGuard Home releases](https://github.com/AdguardTeam/AdGuardHome/releases)

## Recovery follow-up

Tested candidate `ba1e420bec1beb76ff6afa6423bc6dc4bf6572f2` adds the G02 audit and the G03 cold rollback procedure. Four targeted bundle tests passed. A fixture drill captured, hashed and restored two regular-file images after simulated partial apply, rejected a corrupt image before writing and verified restored bytes with `cmp`. The drill used synthetic files and did not boot an Armbian system. Package inventory and ephemeral signature checks passed again. The rollback baseline, isolated boot/data media, and evidence checklist are documented in [Recovery](07-RECOVERY.md).

For G02 UAT, use an existing verified bundle with independently retained upload evidence. Creating a bundle requires separate authorization if one is unavailable. If the owner also tests unpacking into a private destination, record the 0700 directory and 0600 file modes.

For G03 UAT, boot a restored baseline copy before apply and use isolated endpoints. Exercise rollback after dependency provisioning, account creation, service stop, application installation, data restore, AdGuard activation and final enablement. Compare package/account inventory, managed files and modes, unit enablement and active state, and management connectivity after boot. Perform a separate successful clean restore. Full rollback is an operator-run storage recovery. Resume continues a partial apply, and external side effects require separate handling.

## Package, update and rollback

The unpublished suite uses the existing `panel-v1.4.5` version for offline packaging. SHA-256 `7f4b2013a9d5e5356dc44f0e74fe02c6899471a4bbe06187ded6e12be0a713f6`. The version is already published at a different commit, so a future owner-authorized release needs a new version. Existing releases and tags remain intact.

Validate encrypted recovery and restore before any network change. Keep the last verified bundle, prior passwords and legacy backups, and retain saved service files. Use the named drop-in rollback and the independent timed network rollback during authorized device UAT. Verify non-root sudo and rescue access before changing direct root access. Drain any existing out-of-bounds ASF queue before deploying the stricter Apps Script validator. Live Apps Script, Hub, device, tailnet and router settings remain under the deployment hold.

## Branch cleanup

All five task tips are parents of the integration merge. Their local and remote branches and clean worktrees were removed after the original integration push was verified. Main and unrelated refs are outside cleanup scope.
