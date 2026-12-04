import React, { useCallback, useEffect, useRef, useState } from "react";
import { Alert } from "@patternfly/react-core";
import { hasCockpit, readFileOnce, spawnText } from "../../../shared/cockpitApi.js";
import { ActionMenu, ConfirmModal, FeedbackDock, V5Header, V5Workspace, useFeedback } from "../../../shared/components.jsx";
import CurrentMetrics from "./CurrentMetrics.jsx";
import SystemCard from "./SystemCard.jsx";

export default function App() {
  const [info, setInfo] = useState(null);
  const [motd, setMotd] = useState("");
  const [powerAction, setPowerAction] = useState(null);
  const [busy, setBusy] = useState(false);
  const { dock, show, dismiss } = useFeedback();
  const inFlightRef = useRef(false);
  const abortRef = useRef(null);

  const load = useCallback(async () => {
    if (!hasCockpit() || inFlightRef.current) return;
    inFlightRef.current = true;
    const controller = new AbortController();
    abortRef.current = controller;
    const opts = { err: "ignore", timeoutMs: 10000, signal: controller.signal };
    try {
      const [hostOut, osOut, uptimeOut, failedOut, timeOut, ipOut] = await Promise.all([
        spawnText(["/bin/hostname"], opts),
        spawnText(["/bin/uname", "-sr"], opts),
        spawnText(["/usr/bin/uptime", "-p"], opts),
        spawnText(["/usr/bin/systemctl", "list-units", "--state=failed", "--no-legend", "--plain"], opts),
        spawnText(["/bin/date", "+%Y-%m-%d %H:%M %Z"], opts),
        spawnText(["/bin/hostname", "-I"], opts),
      ]);
      const lanIp = (ipOut || "").trim().split(/\s+/).find((ip) => ip && !ip.startsWith("100.") && !ip.includes(":")) || null;
      setInfo({
        hostname: (hostOut || "").trim() || null,
        os: (osOut || "").trim() || null,
        uptime: (uptimeOut || "").trim() || null,
        time: (timeOut || "").trim() || null,
        lanIp,
        failed_units: typeof failedOut === "string"
          ? (failedOut.trim() ? failedOut.trim().split("\n").length : 0)
          : null,
      });
    } catch {
      // keep unavailable state
    }
    try {
      const m = await readFileOnce("/etc/motd", { signal: controller.signal });
      if (m && m.trim()) setMotd(m.trim());
    } catch {
      // ignore missing motd
    } finally {
      if (abortRef.current === controller) abortRef.current = null;
      inFlightRef.current = false;
    }
  }, []);

  useEffect(() => {
    load();
    return () => abortRef.current?.abort();
  }, [load]);

  const runPower = async () => {
    if (!powerAction || !hasCockpit()) return;
    setBusy(true);
    try {
      await window.cockpit.spawn(["/usr/bin/systemctl", powerAction], { superuser: "require" });
      show(`${powerAction} initiated`, "success");
    } catch (err) {
      show(err?.message || `${powerAction} failed`, "error");
    } finally {
      setBusy(false);
      setPowerAction(null);
    }
  };

  return (
    <V5Workspace>
      <V5Header
        title={info?.hostname || "Dashboard"}
        meta={info?.os}
        actions={
          <ActionMenu
            items={[
              { label: "Refresh", onClick: () => { load(); show("Data refreshed", "success"); } },
              { label: "Reboot…", onClick: () => setPowerAction("reboot") },
              { label: "Shutdown…", danger: true, onClick: () => setPowerAction("poweroff") },
            ]}
          />
        }
      />

      {motd ? (
        <Alert variant="info" isInline title="MOTD" style={{ marginBottom: "14px" }}>
          <pre style={{ margin: 0, whiteSpace: "pre-wrap" }}>{motd}</pre>
        </Alert>
      ) : null}

      <CurrentMetrics lanIp={info?.lanIp} />
      <SystemCard info={info} onRefresh={load} showFeedback={show} />

      <ConfirmModal
        isOpen={Boolean(powerAction)}
        title={powerAction === "reboot" ? "Reboot system" : "Shutdown system"}
        body={`Are you sure you want to ${powerAction} this host?`}
        variant="danger"
        isBusy={busy}
        onConfirm={runPower}
        onClose={() => setPowerAction(null)}
      />
      <FeedbackDock dock={dock} onDismiss={dismiss} />
    </V5Workspace>
  );
}
