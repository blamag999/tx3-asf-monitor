# TX3 Cockpit 337 Extensions — Install, Trial & Rollback Guide

## 1. Trial Installation on TX3 (HOLD PRODUCTION DEPLOY)
Do NOT stop or remove `tx3-panel.service` (legacy CP) until Owner acceptance is complete.

```bash
git clone -b task/COCKPIT-EXTENSIONS-01 https://github.com/blamag999/tx3-asf-monitor.git /tmp/tx3-cockpit-src
cd /tmp/tx3-cockpit-src
sudo bash cockpit/install-extensions.sh --scope system --packages all --verify
```

Access Cockpit at `https://<tx3-ip>:9090` and verify the 5 new menu items:
- **Overview (Compact)** (`tx3-compact-overview`)
- **Home Server** (`tx3-home-server`)
- **Backup & Recovery** (`tx3-backup`)
- **System Optimization** (`tx3-optimization`)
- **Maintenance & Updates** (`tx3-maintenance`)

## 2. Independent Uninstall / Rollback
```bash
# Rollback to previous extension snapshot:
sudo bash /usr/local/libexec/tx3-cockpit/install-extensions.sh --rollback

# Or uninstall a single extension:
sudo bash /usr/local/libexec/tx3-cockpit/install-extensions.sh --scope system --packages cockpit-home-server --uninstall
```
