import React, { useCallback, useEffect, useRef, useState } from "react";
import { Button } from "@patternfly/react-core";
import { spawnJson } from "../../../shared/cockpitApi.js";
import {
  ConfirmModal,
  FeedbackDock,
  LoadingState,
  StatusBadge,
  V5Card,
  V5Header,
  V5Switch,
  V5Workspace,
  useFeedback,
} from "../../../shared/components.jsx";

const HELPER = ["/usr/bin/python3", "-B", "/usr/local/libexec/tx3-cockpit/tx3-cockpit-optimization.py"];

function displayState(item) {
  const optOn = typeof item.optimization_enabled === "boolean"
    ? item.optimization_enabled
    : item.state === "applied" || item.state === "unmanaged";

  if (item.radio) {
    if (item.state === "unsupported" || item.actual_radio === "unavailable") {
      return { badge: "unavailable", text: "Unavailable", on: false, locked: true };
    }
    if (item.state === "error") {
      return { badge: "error", text: "Error", on: false, locked: false };
    }
    const radioOff = item.actual_radio ? item.actual_radio === "off" : optOn;
    return {
      badge: radioOff ? "off" : "active",
      text: radioOff ? "Radio: Off" : "Radio: On",
      on: optOn,
      locked: item.state === "unmanaged" && !item.can_rollback,
    };
  }

  if (item.state === "applied") {
    return { badge: "active", text: "Active", on: true, locked: false };
  }
  if (item.state === "unmanaged") {
    return { badge: "active", text: "Active", on: true, locked: true };
  }
  if (item.state === "unsupported") {
    return { badge: "unavailable", text: "Unavailable", on: false, locked: true };
  }
  if (item.state === "error") {
    return { badge: "error", text: "Error", on: false, locked: false };
  }
  return { badge: "off", text: "Off", on: false, locked: false };
}

export default function App() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [pending, setPending] = useState(null);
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
      show(err.message || "Failed to load optimization status", "error");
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

  const runAction = async () => {
    if (!pending) return;
    setBusy(true);
    show(`${pending.label} change running…`, "running");
    try {
      await spawnJson([...HELPER, pending.action], {
        superuser: "require",
        input: { id: pending.id, confirm: true },
      });
      show(`${pending.label} updated`, "success");
      setPending(null);
      await load(false);
    } catch (err) {
      show(err.message || "Optimization action failed", "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <V5Workspace>
      <V5Header
        title="Optimization"
        actions={
          <Button variant="plain" size="sm" aria-label="Refresh" onClick={() => load(true)}>
            ⟳
          </Button>
        }
      />

      {loading && !data ? (
        <LoadingState />
      ) : data ? (
        <V5Card title="System optimization">
          <div className="tx3-scroll">
            <table className="tx3-table" aria-label="System optimization">
              <thead>
                <tr>
                  <th>Optimization</th>
                  <th>Status</th>
                  <th>Purpose</th>
                  <th>Enabled</th>
                </tr>
              </thead>
              <tbody>
                {(data.items || []).map((item) => {
                  const st = displayState(item);
                  return (
                    <tr key={item.id}>
                      <td>{item.label}</td>
                      <td>
                        <StatusBadge state={st.badge} text={st.text} />
                      </td>
                      <td>{item.purpose || "—"}</td>
                      <td>
                        <V5Switch
                          checked={st.on}
                          disabled={st.locked}
                          ariaLabel={`${item.label} optimization`}
                          title={
                            st.locked
                              ? "Previously configured manually; no verified restore point"
                              : `${item.label}: ${st.on ? "On" : "Off"}`
                          }
                          onChange={(next) =>
                            setPending({
                              id: item.id,
                              label: item.label,
                              radio: item.radio,
                              action: next ? "apply" : "rollback",
                            })
                          }
                        />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <div className="tx3-muted" style={{ paddingTop: "8px" }}>
            On = optimization enabled. Locked switches require a verified restore point.
          </div>
        </V5Card>
      ) : null}

      <ConfirmModal
        isOpen={Boolean(pending)}
        title={pending ? `${pending.action === "apply" ? "Enable" : "Restore"} ${pending.label}` : ""}
        body={
          pending?.radio
            ? "Wired Ethernet access guard must pass before disabling Wi-Fi."
            : `Apply ${pending?.action} for ${pending?.label}?`
        }
        variant="danger"
        isBusy={busy}
        onConfirm={runAction}
        onClose={() => setPending(null)}
      />
      <FeedbackDock dock={dock} onDismiss={dismiss} />
    </V5Workspace>
  );
}
