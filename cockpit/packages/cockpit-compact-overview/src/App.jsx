import React, { useCallback, useEffect, useState } from "react";
import { Alert } from "@patternfly/react-core";
import { hasCockpit } from "../../../shared/cockpitApi.js";
import { Tx3Page } from "../../../shared/components.jsx";
import SystemCard from "./SystemCard.jsx";
import CurrentMetrics from "./CurrentMetrics.jsx";

export default function App() {
  const [info, setInfo] = useState(null);
  const [motd, setMotd] = useState("");

  const load = useCallback(async () => {
    if (!hasCockpit()) return;
    try {
      const [hostOut, osOut, uptimeOut, failedOut, timeOut] = await Promise.all([
        window.cockpit.spawn(["/bin/hostname"], { err: "ignore" }),
        window.cockpit.spawn(["/bin/uname", "-sr"], { err: "ignore" }),
        window.cockpit.spawn(["/usr/bin/uptime", "-p"], { err: "ignore" }),
        window.cockpit.spawn(["/usr/bin/systemctl", "list-units", "--state=failed", "--no-legend", "--plain"], { err: "ignore" }),
        window.cockpit.spawn(["/bin/date", "+%Y-%m-%d %H:%M %Z"], { err: "ignore" }),
      ]);
      setInfo({
        hostname: (hostOut || "").trim() || null,
        os: (osOut || "").trim() || null,
        uptime: (uptimeOut || "").trim() || null,
        time: (timeOut || "").trim() || null,
        failed_units: typeof failedOut === "string"
          ? (failedOut.trim() ? failedOut.trim().split("\n").length : 0)
          : null,
      });
    } catch {
      // keep unavailable state
    }
    try {
      const m = await window.cockpit.file("/etc/motd").read();
      if (m && m.trim()) setMotd(m.trim());
    } catch {
      // ignore missing motd
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <Tx3Page title={info?.hostname || "Overview (Compact)"} subtitle="Compact host health, configuration & live metrics">
      <div style={{ maxWidth: "1200px", margin: "0 auto" }}>
        {motd ? (
          <Alert variant="info" isInline title="MOTD" style={{ marginBottom: "1rem" }}>
            <pre style={{ margin: 0, whiteSpace: "pre-wrap" }}>{motd}</pre>
          </Alert>
        ) : null}
        <CurrentMetrics />
        <SystemCard info={info} onRefresh={load} />
      </div>
    </Tx3Page>
  );
}
