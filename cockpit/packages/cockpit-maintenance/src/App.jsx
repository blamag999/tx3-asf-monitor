import React, { useCallback, useEffect, useState } from "react";
import {
  Alert,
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
  Switch,
} from "@patternfly/react-core";
import { Table, Tbody, Td, Th, Thead, Tr } from "@patternfly/react-table";
import { spawnJson } from "../../../shared/cockpitApi.js";
import { detectLanguage, createTranslator } from "../../../shared/i18n.js";
import { ConfirmModal, ErrorAlert, LoadingState, StatusLabel, Tx3Page } from "../../../shared/components.jsx";

const HELPER = ["/usr/bin/python3", "-B", "/usr/local/libexec/tx3-cockpit/tx3-cockpit-maintenance.py"];

const DICT = {
  en: {
    title: "Maintenance & Updates",
    subtitle: "System hygiene, extension updates, rollback & CP migration",
    runMaint: "Run Maintenance",
    checkUpdates: "Check Updates",
    rollback: "Rollback Extensions",
  },
  vi: {
    title: "Bảo trì & Cập nhật",
    subtitle: "Bảo trì định kỳ, cập nhật extension, rollback & chuyển đổi CP",
    runMaint: "Chạy bảo trì",
    checkUpdates: "Kiểm tra cập nhật",
    rollback: "Rollback Extensions",
  },
};

export default function App() {
  const t = createTranslator(DICT, detectLanguage());
  const [data, setData] = useState(null);
  const [updateInfo, setUpdateInfo] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [confirmAction, setConfirmAction] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setError("");
    try {
      const res = await spawnJson([...HELPER, "status"], { superuser: "try" });
      setData(res);
    } catch (err) {
      setError(err.message || "Failed to load maintenance status");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const checkUpdates = async () => {
    setError("");
    try {
      const res = await spawnJson([...HELPER, "update-check"], { superuser: "try" });
      setUpdateInfo(res.update);
    } catch (err) {
      setError(err.message || "Update check failed");
    }
  };

  const runConfirmed = async () => {
    if (!confirmAction) return;
    setBusy(true);
    try {
      await spawnJson([...HELPER, confirmAction.cmd], {
        superuser: "require",
        input: { ...confirmAction.payload, confirm: true },
      });
      setConfirmAction(null);
      await load();
    } catch (err) {
      setError(err.message || "Action failed");
    } finally {
      setBusy(false);
    }
  };

  const actions = (
    <Flex spaceItems={{ default: "spaceItemsSm" }}>
      <FlexItem>
        <Button
          variant="primary"
          size="sm"
          onClick={() =>
            setConfirmAction({
              title: t("runMaint"),
              body: "Run TX3 maintenance job now?",
              cmd: "run",
              payload: {},
            })
          }
        >
          {t("runMaint")}
        </Button>
      </FlexItem>
      <FlexItem>
        <Button variant="secondary" size="sm" onClick={checkUpdates}>
          {t("checkUpdates")}
        </Button>
      </FlexItem>
      <FlexItem>
        <Button
          variant="danger"
          size="sm"
          onClick={() =>
            setConfirmAction({
              title: t("rollback"),
              body: "Rollback Cockpit extensions to previous snapshot?",
              cmd: "rollback",
              payload: {},
            })
          }
        >
          {t("rollback")}
        </Button>
      </FlexItem>
    </Flex>
  );

  const pkgs = Object.entries(data?.extensions?.packages || {});

  return (
    <Tx3Page title={t("title")} subtitle={t("subtitle")} actions={actions}>
      <ErrorAlert message={error} />
      {loading && !data ? (
        <LoadingState />
      ) : data ? (
        <>
          <Alert
            variant="info"
            isInline
            title="Parallel-run active: Legacy CP (tx3-panel) is preserved until Owner acceptance."
            style={{ marginBottom: "1rem" }}
          />
          <Card isCompact style={{ marginBottom: "1rem" }}>
            <CardHeader>
              <CardTitle>Maintenance &amp; Migration Status</CardTitle>
            </CardHeader>
            <CardBody>
              <DescriptionList isHorizontal isCompact>
                <DescriptionListGroup>
                  <DescriptionListTerm>Auto Maintenance Timer</DescriptionListTerm>
                  <DescriptionListDescription>
                    <Switch
                      id="maint-timer-switch"
                      aria-label="Auto Maintenance Timer"
                      isChecked={Boolean(data.maintenance?.timer_enabled)}
                      onChange={(_e, checked) =>
                        setConfirmAction({
                          title: "Update Maintenance Timer",
                          body: checked ? "Enable automatic maintenance timer?" : "Disable automatic maintenance timer?",
                          cmd: "schedule-set",
                          payload: { enabled: checked },
                        })
                      }
                    />
                  </DescriptionListDescription>
                </DescriptionListGroup>
                <DescriptionListGroup>
                  <DescriptionListTerm>Cockpit Socket</DescriptionListTerm>
                  <DescriptionListDescription><StatusLabel state={data.migration?.cockpit_socket} /></DescriptionListDescription>
                </DescriptionListGroup>
                <DescriptionListGroup>
                  <DescriptionListTerm>Legacy CP</DescriptionListTerm>
                  <DescriptionListDescription><StatusLabel state={data.migration?.legacy_cp} /></DescriptionListDescription>
                </DescriptionListGroup>
                {updateInfo ? (
                  <DescriptionListGroup>
                    <DescriptionListTerm>Release Check</DescriptionListTerm>
                    <DescriptionListDescription>
                      Installed: {updateInfo.installed} · Latest: {updateInfo.latest || "—"} ({updateInfo.check})
                    </DescriptionListDescription>
                  </DescriptionListGroup>
                ) : null}
              </DescriptionList>
            </CardBody>
          </Card>

          <Card isCompact>
            <CardHeader>
              <CardTitle>Installed Cockpit Extensions</CardTitle>
            </CardHeader>
            <CardBody>
              <Table variant="compact" aria-label="Installed extensions">
                <Thead>
                  <Tr>
                    <Th>Package</Th>
                    <Th>Status</Th>
                  </Tr>
                </Thead>
                <Tbody>
                  {pkgs.map(([name, info]) => (
                    <Tr key={name}>
                      <Td>{name}</Td>
                      <Td><StatusLabel state={info?.state || "applied"} /></Td>
                    </Tr>
                  ))}
                </Tbody>
              </Table>
            </CardBody>
          </Card>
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
    </Tx3Page>
  );
}
