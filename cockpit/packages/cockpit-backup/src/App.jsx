import React, { useCallback, useEffect, useRef, useState } from "react";
import { Button, FormSelect, FormSelectOption, TextInput } from "@patternfly/react-core";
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
  V5Workspace,
  useFeedback,
} from "../../../shared/components.jsx";

const HELPER = ["/usr/bin/python3", "-B", "/usr/local/libexec/tx3-cockpit/tx3-cockpit-backup.py"];

export default function App() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [archivesOpen, setArchivesOpen] = useState(false);
  const [confirmAction, setConfirmAction] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleteTier, setDeleteTier] = useState("local");
  const [schedModal, setSchedModal] = useState(false);
  const [calInput, setCalInput] = useState("*-*-01 03:00:00");
  const [remoteModal, setRemoteModal] = useState(null);
  const [encModal, setEncModal] = useState(null);
  const [encPass, setEncPass] = useState("");
  const [recModal, setRecModal] = useState(null);
  const [recPass, setRecPass] = useState("");
  const [recEnvText, setRecEnvText] = useState("");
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
      const res = await spawnJson([...HELPER, "status"], {
        superuser: "try",
        timeoutMs: 25000,
        signal: controller.signal,
      });
      setData(res);
      if (manual) show("Data refreshed", "success");
    } catch (err) {
      if (err?.name === "AbortError") return;
      show(err.message || "Failed to load backup status", "error");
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

  const runConfirmed = async () => {
    if (!confirmAction) return;
    setBusy(true);
    show(`${confirmAction.title} running…`, "running");
    try {
      await spawnJson([...HELPER, confirmAction.cmd], {
        superuser: "require",
        timeoutMs: confirmAction.cmd === "restore-stage" ? 130000 : 30000,
        input: { ...confirmAction.payload, confirm: true },
      });
      show(`${confirmAction.title} completed`, "success");
      setConfirmAction(null);
      await load(false);
    } catch (err) {
      show(err.message || "Operation failed", "error");
    } finally {
      setBusy(false);
    }
  };

  const runDelete = async () => {
    if (!deleteTarget) return;
    setBusy(true);
    show(`Deleting ${deleteTarget.name}…`, "running");
    try {
      await spawnJson([...HELPER, "archive-delete"], {
        superuser: "require",
        input: { name: deleteTarget.name, tier: deleteTier, confirm: true },
      });
      show(`Deleted ${deleteTarget.name} (${deleteTier})`, "success");
      setDeleteTarget(null);
      await load(false);
    } catch (err) {
      show(err.message || "Delete failed", "error");
    } finally {
      setBusy(false);
    }
  };

  const saveSchedule = async () => {
    setBusy(true);
    try {
      await spawnJson([...HELPER, "schedule-set"], {
        superuser: "require",
        input: { on_calendar: calInput, confirm: true },
      });
      show("Backup schedule saved", "success");
      setSchedModal(false);
      await load(false);
    } catch (err) {
      show(err.message || "Failed to save schedule", "error");
    } finally {
      setBusy(false);
    }
  };

  const saveRemote = async () => {
    if (!remoteModal?.name?.trim()) return;
    setBusy(true);
    try {
      await spawnJson([...HELPER, "rclone-save"], {
        superuser: "require",
        input: {
          name: remoteModal.name.trim(),
          type: remoteModal.type || "drive",
          root_folder_id: remoteModal.root_folder_id || "",
          token: remoteModal.token || "",
          confirm: true,
        },
      });
      show("Remote configuration saved", "success");
      setRemoteModal(null);
      await load(false);
    } catch (err) {
      show(err.message || "Failed to save remote", "error");
    } finally {
      setBusy(false);
    }
  };

  const runEncryptionAction = async () => {
    if (!encModal) return;
    setBusy(true);
    show(`${encModal.title}…`, "running");
    try {
      await spawnJson([...HELPER, encModal.cmd], {
        superuser: "require",
        input: encModal.needsPassword ? { password: encPass, confirm: true } : { confirm: true },
      });
      show(`${encModal.title} completed`, "success");
      setEncModal(null);
      setEncPass("");
      await load(false);
    } catch (err) {
      show(err.message || "Encryption update failed", "error");
    } finally {
      setBusy(false);
    }
  };

  const runRecoveryAction = async () => {
    if (!recModal) return;
    setBusy(true);
    show(`${recModal.title}…`, "running");
    try {
      const input =
        recModal.cmd === "recovery-import"
          ? { recovery_password: recPass, envelope: recEnvText, confirm: true }
          : { recovery_password: recPass, confirm: true };
      const res = await spawnJson([...HELPER, recModal.cmd], {
        superuser: "require",
        input,
      });
      if (recModal.cmd === "recovery-export" && res?.envelope) {
        const blob = new Blob([res.envelope], { type: "application/json" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = res.filename || "tx3-recovery-key.tx3key.json";
        a.click();
        URL.revokeObjectURL(url);
      }
      show(`${recModal.title} completed`, "success");
      setRecModal(null);
      setRecPass("");
      setRecEnvText("");
      await load(false);
    } catch (err) {
      show(err.message || "Recovery key operation failed", "error");
    } finally {
      setBusy(false);
    }
  };

  const lastArchive = data?.archives?.[0]?.name?.slice(4, 14) || "None";

  return (
    <V5Workspace>
      <V5Header
        title="Backup & Recovery"
        actions={
          <Button variant="plain" size="sm" aria-label="Refresh" onClick={() => load(true)}>
            ⟳
          </Button>
        }
      />

      {loading && !data ? (
        <LoadingState />
      ) : data ? (
        <>
          <V5Card title="Backup">
            <div className="tx3-three">
              <div>
                <small className="tx3-muted">Last backup</small>
                <div><strong>{lastArchive}</strong></div>
              </div>
              <div>
                <small className="tx3-muted">Local</small>
                <div><StatusBadge state="active" text={`${data.local_count ?? 0} archives`} /></div>
              </div>
              <div>
                <small className="tx3-muted">Cloud</small>
                <div>
                  <StatusBadge
                    state={data.cloud_remote ? "connected" : "unavailable"}
                    text={data.cloud_remote ? `${data.cloud_count ?? 0} · ${data.cloud_status}` : "Not configured"}
                  />
                </div>
              </div>
            </div>

            <div className="tx3-toolbar tx3-section">
              <Button
                variant="primary"
                size="sm"
                onClick={() =>
                  setConfirmAction({
                    title: "Backup",
                    body: "Create and sync an encrypted backup archive?",
                    cmd: "run",
                    payload: { mode: "backup" },
                  })
                }
              >
                Backup now
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() =>
                  setConfirmAction({
                    title: "Verify",
                    body: "Run cloud sync and archive integrity verification?",
                    cmd: "run",
                    payload: { mode: "check" },
                  })
                }
              >
                Verify
              </Button>
              <Button variant="secondary" size="sm" onClick={() => setArchivesOpen((v) => !v)}>
                {archivesOpen ? "Hide archives" : "Archives"}
              </Button>
            </div>

            {archivesOpen ? (
              <div className="tx3-scroll tx3-section">
                <table className="tx3-table" aria-label="Backup archives">
                  <thead>
                    <tr>
                      <th>Archive</th>
                      <th>Local</th>
                      <th>Cloud</th>
                      <th>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(data.archives || []).map((a) => (
                      <tr key={a.name}>
                        <td>
                          {a.name}{" "}
                          {a.baseline ? <span className="tx3-status state-on">● Baseline</span> : null}
                        </td>
                        <td>{a.local ? "✓" : "—"}</td>
                        <td>{a.cloud ? "✓" : "—"}</td>
                        <td>
                          <ActionMenu
                            items={[
                              {
                                label: "Stage restore…",
                                disabled: !a.local,
                                onClick: () =>
                                  setConfirmAction({
                                    title: "Stage restore",
                                    body: `Verify and stage ${a.name}?`,
                                    cmd: "restore-stage",
                                    payload: { name: a.name },
                                  }),
                              },
                              {
                                label: "Set baseline",
                                disabled: Boolean(a.baseline) || !a.local,
                                onClick: () =>
                                  setConfirmAction({
                                    title: "Set baseline",
                                    body: `Protect ${a.name} as baseline?`,
                                    cmd: "baseline-set",
                                    payload: { name: a.name },
                                  }),
                              },
                              {
                                label: "Delete…",
                                danger: true,
                                disabled: Boolean(a.baseline),
                                onClick: () => {
                                  setDeleteTier(a.local && a.cloud ? "both" : a.cloud ? "cloud" : "local");
                                  setDeleteTarget(a);
                                },
                              },
                            ]}
                          />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : null}
          </V5Card>

          <div className="tx3-grid tx3-two tx3-section">
            <V5Card title="Schedule">
              <V5KV label="Timer" value={<StatusBadge state={data.timer?.active} />} />
              <V5KV label="Next run" value={data.timer?.next || "—"} />
              <div className="tx3-section">
                <Button variant="secondary" size="sm" onClick={() => setSchedModal(true)}>
                  Edit schedule
                </Button>
              </div>
            </V5Card>

            <V5Card
              title="Cloud storage"
              extra={
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => setRemoteModal({ isNew: true, name: "", type: "drive", root_folder_id: "", token: "" })}
                >
                  New remote
                </Button>
              }
            >
              {(data.remotes || []).length ? (
                data.remotes.map((r) => (
                  <div key={r.name} className="tx3-kv" style={{ alignItems: "center" }}>
                    <div>
                      <strong>{r.name}</strong> <small className="tx3-muted">({r.type})</small>
                    </div>
                    <div className="tx3-toolbar">
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() =>
                          setRemoteModal({
                            isNew: false,
                            name: r.name,
                            type: r.type,
                            root_folder_id: r.root_folder_id || "",
                            token: "",
                          })
                        }
                      >
                        Configure
                      </Button>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() =>
                          setConfirmAction({
                            title: `Test ${r.name}`,
                            body: `Verify connectivity and permissions for ${r.name}?`,
                            cmd: "rclone-test",
                            payload: { name: r.name },
                          })
                        }
                      >
                        Test
                      </Button>
                      <ActionMenu
                        items={[
                          {
                            label: "Remove remote…",
                            danger: true,
                            onClick: () =>
                              setConfirmAction({
                                title: "Remove remote",
                                body: `Remove remote ${r.name}?`,
                                cmd: "rclone-delete",
                                payload: { name: r.name },
                              }),
                          },
                        ]}
                      />
                    </div>
                  </div>
                ))
              ) : (
                <p className="tx3-muted">No remote configured.</p>
              )}
            </V5Card>
          </div>

          <div className="tx3-grid tx3-two tx3-section">
            <V5Card title="Encryption & passwords">
              <V5KV
                label="Encryption"
                value={
                  <StatusBadge
                    state={data.encryption?.encryption_enabled ? "active" : "warning"}
                    text={data.encryption?.encryption_enabled ? "Enabled" : "Disabled"}
                  />
                }
              />
              <V5KV label="Active ID" value={data.encryption?.active_id ? `${data.encryption.active_id.slice(0, 8)}…` : "—"} />
              <V5KV label="Generations" value={data.encryption?.generation_count ?? 0} />
              <div className="tx3-toolbar tx3-section">
                {data.encryption?.encryption_enabled ? (
                  <>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => {
                        setEncPass("");
                        setEncModal({ title: "Rotate password", cmd: "password-rotate", needsPassword: true });
                      }}
                    >
                      Rotate password
                    </Button>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() =>
                        setEncModal({
                          title: "Disable encryption",
                          cmd: "encryption-disable",
                          needsPassword: false,
                          warning: "Future backups will be unencrypted. Existing encrypted archives remain protected.",
                        })
                      }
                    >
                      Disable
                    </Button>
                  </>
                ) : (
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={() => {
                      setEncPass("");
                      setEncModal({
                        title: "Enable encryption",
                        cmd: "encryption-enable",
                        needsPassword: true,
                        requiresPasswordIfNew: !data.encryption?.has_registry,
                      });
                    }}
                  >
                    Enable encryption
                  </Button>
                )}
              </div>
              {(data.encryption?.generations || []).length ? (
                <div className="tx3-scroll tx3-section">
                  <table className="tx3-table" aria-label="Password generations">
                    <thead>
                      <tr>
                        <th>ID</th>
                        <th>Refs</th>
                        <th>Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.encryption.generations.map((g) => (
                        <tr key={g.id}>
                          <td>{g.id.slice(0, 8)}… {g.active ? "(active)" : g.pinned ? "(pinned)" : ""}</td>
                          <td>{g.ref_count}</td>
                          <td>
                            <Button
                              variant="link"
                              size="sm"
                              isDisabled={!g.deletable}
                              onClick={() =>
                                setConfirmAction({
                                  title: "Delete password generation",
                                  body: `Delete unused generation ${g.id.slice(0, 8)}…?`,
                                  cmd: "password-delete",
                                  payload: { id: g.id },
                                })
                              }
                            >
                              {g.deletable ? "Delete" : g.reason || "Retained"}
                            </Button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : null}
            </V5Card>

            <V5Card title="Recovery key">
              <V5KV
                label="Cloud sync"
                value={
                  <StatusBadge
                    state={data.recovery_key?.synced ? "active" : "off"}
                    text={data.recovery_key?.synced ? "Synced (locked)" : "Locked"}
                  />
                }
              />
              <V5KV label="Last synced" value={data.recovery_key?.synced_at || "—"} />
              <div className="tx3-muted" style={{ marginTop: "6px" }}>
                {data.recovery_key?.note || "Recovery password required to export or sync; keep an offline copy."}
              </div>
              <div className="tx3-toolbar tx3-section">
                <Button
                  variant="secondary"
                  size="sm"
                  isDisabled={!data.encryption?.has_registry}
                  onClick={() => {
                    setRecPass("");
                    setRecModal({ title: "Export recovery key", cmd: "recovery-export" });
                  }}
                >
                  Export
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => {
                    setRecPass("");
                    setRecEnvText("");
                    setRecModal({ title: "Import recovery key", cmd: "recovery-import" });
                  }}
                >
                  Import
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  isDisabled={!data.encryption?.has_registry || !data.cloud_remote}
                  onClick={() => {
                    setRecPass("");
                    setRecModal({ title: "Sync recovery key", cmd: "recovery-sync" });
                  }}
                >
                  Sync cloud
                </Button>
              </div>
            </V5Card>
          </div>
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
        isOpen={Boolean(deleteTarget)}
        title="Delete archive"
        body={
          <>
            <p>{deleteTarget?.name}</p>
            <FormSelect value={deleteTier} onChange={(_e, val) => setDeleteTier(val)} aria-label="Delete tier">
              <FormSelectOption value="local" label="Local" />
              <FormSelectOption value="cloud" label="Cloud" />
              <FormSelectOption value="both" label="Both" />
            </FormSelect>
          </>
        }
        confirmLabel="Delete"
        variant="danger"
        isBusy={busy}
        onConfirm={runDelete}
        onClose={() => setDeleteTarget(null)}
      />

      <ConfirmModal
        isOpen={schedModal}
        title="Backup schedule"
        body={<TextInput aria-label="OnCalendar" value={calInput} onChange={(_e, v) => setCalInput(v)} />}
        confirmLabel="Save"
        isBusy={busy}
        onConfirm={saveSchedule}
        onClose={() => setSchedModal(false)}
      />

      <ConfirmModal
        isOpen={Boolean(remoteModal)}
        title={remoteModal?.isNew ? "Create remote" : "Configure remote"}
        body={
          remoteModal ? (
            <div style={{ display: "grid", gap: "10px" }}>
              <TextInput
                aria-label="Remote name"
                placeholder="Remote name"
                value={remoteModal.name}
                isDisabled={!remoteModal.isNew}
                onChange={(_e, v) => setRemoteModal((m) => ({ ...m, name: v }))}
              />
              <FormSelect
                aria-label="Type"
                value={remoteModal.type}
                onChange={(_e, v) => setRemoteModal((m) => ({ ...m, type: v }))}
              >
                <FormSelectOption value="drive" label="Google Drive" />
                <FormSelectOption value="crypt" label="Encrypted remote" />
              </FormSelect>
              <TextInput
                aria-label="Root folder ID"
                placeholder="Root folder ID (optional)"
                value={remoteModal.root_folder_id}
                onChange={(_e, v) => setRemoteModal((m) => ({ ...m, root_folder_id: v }))}
              />
              <TextInput
                aria-label="Rclone token JSON"
                type="password"
                placeholder="Token JSON (optional)"
                value={remoteModal.token}
                onChange={(_e, v) => setRemoteModal((m) => ({ ...m, token: v }))}
              />
            </div>
          ) : null
        }
        confirmLabel={remoteModal?.isNew ? "Create" : "Save"}
        isBusy={busy}
        onConfirm={saveRemote}
        onClose={() => setRemoteModal(null)}
      />

      <ConfirmModal
        isOpen={Boolean(encModal)}
        title={encModal?.title || ""}
        body={
          encModal ? (
            <div style={{ display: "grid", gap: "10px" }}>
              {encModal.warning ? <p>{encModal.warning}</p> : null}
              {encModal.needsPassword && (encModal.requiresPasswordIfNew !== false) ? (
                <TextInput
                  aria-label="Backup password"
                  type="password"
                  placeholder="Password (8-256 characters)"
                  value={encPass}
                  onChange={(_e, v) => setEncPass(v)}
                />
              ) : null}
            </div>
          ) : null
        }
        isBusy={busy}
        onConfirm={runEncryptionAction}
        onClose={() => setEncModal(null)}
      />

      <ConfirmModal
        isOpen={Boolean(recModal)}
        title={recModal?.title || ""}
        body={
          recModal ? (
            <div style={{ display: "grid", gap: "10px" }}>
              <TextInput
                aria-label="Recovery password"
                type="password"
                placeholder="Independent recovery password"
                value={recPass}
                onChange={(_e, v) => setRecPass(v)}
              />
              {recModal.cmd === "recovery-import" ? (
                <TextInput
                  aria-label="Recovery envelope JSON"
                  placeholder="Paste recovery-key.tx3key.json contents"
                  value={recEnvText}
                  onChange={(_e, v) => setRecEnvText(v)}
                />
              ) : null}
            </div>
          ) : null
        }
        isBusy={busy}
        onConfirm={runRecoveryAction}
        onClose={() => setRecModal(null)}
      />

      <FeedbackDock dock={dock} onDismiss={dismiss} />
    </V5Workspace>
  );
}
