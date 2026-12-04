import React, { useCallback, useEffect, useState } from "react";
import { Button, Card, CardBody, CardHeader, CardTitle, Flex, FlexItem } from "@patternfly/react-core";
import { Table, Tbody, Td, Th, Thead, Tr } from "@patternfly/react-table";
import { spawnJson } from "../../../shared/cockpitApi.js";
import { detectLanguage, createTranslator } from "../../../shared/i18n.js";
import { ConfirmModal, ErrorAlert, LoadingState, StatusLabel, Tx3Page } from "../../../shared/components.jsx";

const HELPER = ["/usr/bin/python3", "-B", "/usr/local/libexec/tx3-cockpit/tx3-cockpit-optimization.py"];

const DICT = {
  en: {
    title: "System Optimization",
    subtitle: "Reversible TX3 tuning with provenance & safety guards",
    refresh: "Refresh",
    apply: "Apply",
    rollback: "Rollback",
  },
  vi: {
    title: "Tối ưu hệ thống",
    subtitle: "Tinh chỉnh TX3 có provenance & rollback an toàn",
    refresh: "Làm mới",
    apply: "Áp dụng",
    rollback: "Hoàn tác",
  },
};

export default function App() {
  const t = createTranslator(DICT, detectLanguage());
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [pending, setPending] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setError("");
    try {
      const res = await spawnJson([...HELPER, "status"], { superuser: "try" });
      setData(res);
    } catch (err) {
      setError(err.message || "Failed to load optimization status");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const runAction = async () => {
    if (!pending) return;
    setBusy(true);
    try {
      await spawnJson([...HELPER, pending.action], {
        superuser: "require",
        input: { id: pending.id, confirm: true },
      });
      setPending(null);
      await load();
    } catch (err) {
      setError(err.message || "Optimization action failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Tx3Page
      title={t("title")}
      subtitle={t("subtitle")}
      actions={<Button variant="primary" size="sm" onClick={load}>{t("refresh")}</Button>}
    >
      <ErrorAlert message={error} />
      {loading && !data ? (
        <LoadingState />
      ) : data ? (
        <Card isCompact>
          <CardHeader>
            <CardTitle>TX3 System Optimizations</CardTitle>
          </CardHeader>
          <CardBody>
            <Table variant="compact" aria-label="System optimizations">
              <Thead>
                <Tr>
                  <Th>Optimization</Th>
                  <Th>Status</Th>
                  <Th>Notes</Th>
                  <Th>Actions</Th>
                </Tr>
              </Thead>
              <Tbody>
                {(data.items || []).map((item) => (
                  <Tr key={item.id}>
                    <Td>{item.label}</Td>
                    <Td><StatusLabel state={item.state} /></Td>
                    <Td>{item.warning || "—"}</Td>
                    <Td>
                      <Flex spaceItems={{ default: "spaceItemsSm" }}>
                        <FlexItem>
                          <Button
                            variant="secondary"
                            size="sm"
                            isDisabled={!item.can_apply}
                            onClick={() => setPending({ id: item.id, action: "apply", label: item.label })}
                          >
                            {t("apply")}
                          </Button>
                        </FlexItem>
                        <FlexItem>
                          <Button
                            variant="link"
                            size="sm"
                            isDisabled={!item.can_rollback}
                            onClick={() => setPending({ id: item.id, action: "rollback", label: item.label })}
                          >
                            {t("rollback")}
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
      ) : null}

      <ConfirmModal
        isOpen={Boolean(pending)}
        title={pending ? `${pending.action === "apply" ? t("apply") : t("rollback")}: ${pending.label}` : ""}
        body={pending ? `Proceed with ${pending.action} for ${pending.id}?` : ""}
        isBusy={busy}
        onConfirm={runAction}
        onClose={() => setPending(null)}
      />
    </Tx3Page>
  );
}
