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
  Gallery,
  Switch,
} from "@patternfly/react-core";
import { Table, Tbody, Td, Th, Thead, Tr } from "@patternfly/react-table";
import { spawnJson, jumpTo } from "../../../shared/cockpitApi.js";
import { detectLanguage, createTranslator } from "../../../shared/i18n.js";
import { ConfirmModal, ErrorAlert, LoadingState, StatusLabel, Tx3Page } from "../../../shared/components.jsx";

const HELPER = ["/usr/bin/python3", "-B", "/usr/local/libexec/tx3-cockpit/tx3-cockpit-home.py"];

const DICT = {
  en: {
    title: "Home Server",
    subtitle: "ASF, AdGuard Home, CR8806 & Tailscale overview",
    refresh: "Refresh",
    services: "Cockpit Services",
    quickAccess: "Quick Access",
    asf: "ArchiSteamFarm",
    adguard: "AdGuard Home",
    cr8806: "CR8806 Router",
    tailscale: "Tailscale",
    protection: "DNS Protection",
    confirmProtection: "Change AdGuard DNS protection?",
    staleWarn: "Telemetry may be stale (older than 60s).",
    noGames: "No games currently farming.",
  },
  vi: {
    title: "Home Server",
    subtitle: "Tổng quan ASF, AdGuard Home, CR8806 & Tailscale",
    refresh: "Làm mới",
    services: "Dịch vụ Cockpit",
    quickAccess: "Truy cập nhanh",
    asf: "ArchiSteamFarm",
    adguard: "AdGuard Home",
    cr8806: "Router CR8806",
    tailscale: "Tailscale",
    protection: "Bảo vệ DNS",
    confirmProtection: "Thay đổi trạng thái bảo vệ AdGuard DNS?",
    staleWarn: "Dữ liệu có thể đã cũ (quá 60 giây).",
    noGames: "Hiện không có game nào đang farm.",
  },
};

export default function App() {
  const t = createTranslator(DICT, detectLanguage());
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [pendingProt, setPendingProt] = useState(null);
  const [busyProt, setBusyProt] = useState(false);

  const load = useCallback(async () => {
    setError("");
    try {
      const res = await spawnJson([...HELPER, "status"], { superuser: "try" });
      setData(res);
    } catch (err) {
      setError(err.message || "Failed to load Home Server status");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
    const timer = setInterval(load, 15000);
    return () => clearInterval(timer);
  }, [load]);

  const toggleProtection = async () => {
    if (pendingProt === null) return;
    setBusyProt(true);
    try {
      await spawnJson([...HELPER, "adguard-protection"], {
        superuser: "require",
        input: { enabled: pendingProt, confirm: true },
      });
      setPendingProt(null);
      await load();
    } catch (err) {
      setError(err.message || "Failed to update AdGuard protection");
    } finally {
      setBusyProt(false);
    }
  };

  const isStale = data?.collected_at
    ? Date.now() - Date.parse(data.collected_at) > 60000
    : false;

  const actions = (
    <Flex spaceItems={{ default: "spaceItemsSm" }}>
      <FlexItem>
        <Button variant="secondary" size="sm" onClick={() => jumpTo("/system/services")}>
          {t("services")}
        </Button>
      </FlexItem>
      <FlexItem>
        <Button variant="primary" size="sm" onClick={load}>
          {t("refresh")}
        </Button>
      </FlexItem>
    </Flex>
  );

  return (
    <Tx3Page title={t("title")} subtitle={t("subtitle")} actions={actions}>
      <ErrorAlert message={error} />
      {isStale ? (
        <Alert variant="warning" isInline title={t("staleWarn")} style={{ marginBottom: "1rem" }} />
      ) : null}
      {loading && !data ? (
        <LoadingState />
      ) : data ? (
        <>
          {data.quick_access?.length > 0 ? (
            <Card isCompact style={{ marginBottom: "1rem" }}>
              <CardHeader>
                <CardTitle>{t("quickAccess")}</CardTitle>
              </CardHeader>
              <CardBody>
                <Flex spaceItems={{ default: "spaceItemsSm" }}>
                  {data.quick_access.map((item) => (
                    <FlexItem key={item.id}>
                      <Button
                        component="a"
                        href={item.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        variant="secondary"
                        size="sm"
                      >
                        {item.label}
                      </Button>
                    </FlexItem>
                  ))}
                </Flex>
              </CardBody>
            </Card>
          ) : null}

          <Gallery hasGutter minWidths={{ default: "320px" }}>
            <Card>
              <CardHeader actions={{ actions: <StatusLabel state={data.asf?.state} /> }}>
                <CardTitle>{t("asf")}</CardTitle>
              </CardHeader>
              <CardBody>
                {data.asf?.error ? <Alert variant="warning" isInline title={data.asf.error} style={{ marginBottom: "0.75rem" }} /> : null}
                <DescriptionList isHorizontal isCompact>
                  <DescriptionListGroup>
                    <DescriptionListTerm>Service</DescriptionListTerm>
                    <DescriptionListDescription>{data.asf?.service || "—"}</DescriptionListDescription>
                  </DescriptionListGroup>
                  <DescriptionListGroup>
                    <DescriptionListTerm>Version</DescriptionListTerm>
                    <DescriptionListDescription>{data.asf?.version || "—"}</DescriptionListDescription>
                  </DescriptionListGroup>
                  <DescriptionListGroup>
                    <DescriptionListTerm>Cards Remaining</DescriptionListTerm>
                    <DescriptionListDescription>{data.asf?.remaining_cards ?? "—"}</DescriptionListDescription>
                  </DescriptionListGroup>
                  <DescriptionListGroup>
                    <DescriptionListTerm>ETA</DescriptionListTerm>
                    <DescriptionListDescription>{data.asf?.eta || "—"}</DescriptionListDescription>
                  </DescriptionListGroup>
                </DescriptionList>
                {data.asf?.active_games?.length > 0 ? (
                  <Table variant="compact" aria-label="ASF active games" style={{ marginTop: "0.75rem" }}>
                    <Thead>
                      <Tr>
                        <Th>Game</Th>
                        <Th>Cards</Th>
                      </Tr>
                    </Thead>
                    <Tbody>
                      {data.asf.active_games.map((g, i) => (
                        <Tr key={`${g.app_id}-${i}`}>
                          <Td>{g.name || g.app_id}</Td>
                          <Td>{g.cards_remaining ?? "—"}</Td>
                        </Tr>
                      ))}
                    </Tbody>
                  </Table>
                ) : (
                  <p style={{ marginTop: "0.75rem" }}>{t("noGames")}</p>
                )}
              </CardBody>
            </Card>

            <Card>
              <CardHeader actions={{ actions: <StatusLabel state={data.adguard?.state} /> }}>
                <CardTitle>{t("adguard")}</CardTitle>
              </CardHeader>
              <CardBody>
                {data.adguard?.error ? <Alert variant="warning" isInline title={data.adguard.error} style={{ marginBottom: "0.75rem" }} /> : null}
                <DescriptionList isHorizontal isCompact>
                  <DescriptionListGroup>
                    <DescriptionListTerm>Queries</DescriptionListTerm>
                    <DescriptionListDescription>{data.adguard?.queries ?? "—"}</DescriptionListDescription>
                  </DescriptionListGroup>
                  <DescriptionListGroup>
                    <DescriptionListTerm>Blocked</DescriptionListTerm>
                    <DescriptionListDescription>
                      {data.adguard?.blocked != null ? `${data.adguard.blocked} (${data.adguard.blocked_percent ?? 0}%)` : "—"}
                    </DescriptionListDescription>
                  </DescriptionListGroup>
                  <DescriptionListGroup>
                    <DescriptionListTerm>Latency</DescriptionListTerm>
                    <DescriptionListDescription>
                      {data.adguard?.latency_ms != null ? `${data.adguard.latency_ms} ms` : "—"}
                    </DescriptionListDescription>
                  </DescriptionListGroup>
                  <DescriptionListGroup>
                    <DescriptionListTerm>{t("protection")}</DescriptionListTerm>
                    <DescriptionListDescription>
                      <Switch
                        id="adguard-protection-switch"
                        aria-label={t("protection")}
                        isChecked={Boolean(data.adguard?.protection_enabled)}
                        isDisabled={!data.adguard?.api_ok}
                        onChange={(_ev, checked) => setPendingProt(checked)}
                      />
                    </DescriptionListDescription>
                  </DescriptionListGroup>
                </DescriptionList>
              </CardBody>
            </Card>

            <Card>
              <CardHeader actions={{ actions: <StatusLabel state={data.cr8806?.state} /> }}>
                <CardTitle>{t("cr8806")}</CardTitle>
              </CardHeader>
              <CardBody>
                <DescriptionList isHorizontal isCompact>
                  <DescriptionListGroup>
                    <DescriptionListTerm>Gateway</DescriptionListTerm>
                    <DescriptionListDescription>{data.cr8806?.host || "—"}</DescriptionListDescription>
                  </DescriptionListGroup>
                  <DescriptionListGroup>
                    <DescriptionListTerm>Latency</DescriptionListTerm>
                    <DescriptionListDescription>
                      {data.cr8806?.latency_ms != null ? `${data.cr8806.latency_ms} ms` : "—"}
                    </DescriptionListDescription>
                  </DescriptionListGroup>
                </DescriptionList>
              </CardBody>
            </Card>

            <Card>
              <CardHeader actions={{ actions: <StatusLabel state={data.tailscale?.state} /> }}>
                <CardTitle>{t("tailscale")}</CardTitle>
              </CardHeader>
              <CardBody>
                <DescriptionList isHorizontal isCompact>
                  <DescriptionListGroup>
                    <DescriptionListTerm>IP</DescriptionListTerm>
                    <DescriptionListDescription>{data.tailscale?.ip || "—"}</DescriptionListDescription>
                  </DescriptionListGroup>
                  <DescriptionListGroup>
                    <DescriptionListTerm>DNS</DescriptionListTerm>
                    <DescriptionListDescription>{data.tailscale?.dns_name || "—"}</DescriptionListDescription>
                  </DescriptionListGroup>
                  <DescriptionListGroup>
                    <DescriptionListTerm>Peers</DescriptionListTerm>
                    <DescriptionListDescription>
                      {data.tailscale ? `${data.tailscale.peers_online}/${data.tailscale.peers_total}` : "—"}
                    </DescriptionListDescription>
                  </DescriptionListGroup>
                </DescriptionList>
              </CardBody>
            </Card>
          </Gallery>
        </>
      ) : null}

      <ConfirmModal
        isOpen={pendingProt !== null}
        title={t("confirmProtection")}
        body={pendingProt ? "Enable AdGuard DNS filtering?" : "Disable AdGuard DNS filtering?"}
        isBusy={busyProt}
        onConfirm={toggleProtection}
        onClose={() => setPendingProt(null)}
      />
    </Tx3Page>
  );
}
