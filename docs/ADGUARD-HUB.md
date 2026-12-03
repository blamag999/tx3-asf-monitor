# Optional AdGuard telemetry

Disabled by default. Deploy updated ingest Protocol.gs before enabling the collector. Deploy updated Hub.html and TX3Detail.gs in the existing Personal Hub Apps Script project.

On TX3, install the updated monitor collector through monitor/install.sh. Existing config is preserved. To enable, set adguard_enabled to true in /etc/tx3-asf-monitor/config.json (keep existing fields). Add a systemd drop-in with:

    [Service]
    LoadCredential=adguard-api:/etc/tx3-panel-adguard/adguard.json

Only add the drop-in if that credential file exists and /opt/tx3-panel/adguard.py is installed. Run systemctl daemon-reload. The existing timer collects the next sample. Set ADGUARD_ENABLED=true in Personal Hub Script Properties to show the independent card. No new timer, sheet, or upload.

Disable collection by setting adguard_enabled=false; remove the credential drop-in and daemon-reload if no longer needed. Hide the card independently by deleting ADGUARD_ENABLED or setting it to false. Keep the ingest protocol backward compatible. No query logs or client details are uploaded. Values are rolling statistics, not additive counters.

Deployment order: ingest, Hub, collector, opt-in. To roll back, disable collection first and allow pending telemetry to drain before reverting ingest.
