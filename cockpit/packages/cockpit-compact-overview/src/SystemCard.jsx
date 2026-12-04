import React, { useState } from "react";
import {
  Button,
  Card,
  CardBody,
  CardHeader,
  CardTitle,
  DescriptionList,
  DescriptionListDescription,
  DescriptionListGroup,
  DescriptionListTerm,
  Flex,
  FlexItem,
  TextInput,
} from "@patternfly/react-core";
import { hasCockpit, jumpTo } from "../../../shared/cockpitApi.js";
import { ConfirmModal, StatusLabel } from "../../../shared/components.jsx";

export default function SystemCard({ info, onRefresh }) {
  const [powerAction, setPowerAction] = useState(null);
  const [hostModal, setHostModal] = useState(false);
  const [newHost, setNewHost] = useState(info?.hostname || "");
  const [busy, setBusy] = useState(false);

  const runPower = async () => {
    if (!powerAction || !hasCockpit()) return;
    setBusy(true);
    try {
      await window.cockpit.spawn(["/usr/bin/systemctl", powerAction], { superuser: "require" });
    } finally {
      setBusy(false);
      setPowerAction(null);
    }
  };

  const saveHostname = async () => {
    if (!newHost.trim() || !hasCockpit()) return;
    setBusy(true);
    try {
      await window.cockpit.spawn(["/usr/bin/hostnamectl", "set-hostname", newHost.trim()], {
        superuser: "require",
      });
      setHostModal(false);
      onRefresh();
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card isCompact style={{ marginBottom: "1rem" }}>
      <CardHeader
        actions={{
          actions: (
            <Flex spaceItems={{ default: "spaceItemsSm" }}>
              <FlexItem>
                <Button variant="secondary" size="sm" onClick={() => setPowerAction("reboot")}>
                  Reboot
                </Button>
              </FlexItem>
              <FlexItem>
                <Button variant="danger" size="sm" onClick={() => setPowerAction("poweroff")}>
                  Shutdown
                </Button>
              </FlexItem>
            </Flex>
          ),
        }}
      >
        <CardTitle>System</CardTitle>
      </CardHeader>
      <CardBody>
        <DescriptionList isHorizontal isCompact columnModifier={{ default: "2Col" }}>
          <DescriptionListGroup>
            <DescriptionListTerm>Health</DescriptionListTerm>
            <DescriptionListDescription>
              {info?.failed_units === null || info?.failed_units === undefined ? (
                <StatusLabel state="unsupported" text="Unavailable" />
              ) : (
                <StatusLabel
                  state={info.failed_units > 0 ? "failed" : "ok"}
                  text={info.failed_units > 0 ? `${info.failed_units} failed` : "Healthy"}
                />
              )}{" "}
              <Button variant="link" isInline size="sm" onClick={() => jumpTo("/system/services")}>
                Services
              </Button>
            </DescriptionListDescription>
          </DescriptionListGroup>
          <DescriptionListGroup>
            <DescriptionListTerm>System Time</DescriptionListTerm>
            <DescriptionListDescription>{info?.time || "—"}</DescriptionListDescription>
          </DescriptionListGroup>
          <DescriptionListGroup>
            <DescriptionListTerm>Hostname</DescriptionListTerm>
            <DescriptionListDescription>
              {info?.hostname || "—"}{" "}
              <Button variant="link" isInline size="sm" onClick={() => { setNewHost(info?.hostname || ""); setHostModal(true); }}>
                Edit
              </Button>
            </DescriptionListDescription>
          </DescriptionListGroup>
          <DescriptionListGroup>
            <DescriptionListTerm>OS / Kernel</DescriptionListTerm>
            <DescriptionListDescription>{info?.os || "—"}</DescriptionListDescription>
          </DescriptionListGroup>
          <DescriptionListGroup>
            <DescriptionListTerm>Uptime</DescriptionListTerm>
            <DescriptionListDescription>{info?.uptime || "—"}</DescriptionListDescription>
          </DescriptionListGroup>
          <DescriptionListGroup>
            <DescriptionListTerm>Accounts &amp; SSH</DescriptionListTerm>
            <DescriptionListDescription>
              <Button variant="link" isInline size="sm" onClick={() => jumpTo("/users")}>
                Manage Accounts &amp; SSH Keys
              </Button>
            </DescriptionListDescription>
          </DescriptionListGroup>
          <DescriptionListGroup>
            <DescriptionListTerm>Logs &amp; Terminal</DescriptionListTerm>
            <DescriptionListDescription>
              <Button variant="link" isInline size="sm" onClick={() => jumpTo("/system/logs")}>
                Logs
              </Button>{" "}
              ·{" "}
              <Button variant="link" isInline size="sm" onClick={() => jumpTo("/system/terminal")}>
                Terminal
              </Button>
            </DescriptionListDescription>
          </DescriptionListGroup>
        </DescriptionList>
      </CardBody>

      <ConfirmModal
        isOpen={Boolean(powerAction)}
        title={powerAction === "reboot" ? "Reboot System" : "Shutdown System"}
        body={`Are you sure you want to ${powerAction} this host?`}
        variant="danger"
        isBusy={busy}
        onConfirm={runPower}
        onClose={() => setPowerAction(null)}
      />

      <ConfirmModal
        isOpen={hostModal}
        title="Change Hostname"
        body={
          <TextInput
            aria-label="New hostname"
            value={newHost}
            onChange={(_e, val) => setNewHost(val)}
          />
        }
        confirmLabel="Save"
        isBusy={busy}
        onConfirm={saveHostname}
        onClose={() => setHostModal(false)}
      />
    </Card>
  );
}
