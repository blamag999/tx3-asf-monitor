# TX3 centralized update policy

Owner-approved rule: routine updates to project-managed TX3 modules must be installable from Control Panel, using signed releases, preserving configuration and existing service state. SSH is reserved for bootstrap, rescue and exceptional diagnostics. Never require routine SSH migration. Package module payloads inside the signed control-panel archive for compatibility with installed updaters. Each changed module needs an explicit installer and rollback strategy; do not reinstall unrelated services. Release and regression tests are manual opt-in only.

For v1.4.5 deploy the three Apps Script files first, then install the signed update in Control Panel and enable AdGuard telemetry under Services. Set ADGUARD_ENABLED=true in Personal Hub. Disable independently via Services and Script Properties. No new timer.
