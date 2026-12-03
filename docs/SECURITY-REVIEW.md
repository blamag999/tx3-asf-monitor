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
