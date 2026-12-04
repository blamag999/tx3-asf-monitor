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
  Label,
  TextInput,
} from "@patternfly/react-core";
import { Table, Tbody, Td, Th, Thead, Tr } from "@patternfly/react-table";
import { spawnJson } from "../../../shared/cockpitApi.js";
import { detectLanguage, createTranslator } from "../../../shared/i18n.js";
import { ConfirmModal, ErrorAlert, LoadingState, StatusLabel, Tx3Page } from "../../../shared/components.jsx";

const HELPER = ["/usr/bin/python3", "-B", "/usr/local/libexec/tx3-cockpit/tx3-cockpit-backup.py"];

const DICT = {
  en: {
    title: "Backup & Recovery",
    subtitle: "Encrypted local/cloud backups, baseline protection & Rclone",
    backupNow: "Backup",
    checkNow: "Check",
    refreshList: "List",
    archives: "Archives",
    rclone: "Rclone Remotes",
    schedule: "Schedule",
    baseline: "Baseline",
  },
  vi: {
    title: "Sao lưu & Phục hồi",
    subtitle: "Sao lưu mã hóa Local/Cloud, bảo vệ baseline & Rclone",
    backupNow: "Sao lưu",
    checkNow: "Kiểm tra",
    refreshList: "Danh sách",
    archives: "Danh sách bản sao lưu",
    rclone: "Rclone Remotes",
    schedule: "Lịch chạy",
    baseline: "Baseline",
  },
};

export default function App() {
  const t = createTranslator(DICT, detectLanguage());
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [confirmAction, setConfirmAction] = useState(null);
  const [busy, setBusy] = useState(false);
  const [calInput, setCalInput] = useState("*-*-01 03:00:00");

  const load = useCallback(async () => {
    setError("");
    try {
      const res = await spawnJson([...HELPER, "status"], { superuser: "try" });
      setData(res);
    } catch (err) {
      setError(err.message || "Failed to load backup status");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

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
      setError(err.message || "Operation failed");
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
              title: t("backupNow"),
              body: "Start encrypted local & cloud backup job?",
              cmd: "run",
              payload: { mode: "backup" },
            })
          }
        >
          {t("backupNow")}
        </Button>
      </FlexItem>
      <FlexItem>
        <Button
          variant="secondary"
          size="sm"
          onClick={() =>
            setConfirmAction({
              title: t("checkNow"),
              body: "Run cloud sync and archive integrity verification?",
              cmd: "run",
              payload: { mode: "check" },
            })
          }
        >
          {t("checkNow")}
        </Button>
      </FlexItem>
      <FlexItem>
        <Button variant="secondary" size="sm" onClick={load}>
          {t("refreshList")}
        </Button>
      </FlexItem>
    </Flex>
  );

  return (
    <Tx3Page title={t("title")} subtitle={t("subtitle")} actions={actions}>
      <ErrorAlert message={error} />
      {data?.job?.state === "running" ? (
        <Alert variant="info" isInline title={`Backup job running (${data.job.unit})`} style={{ marginBottom: "1rem" }} />
      ) : null}
      {loading && !data ? (
        <LoadingState />
      ) : data ? (
        <>
          <Card isCompact style={{ marginBottom: "1rem" }}>
            <CardHeader>
              <CardTitle>{t("schedule")} &amp; {t("baseline")}</CardTitle>
            </CardHeader>
            <CardBody>
              <DescriptionList isHorizontal isCompact>
                <DescriptionListGroup>
                  <DescriptionListTerm>Timer</DescriptionListTerm>
                  <DescriptionListDescription>
                    <StatusLabel state={data.timer?.active} /> {data.timer?.next || ""}
                  </DescriptionListDescription>
                </DescriptionListGroup>
                <DescriptionListGroup>
                  <DescriptionListTerm>Protected Baseline</DescriptionListTerm>
                  <DescriptionListDescription>
                    {data.baseline?.name || "None"}
                  </DescriptionListDescription>
                </DescriptionListGroup>
                <DescriptionListGroup>
                  <DescriptionListTerm>Update Schedule</DescriptionListTerm>
                  <DescriptionListDescription>
                    <Flex spaceItems={{ default: "spaceItemsSm" }}>
                      <FlexItem>
                        <TextInput
                          aria-label="OnCalendar expression"
                          value={calInput}
                          onChange={(_e, val) => setCalInput(val)}
                        />
                      </FlexItem>
                      <FlexItem>
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() =>
                            setConfirmAction({
                              title: "Update Backup Schedule",
                              body: `Set tx3-backup.timer OnCalendar=${calInput}?`,
                              cmd: "schedule-set",
                              payload: { on_calendar: calInput },
                            })
                          }
                        >
                          Save
                        </Button>
                      </FlexItem>
                    </Flex>
                  </DescriptionListDescription>
                </DescriptionListGroup>
              </DescriptionList>
            </CardBody>
          </Card>

          <Card isCompact style={{ marginBottom: "1rem" }}>
            <CardHeader>
              <CardTitle>{t("archives")} ({data.local_count ?? 0})</CardTitle>
            </CardHeader>
            <CardBody>
              <Table variant="compact" aria-label="Backup archives">
                <Thead>
                  <Tr>
                    <Th>Archive</Th>
                    <Th>Tier</Th>
                    <Th>Protection</Th>
                    <Th>Actions</Th>
                  </Tr>
                </Thead>
                <Tbody>
                  {(data.archives || []).map((a) => (
                    <Tr key={a.name}>
                      <Td>{a.name}</Td>
                      <Td>
                        {a.local ? <Label color="blue" isCompact>Local</Label> : null}{" "}
                        {a.cloud ? <Label color="green" isCompact>Cloud</Label> : null}
                      </Td>
                      <Td>
                        {a.baseline ? <Label color="gold" isCompact>Baseline</Label> : "—"}
                      </Td>
                      <Td>
                        <Flex spaceItems={{ default: "spaceItemsSm" }}>
                          {!a.baseline ? (
                            <FlexItem>
                              <Button
                                variant="secondary"
                                size="sm"
                                onClick={() =>
                                  setConfirmAction({
                                    title: "Set Protected Baseline",
                                    body: `Protect ${a.name} as baseline?`,
                                    cmd: "baseline-set",
                                    payload: { name: a.name },
                                  })
                                }
                              >
                                Set Baseline
                              </Button>
                            </FlexItem>
                          ) : null}
                          <FlexItem>
                            <Button
                              variant="danger"
                              size="sm"
                              isDisabled={Boolean(a.baseline)}
                              onClick={() =>
                                setConfirmAction({
                                  title: "Delete Archive",
                                  body: `Delete ${a.name} from local storage?`,
                                  cmd: "archive-delete",
                                  payload: { name: a.name, tier: "local" },
                                })
                              }
                            >
                              Delete
                            </Button>
                          </FlexItem>
                        </Flex>
                      </Td>
                    </Tr>
                  ))}
                </Tbody>
              </Table>
            </CardBody>
          </Card>

          <Card isCompact>
            <CardHeader>
              <CardTitle>{t("rclone")}</CardTitle>
            </CardHeader>
            <CardBody>
              <Table variant="compact" aria-label="Rclone remotes">
                <Thead>
                  <Tr>
                    <Th>Name</Th>
                    <Th>Type</Th>
                    <Th>Actions</Th>
                  </Tr>
                </Thead>
                <Tbody>
                  {(data.remotes || []).map((r) => (
                    <Tr key={r.name}>
                      <Td>{r.name}</Td>
                      <Td>{r.type}</Td>
                      <Td>
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() =>
                            setConfirmAction({
                              title: "Test Rclone Remote",
                              body: `Verify connectivity and permissions for ${r.name}?`,
                              cmd: "rclone-test",
                              payload: { name: r.name },
                            })
                          }
                        >
                          Test
                        </Button>
                      </Td>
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
