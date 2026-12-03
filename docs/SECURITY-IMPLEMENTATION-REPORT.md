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

**BLOCKED.** The offline candidate passed consolidated acceptance. G02 still needs an owner-only Drive round trip and real ACL verification. G03 still needs clean Armbian ARM64 recovery evidence and a rollback procedure for a failed full apply. The current apply is resumable and has AdGuard rollback coverage. Recovery readiness is required before network activation.

Integration merge `82b1813e0027b772dd7ccac44a6da7fd2dc04336` retains all five task tips. Tested candidate `80b85bd37d10e1d53da28a3ae0ebf05ad06e8564`. Integration requires all six new runtime files in the applicable package manifests. Shared installers track the new drop-ins and recovery runtime in rollback. The unified restore command forwards the protected registry and optional trusted digest, and selects the signed full suite or the pinned legacy nested layout as appropriate. Fresh backup installation stages its timers. Upgrades require a root-owned 0600 rclone configuration and an initialized registry before replacing the backup runtime.

## Acceptance

One consolidated offline round passed 26 backup, 7 recovery, 47 panel, 5 collector and 3 LAN-tool tests. The Node in-memory Apps Script ingestion harness, tracked Bash syntax and `git diff --check` passed. After remediation, affected recovery, backup and package checks passed. A synthetic signed full suite reached AdGuard preflight, where the harness intentionally stopped before live changes. The unified restore fixture forwarded the snapshot, digest, rclone configuration and protected registry intact.

| Gate | Status | Evidence and remaining work |
| --- | --- | --- |
| G01 | PASS | AES-256 AE-2 strength 3, Deflate level 3, streaming authenticated read, correct and wrong passwords, and corrupted ciphertext tested. On Cloud x86_64, 68,114,432 synthetic bytes produced 33,808,447 ciphertext bytes in 1.243 s wall for write plus authenticated read (1.093 s user, 0.104 s system, 18,796 kB peak RSS, 96% of one CPU). ARM64 dependency wheel hash checked. Repeat on the device for performance evidence. |
| G02 | BLOCKED | Mocked Drive rotation covers interruptions, reconciliation, upload readback, decryption, ACL rejection, prior recovery retention and manual pins. No real private Drive round trip or owner-only ACL observation. History and legacy snapshots are retained. Password garbage collection has no complete reference inventory and therefore remains disabled. |
| G03 | BLOCKED | Legacy ZIP/TAR and local rclone Crypt coverage, bounded staging, exact inventory and trusted bootstrap checks passed. Clean-device apply, restored data and service operation, and full rollback remain unverified. Legacy SSH keys and overrides require stage review. |
| G04 | DEFERRED — DEVICE UAT | Local tests exercise protected input and config checks. Verify effective ASF/rclone ownership and permissions. Migrate a previous user-owned rclone config and initialize the verified recovery bundle before enabling timers. Inventory cron, rc-local, custom units and VPN state before expanding backup scope. |
| G05 | DEFERRED — DEVICE UAT | Mocked nft-backed IPv4/IPv6 restore validates mangle precedence, idempotence, legacy jump retirement and independent teardown. Cloud lacked network namespace capabilities. Arm and exercise timed rollback with an independent rescue session. |
| G06 | DEFERRED — DEVICE UAT | Confirm LAN rescue, non-root sudo, password/key SSH and TCP forwarding, Tailscale transport and reconnects, subnet and Serve access, router-only DNS, IPv6 denial, failover and reboot. Tailnet root and grants remain subject to separate owner verification. |
| G07 | DEFERRED — DEVICE UAT | Static drop-in settings and install/rollback modes passed. Cloud system scope could not run systemd verification. Inspect effective unit paths and capabilities, then confirm ASF IPC/farming/updater and AdGuard DNS/filter/config/updater compatibility. |
| G08 | PASS offline | Bounded source-scoped backoff, proxy/origin/session/CSRF and request framing covered. Synthetic 0600 raw panel migration retained the passphrase, rolled back on restart failure and was idempotent. Real Serve identity and owner migration remain device UAT. |
| G09 | PASS offline | Optional AdGuard failure and nonfinite queued data did not block core upload or queue drain. HMAC, schema, dedup and ASF bounds passed the in-memory ingestion harness. Production queue, Apps Script and Hub compatibility remain separate UAT. |
| G10 | PASS offline | Redacted history and release scan, package inventory and signature/checksum checks completed. Device package inventory, device trust anchor and full bootstrap rollback remain deferred as described below. |
| G11 | PASS offline | Shared installer syntax and diff checks passed. Suite fixture verifies normal installation and rollback of previously existing and new drop-ins and AES runtime files. |
| G12 | PASS | One unpublished full suite retained, with 99 files verified against Git. The companion 50-file panel layout and source scan of 127 tracked files passed. An ephemeral test key verified the suite signature. No production signing key was used. |

## Release evidence

The redacted scan covered 18 Git tags, 472 unique reachable blobs, and all 23 downloadable release archives across 18 release records. It read 1,115 regular entries without skips. Strong credential and private-key indicators yielded zero findings. The URL heuristic identified a command-log redaction fixture repeated in 12 archives. Other heuristic hits were placeholders, literals, or fixtures. No exposure was confirmed within this scan's coverage.

All 23 detached signatures and 17 available checksum entries verified. Published public key files yielded one unique key and matched the repository-pinned recovery fingerprint. Verification against the owner-provisioned device trust anchor remains device UAT.

The dependency check covered pyzipper 0.4.0 (CVE-2026-44722 fixed), pycryptodomex 3.24.2 (above the 3.19.1 fix for CVE-2023-52323) and pinned ASF 6.3.11.7 (above the 6.3.10.4 fix for GHSA-638f-693r-f7qr). The historical Rclone 1.60.1 inventory requires rechecking against Bookworm advisories CVE-2024-52522 and CVE-2026-93986. The repository avoids `--links`/`--metadata` and downloads with `rclone cat` into a caller-chosen file. Active Armbian, OpenSSL, OpenSSH, Python, Rclone, Tailscale and AdGuard versions and backports need device inventory. [Debian tracker](https://security-tracker.debian.org/tracker/source-package/rclone) · [Tailscale bulletins](https://tailscale.com/security-bulletins) · [AdGuard Home releases](https://github.com/AdguardTeam/AdGuardHome/releases)

## Package, update and rollback

The unpublished suite uses the existing `panel-v1.4.5` version for offline packaging. SHA-256 `f3bb42d29f1e1528f26aef33f29fbe6035d9cbb30c6f93a223d218c02546eb60`. The version is already published at a different commit, so a future owner-authorized release needs a new version. Existing releases and tags remain intact.

Validate encrypted recovery and restore before any network change. Keep the last verified bundle, prior passwords and legacy backups, and retain saved service files. Use the named drop-in rollback and the independent timed network rollback during authorized device UAT. Verify non-root sudo and rescue access before changing direct root access. Drain any existing out-of-bounds ASF queue before deploying the stricter Apps Script validator. Live Apps Script, Hub, device, tailnet and router settings remain under the deployment hold.

## Branch cleanup

All five task tips are parents of the integration merge. Cleanup is limited to those five exact verified task SHAs and their clean worktrees, after the report commit is verified on GitHub. Main and unrelated refs are outside cleanup scope.

## G02/G03 follow-up — offline review
Reviewed exact handoff fe39fabf676178c01533493f801bc5c2b821e98b: backup/rclone-recovery.py, recovery/recover.sh, apply.sh, restore-data.py, install-suite.sh. No live access authorized.

**G02 owner UAT (read-only verification):** use an existing verified encrypted bundle, not rotation. Owner independently downloads it from the private Drive folder using their browser; retain original filename and compare SHA-256 with the digest suffix and independently retained upload evidence. Verify folder and file ACL via Drive permissions API (one non-deleted user/owner, no additional permissions or pagination), using the existing private_folder/check_permissions/immutable_object_private helpers in an authorized environment. Run rclone-recovery.py --unpack with the pinned AES interpreter, downloaded ZIP and a new private destination; enter password interactively. Confirm authenticated decryption, exact two-member inventory, active generation, 0700 directory and 0600 files. Report only PASS/FAIL, counts, modes and redacted digest-match result; never print contents, token, owner identity or folder ID. No upload, rotation, prune or password retirement. If no existing encrypted bundle is available, separate authorization is needed to create one. G02 remains BLOCKED.

**G03 rollback boundary:** apply.sh creates users, provisions dependencies, stops units, overwrites application/config/state and host identity files, installs units, and starts services. recover.sh also installs OS packages before apply and records a resumable checkpoint. Existing AdGuard and suite-upgrade rollback do not cover this full transaction. A file-only rollback cannot honestly guarantee reversal of package maintainer scripts, account changes, systemd links, or external writes. Do not advertise resume as rollback.

**Full local rollback procedure for clean ARM64 UAT:** use a disposable Armbian Bookworm ARM64 boot medium or isolated VM with equivalent storage. Before invoking recover.sh, shut down and capture a verified offline image/snapshot of the entire test boot disk (all partitions, boot metadata and filesystem state); preserve a separate rescue boot path and independent copy of the verified encrypted input. Verify snapshot readability and ability to boot a restored copy before apply. Keep production credentials, production network and real Drive/Apps Script endpoints out of the fixture; use isolated test endpoints. Inject failures after dependency provisioning, user creation, service stop, ASF/Monitor/Panel installation, data restore, AdGuard activation and final enablement, one representative failure per distinct mutation boundary. On failure isolate the test instance, retain redacted logs/checkpoint externally, power off, restore the entire pre-apply disk snapshot using the rescue environment, then boot and compare pre-apply package/account inventory, managed files/modes, systemd enablement and active state, network access and absence of newly created application state. Verify a successful clean restore separately. Never restore an image onto the production eMMC as a test. External side effects are not reverted by disk rollback; isolate them beforehand. If rollback verification fails, stop and retain evidence. This is a manual whole-system recovery procedure, not automatic transactional rollback.

**Remaining:** no executable rollback changes or new test runs in this follow-up; the available GitHub access supports source review and documentation, not a verified ARM64/systemd execution environment. G03 remains BLOCKED pending implementation/validation of the required apply rollback behavior and separately authorized clean-device UAT. Prior offline PASS evidence is unchanged. No merge, release, deployment, Drive operation or device mutation.
