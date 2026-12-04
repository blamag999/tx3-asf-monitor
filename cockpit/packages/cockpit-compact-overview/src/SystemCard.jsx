import React, { useState } from "react";
import { Button, TextInput } from "@patternfly/react-core";
import { hasCockpit, jumpTo } from "../../../shared/cockpitApi.js";
import { ConfirmModal, StatusBadge, V5Card, V5KV } from "../../../shared/components.jsx";

export default function SystemCard({ info, onRefresh, showFeedback }) {
  const [hostModal, setHostModal] = useState(false);
  const [newHost, setNewHost] = useState(info?.hostname || "");
  const [busy, setBusy] = useState(false);

  const saveHostname = async () => {
    if (!newHost.trim() || !hasCockpit()) return;
    setBusy(true);
    try {
      await window.cockpit.spawn(["/usr/bin/hostnamectl", "set-hostname", newHost.trim()], {
        superuser: "require",
      });
      setHostModal(false);
      showFeedback?.("Hostname saved", "success");
      onRefresh();
    } catch (err) {
      showFeedback?.(err?.message || "Failed to save hostname", "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="tx3-section">
      <V5Card title="System">
        <div className="tx3-three">
          <div>
            <h3>Health</h3>
            {info?.failed_units === null || info?.failed_units === undefined ? (
              <StatusBadge state="unavailable" text="Unavailable" />
            ) : (
              <StatusBadge
                state={info.failed_units > 0 ? "failed" : "healthy"}
                text={info.failed_units > 0 ? `${info.failed_units} failed` : "Healthy"}
              />
            )}
            <V5KV label="Services" value={<Button variant="link" isInline size="sm" onClick={() => jumpTo("/system/services")}>View services</Button>} />
            <V5KV label="Logs" value={<Button variant="link" isInline size="sm" onClick={() => jumpTo("/system/logs")}>View logs</Button>} />
          </div>

          <div>
            <h3>Information</h3>
            <V5KV label="Uptime" value={info?.uptime || "—"} />
            <V5KV label="Kernel" value={info?.os || "—"} />
            <V5KV label="Terminal" value={<Button variant="link" isInline size="sm" onClick={() => jumpTo("/system/terminal")}>Open terminal</Button>} />
          </div>

          <div>
            <h3>Configuration</h3>
            <V5KV
              label="Hostname"
              value={
                <>
                  {info?.hostname || "—"}{" "}
                  <Button variant="link" isInline size="sm" onClick={() => { setNewHost(info?.hostname || ""); setHostModal(true); }}>
                    Edit
                  </Button>
                </>
              }
            />
            <V5KV label="System time" value={info?.time || "—"} />
            <V5KV label="SSH keys" value={<Button variant="link" isInline size="sm" onClick={() => jumpTo("/users")}>Accounts &amp; SSH</Button>} />
          </div>
        </div>
      </V5Card>

      <ConfirmModal
        isOpen={hostModal}
        title="Hostname"
        body={
          <TextInput
            aria-label="Host name"
            value={newHost}
            onChange={(_e, val) => setNewHost(val)}
          />
        }
        confirmLabel="Save"
        isBusy={busy}
        onConfirm={saveHostname}
        onClose={() => setHostModal(false)}
      />
    </div>
  );
}
