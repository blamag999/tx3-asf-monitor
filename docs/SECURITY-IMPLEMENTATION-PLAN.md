# TX3-SECURITY-HARDENING-01
Owner approved 9/9 designs, parallel implementation, integration and verified task-branch cleanup. HOLD MERGE MAIN / NO RELEASE / NO DEPLOY (including live device, tailnet and Apps Script changes).
Source baseline: 1912aa93e051c310af9e8e1b97d2d93d791e54ab. Original dispatch: f9073eac71f55ce4e43e4c9d07295d1519d23fc1.
Lead Implementer + Integrator: this is the authoritative execution contract. Read AGENTS.md if present; consult SECURITY-REVIEW.md only for evidence or unresolved questions.

## Parallel scope
- SEC-A `task/SEC-A-backup-recovery`: WinZip AES-256 (not ZipCrypto), Deflate 3, streaming, one compression thread, Nice=19/idle I/O, existing schedule. Choose maintained ARM64-compatible tool; protected password input, no argv/log/plaintext archive or fallback. Root-only current/history registry; owner remembers latest password; combined encrypted password history+rclone recovery bundle independently downloadable from private Drive. Versioned rotation under locks: stage, upload, verify bytes/decryptability/owner-only ACL, preserve prior recovery, then activate; reconcile interruption. Dedup via protected content fingerprint+generation, remote ciphertext digest. Retain passwords if inventory incomplete; GC only after complete local/remote/queue/recovery reference check, honor manual offline pins; verify updated bundle before retirement. No automatic deletion of legacy backups. Legacy ZIP/TAR/Crypt restore; trusted bootstrap, bounded metadata/entries/expanded size/free space before decompression, streaming SHA, exact inventory, path allowlist, validate data/config/identity before stopping services; signed trusted code/units rather than blindly restoring executables. Review SSH keys/overrides. Remove hardcoded baseline/account/IP defaults via discovery/config; preserve paths, ownership and reauth exclusions (Tailscale, panel passphrase/CA, Steam Guard as applicable); never back up signing private key. Verify ASF/rclone permissions and pending cron/rc-local/custom/VPN inventory before scope expansion.
- SEC-B `task/SEC-B-network`: retain iptables-nft; idempotent owned DNS guard before ts-input acceptance, router-only DNS including routed/tailnet paths; scoped IPv4/IPv6 management protection independent of AdGuard lifecycle. Preserve Tailscale chains, transport, LAN rescue, subnet forwarding, Serve/web client, SSH password/key/TCP forwarding; no Funnel. Disable X11; prepare removal of direct tailnet root only after sudo/rescue verification. Narrow grants only compatibly (additive grants cannot override broad subnet access). Timed rollback, independent session, reconnect/reboot. No CR8806 firmware/firewall/Dropbear changes.
- SEC-C `task/SEC-C-systemd`: AdGuard/ASF drop-ins only; inspect effective units, exact writable paths and capabilities; selective NoNewPrivileges/PrivateTmp/ProtectSystem/kernel protections as compatible. Preserve users, config/filter/state writes, updater, backup/restore; leave panel/helper/monitor/backup/maintenance/Tailscale sandbox unchanged.
- SEC-D `task/SEC-D-auth-api`: bounded nonblocking login backoff, no permanent lockout/global DoS; account for shared proxy source; safely migrate legacy raw credential if present. Targeted proxy/origin/session/CSRF/HTTP bounds tests, fix demonstrated defects. Reject AdGuard redirects, trusted local credential endpoint; optional systemd credential where compatible, isolate missing credentials/API failure/invalid nonfinite metrics from core collector and queue. Bound ASF arrays/strings within existing limits; preserve HMAC/schema/sheets/schedules/UI/toggles.
- SEC-E `task/SEC-E-release-security`: early redacted scan all available refs/history and release archives; ignore rules and mandatory lightweight secret/required-file/package allowlist checks before signing. Verify trusted bootstrap, rollback, targeted dependency/OS CVEs. Preserve pinned checkout, scoped permissions, signature/fingerprint/checksum/version checks and manual release; routine full regression optional. Confirm exposure privately; no unilateral rotation, history rewrite or release deletion.

## Execution
Run A–E concurrently with isolated worktrees/subagents if supported; report limitations. Each owns its scope; A owns shared credential migration, D owns API/monitor, C owns service drop-ins, integrator owns shared installer/wiring. Each runs changed-path tests, syntax/diff checks; commit/push/verify SHA. Integrate all into `integration/security-hardening` once; resolve overlaps, freeze candidate, run one consolidated acceptance round. Fix on integration; rerun affected gates only. Reuse unchanged historical UAT. Recovery readiness precedes any later authorized network activation.

## Acceptance
| Gate | Evidence required |
|---|---|
| G01 | AES-256 Level 3, correct/wrong password, corruption, benchmark CPU/RSS/time/size on representative nonsecret data |
| G02 | Rotation interruption/reconciliation, verified remote recovery, password retention/manual pins |
| G03 | Legacy and clean-environment restore, bounded extraction, inventory/provenance, rollback |
| G04 | Credential modes/ownership, no secret exposure, portable config |
| G05 | Firewall precedence/idempotency, IPv4/v6, timed rollback |
| G06 | LAN/SSH/Tailscale access, direct DNS denial, router resolution/failover/recovery/reboot |
| G07 | ASF/AdGuard effective sandbox, IPC/farming, DNS/filter/config/update compatibility |
| G08 | Login backoff, migration, session/CSRF/proxy/origin/HTTP negative tests |
| G09 | Optional AdGuard failures do not block telemetry; ingest bounds and Hub compatibility |
| G10 | Redacted history/assets scan, package inventory, signature/checksum, bootstrap/rollback, CVE review |
| G11 | Shared installer integration, syntax, git diff --check |
| G12 | One unpublished release candidate package |

Record PASS/FAIL/BLOCKED/DEFERRED with evidence; device-only tests DEFERRED — DEVICE UAT, never infer PASS. No serious unresolved security finding may be silently waived. Report exact unverified scope. Live Apps Script compatibility/deployment sequencing and device tests remain separate authorization.

## Closeout
One report `docs/SECURITY-IMPLEMENTATION-REPORT.md`: base/dispatch, five candidate SHAs and integration SHA, progress, changes, gate evidence, findings/blockers, benchmark, device UAT, update/rollback, branch cleanup. Commit/push/verify; if report changes HEAD, verify docs-only diff from tested candidate. Verify all task changes retained (ancestry or equivalent mapping), then delete five task branches and fully integrated remediation branches/worktrees; no unrelated branches or uncommitted work. Owner authorized cleanup; retain unresolved branches with reason. Keep integration only, READY FOR MAIN MERGE or BLOCKED. Report once.

## Constraints
No unrelated refactor, new persistent daemon/timer, OTP/CAPTCHA/Vault/UFW/Fail2ban, scheduled rotation, automatic release, secret/real device identifiers in docs/logs/argv, history rewrite, router changes. Preserve existing UX and recovery. Ask only for serious blocker, data/access risk or scope/authority change. HOLD MERGE MAIN / NO RELEASE / NO DEPLOY.
