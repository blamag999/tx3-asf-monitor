import React, { useCallback, useEffect, useState } from "react";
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

  const load = useCallback(async (manual = false) => {
    try {
      const [st, lg] = await Promise.all([
        spawnJson([...HELPER, "status"], { superuser: "try" }),
        spawnJson([...HELPER, "logs"], { superuser: "try" }),
      ]);
      setData(st);
      setLogs(lg?.logs || []);
      if (manual) show("Data refreshed", "success");
    } catch (err) {
      show(err.message || "Failed to load maintenance status", "error");
    } finally {
      setLoading(false);
    }
  }, [show]);

  useEffect(() => {
    load(false);
  }, [load]);

  const checkUpdates = async () => {
    show("Checking extension updates…", "running");
    try {
      const res = await spawnJson([...HELPER, "update-check"], { superuser: "try" });
      setUpdateInfo(res);
      show(res.staged_updates?.length ? "Signed update staged" : "Up to date", "success");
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
              <V5KV label="Last run" value={data.maintenance?.last_run || "—"} />
              <V5KV label="Next run" value={data.maintenance?.timer_enabled ? "Scheduled" : "Disabled"} />
              <V5KV
                label="Automatic"
                value={
                  <V5Switch
                    checked={Boolean(data.maintenance?.timer_enabled)}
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
              <V5KV label="Installed" value={`${pkgs.length} extensions`} />
              <V5KV
                label="Status"
                value={
                  staged ? (
                    <StatusBadge state="update available" text="Update available" />
                  ) : (
                    <StatusBadge state="ok" text="Up to date" />
                  )
                }
              />
              <div className="tx3-toolbar tx3-section">
                <Button variant="secondary" size="sm" onClick={checkUpdates}>
                  Check updates
                </Button>
                {staged ? (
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
