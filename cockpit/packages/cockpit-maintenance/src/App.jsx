import React, { useCallback, useEffect, useRef, useState } from "react";
import { Button } from "@patternfly/react-core";
import { spawnJson } from "../../../shared/cockpitApi.js";
import {
  ActionMenu,
  ConfirmModal,
  FeedbackDock,
  LoadingState,
  StatusBadge,
  V5Card,
  V5Header,
  V5KV,
  V5Switch,
  V5Workspace,
  useFeedback,
} from "../../../shared/components.jsx";

const HELPER = ["/usr/bin/python3", "-B", "/usr/local/libexec/tx3-cockpit/tx3-cockpit-maintenance.py"];

export default function App() {
  const [data, setData] = useState(null);
  const [updateInfo, setUpdateInfo] = useState(null);
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [confirmAction, setConfirmAction] = useState(null);
  const [infoModal, setInfoModal] = useState(null);
  const [busy, setBusy] = useState(false);
  const { dock, show, dismiss } = useFeedback();
  const inFlightRef = useRef(false);
  const abortRef = useRef(null);

  const load = useCallback(async (manual = false) => {
    if (inFlightRef.current) return;
    inFlightRef.current = true;
    const controller = new AbortController();
    abortRef.current = controller;
    try {
      const [st, lg] = await Promise.all([
        spawnJson([...HELPER, "status"], { superuser: "try", timeoutMs: 20000, signal: controller.signal }),
        spawnJson([...HELPER, "logs"], { superuser: "try", timeoutMs: 20000, signal: controller.signal }),
      ]);
      setData(st);
      setLogs(lg?.logs || []);
      if (manual) show("Data refreshed", "success");
    } catch (err) {
      if (err?.name === "AbortError") return;
      show(err.message || "Failed to load maintenance status", "error");
    } finally {
      if (abortRef.current === controller) abortRef.current = null;
      inFlightRef.current = false;
      setLoading(false);
    }
  }, [show]);

  useEffect(() => {
    load(false);
    return () => abortRef.current?.abort();
  }, [load]);

  const checkUpdates = async () => {
    show("Checking extension updates…", "running");
    try {
      const res = await spawnJson([...HELPER, "update-check"], { superuser: "try" });
      setUpdateInfo(res);
      if (res.online_status === "offline") {
        show("Offline: unable to reach GitHub Releases", "warning");
      } else if (res.online_status === "error") {
        show(res.online_error || "Update check failed", "error");
      } else if (res.update_available && res.latest_release) {
        show(`Update available: ${res.latest_release.tag}`, "success");
      } else if (res.staged_updates?.length) {
        show("Signed update staged locally", "success");
      } else {
        show("Up to date", "success");
      }
    } catch (err) {
      show(err.message || "Update check failed", "error");
    }
  };

  const runConfirmed = async () => {
    if (!confirmAction) return;
    setBusy(true);
    show(`${confirmAction.title} running…`, "running");
    try {
      await spawnJson([...HELPER, confirmAction.cmd], {
        superuser: "require",
        timeoutMs: confirmAction.cmd === "update-apply" || confirmAction.cmd === "rollback" ? 130000 : 30000,
        input: { ...confirmAction.payload, confirm: true },
      });
      show(`${confirmAction.title} completed`, "success");
      setConfirmAction(null);
      await load(false);
    } catch (err) {
      show(err.message || "Action failed", "error");
    } finally {
      setBusy(false);
    }
  };

  const pkgs = Object.entries(data?.extensions?.packages || {});
  const staged = updateInfo?.staged_updates?.[0];
  const onlineRel = updateInfo?.update_available ? updateInfo?.latest_release : null;
  const lastRunRaw = data?.maintenance?.last_run;
  const lastRunText =
    lastRunRaw && typeof lastRunRaw === "object"
      ? `${lastRunRaw.ts || "—"}${lastRunRaw.status ? ` (${lastRunRaw.status})` : ""}`
      : lastRunRaw || "—";
  const maintEnabled = Boolean(data?.maintenance?.enabled ?? data?.maintenance?.timer_enabled);
  const nextRunText = data?.maintenance?.next_run || (maintEnabled ? "Scheduled" : "Disabled");

  return (
    <V5Workspace>
      <V5Header
        title="Maintenance"
        actions={
          <>
            <Button variant="plain" size="sm" aria-label="Refresh" onClick={() => load(true)}>
              ⟳
            </Button>
            <ActionMenu
              items={[
                {
                  label: "Rollback extensions…",
                  danger: true,
                  onClick: () =>
                    setConfirmAction({
                      title: "Rollback extensions",
                      body: "Restore the previous extension snapshot?",
                      cmd: "rollback",
                      payload: {},
                    }),
                },
                {
                  label: "Migration status",
                  onClick: () =>
                    setInfoModal({
                      title: "Migration",
                      body: "Legacy CP (tx3-panel) remains active. Production deployment is held.",
                    }),
                },
              ]}
            />
          </>
        }
      />

      {loading && !data ? (
        <LoadingState />
      ) : data ? (
        <>
          <div className="tx3-grid tx3-two">
            <V5Card title="System maintenance">
              <V5KV label="Last run" value={lastRunText} />
              <V5KV label="Next run" value={nextRunText} />
              <V5KV
                label="Automatic"
                value={
                  <V5Switch
                    checked={maintEnabled}
                    ariaLabel="Automatic maintenance"
                    onChange={(checked) =>
                      setConfirmAction({
                        title: "Maintenance schedule",
                        body: checked ? "Enable automatic maintenance timer?" : "Disable automatic maintenance timer?",
                        cmd: "schedule-set",
                        payload: { enabled: checked },
                      })
                    }
                  />
                }
              />
              <div className="tx3-section">
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() =>
                    setConfirmAction({
                      title: "Run maintenance",
                      body: "Run system checks and cleanup now?",
                      cmd: "run",
                      payload: {},
                    })
                  }
                >
                  Run maintenance
                </Button>
              </div>
            </V5Card>

            <V5Card title="Extension updates">
              <V5KV label="Installed" value={`${pkgs.length} extensions${data.extensions?.version ? ` · ${data.extensions.version}` : ""}`} />
              <V5KV
                label="Status"
                value={
                  onlineRel ? (
                    <StatusBadge state="update available" text={`Update ${onlineRel.tag}`} />
                  ) : staged ? (
                    <StatusBadge state="update available" text="Staged update" />
                  ) : updateInfo?.online_status === "offline" ? (
                    <StatusBadge state="warning" text="Offline" />
                  ) : updateInfo?.online_status === "error" ? (
                    <StatusBadge state="error" text="Check failed" />
                  ) : (
                    <StatusBadge state="ok" text="Up to date" />
                  )
                }
              />
              {onlineRel?.notes ? (
                <div className="tx3-muted" style={{ marginTop: "6px" }}>
                  {onlineRel.notes.slice(0, 180)}
                </div>
              ) : null}
              <div className="tx3-toolbar tx3-section">
                <Button variant="secondary" size="sm" onClick={checkUpdates}>
                  Check updates
                </Button>
                {onlineRel ? (
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={() =>
                      setConfirmAction({
                        title: "Install update",
                        body: `Download, verify signature, and install ${onlineRel.tag}?`,
                        cmd: "update-apply",
                        payload: { tag: onlineRel.tag, packages: "all" },
                      })
                    }
                  >
                    Install {onlineRel.tag}
                  </Button>
                ) : staged ? (
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={() =>
                      setConfirmAction({
                        title: "Install update",
                        body: `Install verified signed update ${staged.archive}?`,
                        cmd: "update-apply",
                        payload: { archive: staged.archive, packages: "all" },
                      })
                    }
                  >
                    Install update
                  </Button>
                ) : null}
              </div>
            </V5Card>
          </div>

          <section className="tx3-card tx3-section">
            <details>
              <summary style={{ cursor: "pointer", fontWeight: 600 }}>Installed extensions · {pkgs.length}</summary>
              <div className="tx3-scroll" style={{ marginTop: "10px" }}>
                <table className="tx3-table" aria-label="Installed extensions">
                  <thead>
                    <tr>
                      <th>Package</th>
                      <th>State</th>
                    </tr>
                  </thead>
                  <tbody>
                    {pkgs.map(([name, info]) => (
                      <tr key={name}>
                        <td>{name}</td>
                        <td><StatusBadge state={info?.state || "installed"} text="Installed" /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          </section>

          <section className="tx3-card tx3-section">
            <details>
              <summary style={{ cursor: "pointer", fontWeight: 600 }}>Activity log · {logs.length}</summary>
              <div style={{ marginTop: "10px" }}>
                {logs.length ? (
                  logs.map((l, i) => (
                    <div key={i} className="tx3-kv">
                      <span>{l.action || l.at || "task"}</span>
                      <span>{l.status || "ok"}</span>
                    </div>
                  ))
                ) : (
                  <small className="tx3-muted">No recent maintenance actions.</small>
                )}
              </div>
            </details>
          </section>
        </>
      ) : null}

      <ConfirmModal
        isOpen={Boolean(confirmAction)}
        title={confirmAction?.title || ""}
        body={confirmAction?.body || ""}
        isBusy={busy}
        onConfirm={runConfirmed}
        onClose={() => setConfirmAction(null)}
      />

      <ConfirmModal
        isOpen={Boolean(infoModal)}
        title={infoModal?.title || ""}
        body={<p>{infoModal?.body}</p>}
        confirmLabel="Close"
        onConfirm={() => setInfoModal(null)}
        onClose={() => setInfoModal(null)}
      />
      <FeedbackDock dock={dock} onDismiss={dismiss} />
    </V5Workspace>
  );
}
