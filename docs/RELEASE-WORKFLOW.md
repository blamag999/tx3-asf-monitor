# TX3 Suite Packaging & Release Workflow

This document defines the mandatory workflow for testing, packaging, signing, and releasing TX3 suite updates.

## 1. Local / VM Testing First
- **Run all targeted tests locally or on the VM before pushing or triggering a release** (e.g., `pytest recovery/tests/test_install_suite.py control-panel/tests/test_update.py control-panel/tests/test_admin.py`).
- **GitHub Actions is for packaging and releasing only**: `.github/workflows/tx3-panel-release.yml` must only package, sign, and publish the release artifact — do not rely on GitHub Actions as a test runner.

## 2. Target Host Prerequisites Check
- Before releasing or installing an update on a TX3 device, verify that all required system packages and runtime dependencies are present (or install them beforehand), including:
  - `python3-venv` / `python3.11-venv` (required by `backup/aes-install.sh` to create `/opt/tx3-backup-aes`).
  - Verification public key (`tx3-release.pub`) and `openssl` / `curl` / `systemd` utilities.

## 3. Release Steps
1. Update `control-panel/VERSION` to match the target release tag (e.g. `panel-v1.5.1`).
2. Run targeted installer, updater, rollback, and UI tests locally/on VM and confirm all pass.
3. Commit and push changes to `main`.
4. Create and push the release tag (e.g. `panel-v1.5.1`).
5. Trigger `.github/workflows/tx3-panel-release.yml` on `main` (`gh workflow run tx3-panel-release.yml --ref main`) to build, sign, and publish the release assets (`tx3-control-panel-*.tar.gz`, `.sig`, `.sha256`, `tx3-release.pub`).
6. Verify the published GitHub Release and its assets before deleting merged task/UI branches.
