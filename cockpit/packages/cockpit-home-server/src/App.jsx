import React, { useCallback, useEffect, useRef, useState } from "react";
import { Button } from "@patternfly/react-core";
import { isPageVisible, jumpTo, onVisibilityChange, spawnJson } from "../../../shared/cockpitApi.js";
import {
  ActionMenu,
  ConfirmModal,
  FeedbackDock,
  LoadingState,
  StatusBadge,
  V5Header,
  V5Switch,
  V5Workspace,
  useFeedback,
} from "../../../shared/components.jsx";

const HELPER = ["/usr/bin/python3", "-B", "/usr/local/libexec/tx3-cockpit/tx3-cockpit-home.py"];

export default function App() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [pendingProt, setPendingProt] = useState(null);
  const [busyProt, setBusyProt] = useState(false);
  const { dock, show, dismiss } = useFeedback();
  const inFlightRef = useRef(false);
  const abortRef = useRef(null);
  const timerRef = useRef(null);
  const mountedRef = useRef(true);

  const clearPollTimer = useCallback(() => {
    if (timerRef.current !== null) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  const load = useCallback(async (manual = false) => {
    if (!manual && !isPageVisible()) return;
    if (inFlightRef.current) return;
    clearPollTimer();
    inFlightRef.current = true;
    const controller = new AbortController();
    abortRef.current = controller;
    try {
      const res = await spawnJson([...HELPER, "status"], {
        superuser: "try",
        timeoutMs: 20000,
        signal: controller.signal,
      });
      if (!mountedRef.current) return;
      setData(res);
      if (manual) show("Data refreshed", "success");
    } catch (err) {
      if (err?.name === "AbortError" || !mountedRef.current) return;
      show(err.message || "Failed to load Home Server status", "error");
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
      }
      inFlightRef.current = false;
      if (mountedRef.current) {
        setLoading(false);
        if (isPageVisible()) {
          clearPollTimer();
          timerRef.current = setTimeout(() => load(false), 15000);
        }
      }
    }
  }, [clearPollTimer, show]);

  useEffect(() => {
    mountedRef.current = true;
    if (isPageVisible()) {
      load(false);
    }
    const offVis = onVisibilityChange(() => {
      if (isPageVisible()) {
        load(false);
      } else {
        clearPollTimer();
        abortRef.current?.abort();
      }
    });
    return () => {
      mountedRef.current = false;
      offVis();
      clearPollTimer();
      abortRef.current?.abort();
    };
  }, [clearPollTimer, load]);

  const toggleProtection = async () => {
    if (pendingProt === null) return;
    setBusyProt(true);
    try {
      await spawnJson([...HELPER, "adguard-protection"], {
        superuser: "require",
        input: { enabled: pendingProt, confirm: true },
      });
      show(`DNS protection ${pendingProt ? "enabled" : "disabled"}`, "success");
      setPendingProt(null);
      await load(false);
    } catch (err) {
      show(err.message || "Failed to update AdGuard protection", "error");
    } finally {
      setBusyProt(false);
    }
  };

  const legacyLink = data?.quick_access?.find((q) => q.id === "legacy-cp")?.url;
  const firstGame = data?.asf?.active_games?.[0];

  return (
    <V5Workspace>
      <V5Header
        title="Home Server"
        actions={
          <>
            <Button variant="plain" size="sm" aria-label="Refresh" onClick={() => load(true)}>
              ⟳
            </Button>
            <ActionMenu
              items={[
                { label: "Cockpit Services", onClick: () => jumpTo("/system/services") },
                ...(legacyLink ? [{ label: "Legacy CP", onClick: () => window.open(legacyLink, "_blank", "noopener,noreferrer") }] : []),
              ]}
            />
          </>
        }
      />

      {loading && !data ? (
        <LoadingState />
      ) : data ? (
        <div className="tx3-grid tx3-two tx3-service-grid">
          <section className="tx3-card">
            <div className="tx3-service-head">
              <h2>ArchiSteamFarm</h2>
              <div className="tx3-service-actions">
                <StatusBadge state={data.asf?.state} text={data.asf?.state === "ok" ? "Active" : data.asf?.state} />
              </div>
            </div>
            <div className="tx3-service-metrics">
              <div className="tx3-service-metric">
                <div className="tx3-metric-label">Cards remaining</div>
                <div className="tx3-metric-number">{data.asf?.remaining_cards ?? "—"}</div>
              </div>
              <div className="tx3-service-metric">
                <div className="tx3-metric-label">ETA</div>
                <div className="tx3-metric-number">{data.asf?.eta || "—"}</div>
              </div>
            </div>
            <div className="tx3-service-detail-area">
              <div className="tx3-service-detail">
                <span>Now farming</span>
                <strong>{firstGame ? `${firstGame.name || firstGame.app_id}${firstGame.cards_remaining != null ? ` · ${firstGame.cards_remaining} cards` : ""}` : "None"}</strong>
              </div>
              <div className="tx3-service-detail">
                <span>Version</span>
                <strong>{data.asf?.version || "—"}</strong>
              </div>
              {data.asf?.web_url ? (
                <div className="tx3-service-detail">
                  <span>Management</span>
                  <strong>
                    <Button
                      component="a"
                      href={data.asf.web_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      variant="secondary"
                      size="sm"
                    >
                      Open ASF
                    </Button>
                  </strong>
                </div>
              ) : null}
            </div>
          </section>

          <section className="tx3-card">
            <div className="tx3-service-head">
              <h2>AdGuard Home</h2>
              <div className="tx3-service-actions">
                <StatusBadge state={data.adguard?.state} text={data.adguard?.state === "ok" ? "Active" : data.adguard?.state} />
              </div>
            </div>
            <div className="tx3-service-metrics">
              <div className="tx3-service-metric">
                <div className="tx3-metric-label">DNS queries</div>
                <div className="tx3-metric-number">{data.adguard?.queries != null ? data.adguard.queries.toLocaleString() : "—"}</div>
              </div>
              <div className="tx3-service-metric">
                <div className="tx3-metric-label">Blocked</div>
                <div className="tx3-metric-number">{data.adguard?.blocked_percent != null ? `${data.adguard.blocked_percent}%` : "—"}</div>
                {data.adguard?.blocked != null ? <div className="tx3-metric-sub">{data.adguard.blocked.toLocaleString()} queries</div> : null}
              </div>
            </div>
            <div className="tx3-service-detail-area">
              <div className="tx3-service-detail">
                <span>Latency</span>
                <strong>{data.adguard?.latency_ms != null ? `${data.adguard.latency_ms} ms` : "—"}</strong>
              </div>
              <div className="tx3-service-detail">
                <span>DNS protection</span>
                <strong>
                  <V5Switch
                    checked={Boolean(data.adguard?.protection_enabled)}
                    disabled={!data.adguard?.api_ok}
                    ariaLabel="DNS protection"
                    onChange={(val) => setPendingProt(val)}
                  />
                </strong>
              </div>
              {data.adguard?.web_url ? (
                <div className="tx3-service-detail">
                  <span>Management</span>
                  <strong>
                    <Button
                      component="a"
                      href={data.adguard.web_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      variant="secondary"
                      size="sm"
                    >
                      Open AdGuard
                    </Button>
                  </strong>
                </div>
              ) : null}
            </div>
          </section>

          <section className="tx3-card">
            <div className="tx3-service-head">
              <h2>CR8806 Router</h2>
              <div className="tx3-service-actions">
                <StatusBadge state={data.cr8806?.state} text={data.cr8806?.state === "online" ? "Online" : data.cr8806?.state} />
              </div>
            </div>
            <div className="tx3-service-metrics">
              <div className="tx3-service-metric">
                <div className="tx3-metric-label">Router latency</div>
                <div className="tx3-metric-number">
                  {data.cr8806?.latency_ms != null ? (
                    <>
                      {data.cr8806.latency_ms} <span className="tx3-metric-unit">ms</span>
                    </>
                  ) : "—"}
                </div>
              </div>
              <div className="tx3-service-metric">
                <div className="tx3-metric-label">Gateway</div>
                <div className="tx3-metric-number tx3-metric-address">{data.cr8806?.host || "—"}</div>
              </div>
            </div>
            <div className="tx3-service-detail-area">
              <div className="tx3-service-detail">
                <span>Management</span>
                <strong>
                  {data.cr8806?.web_url ? (
                    <Button
                      component="a"
                      href={data.cr8806.web_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      variant="secondary"
                      size="sm"
                    >
                      Open router
                    </Button>
                  ) : "—"}
                </strong>
              </div>
            </div>
          </section>

          <section className="tx3-card">
            <div className="tx3-service-head">
              <h2>Tailscale</h2>
              <div className="tx3-service-actions">
                <StatusBadge state={data.tailscale?.state} text={data.tailscale?.state === "online" ? "Online" : data.tailscale?.state} />
              </div>
            </div>
            <div className="tx3-service-metrics">
              <div className="tx3-service-metric">
                <div className="tx3-metric-label">Connected peers</div>
                <div className="tx3-metric-number">
                  {data.tailscale ? (
                    <>
                      {data.tailscale.peers_online}
                      <span className="tx3-metric-unit"> / {data.tailscale.peers_total}</span>
                    </>
                  ) : "—"}
                </div>
              </div>
              <div className="tx3-service-metric">
                <div className="tx3-metric-label">IP address</div>
                <div className="tx3-metric-number tx3-metric-address">{data.tailscale?.ip || "—"}</div>
              </div>
            </div>
            <div className="tx3-service-detail-area">
              <div className="tx3-service-detail">
                <span>DNS</span>
                <strong>{data.tailscale?.dns_name || "—"}</strong>
              </div>
              <div className="tx3-service-detail">
                <span>Management</span>
                <strong>
                  <Button
                    component="a"
                    href={data.tailscale?.admin_url || "https://login.tailscale.com/admin/machines"}
                    target="_blank"
                    rel="noopener noreferrer"
                    variant="secondary"
                    size="sm"
                  >
                    Admin
                  </Button>
                </strong>
              </div>
            </div>
          </section>
        </div>
      ) : null}

      <ConfirmModal
        isOpen={pendingProt !== null}
        title="DNS protection"
        body={pendingProt ? "Enable AdGuard DNS protection?" : "Disable AdGuard DNS protection?"}
        isBusy={busyProt}
        onConfirm={toggleProtection}
        onClose={() => setPendingProt(null)}
      />
      <FeedbackDock dock={dock} onDismiss={dismiss} />
    </V5Workspace>
  );
}
