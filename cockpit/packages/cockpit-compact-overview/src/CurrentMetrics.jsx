import React, { useEffect, useRef, useState } from "react";
import { Button } from "@patternfly/react-core";
import { hasCockpit, isPageVisible, jumpTo, onVisibilityChange, readFileOnce } from "../../../shared/cockpitApi.js";
import { StatusBadge, V5Card, V5KV, V5MetricBar } from "../../../shared/components.jsx";

const INTERVAL = 5000;

const CURRENT_METRICS = [
  { name: "cpu.basic.user", derive: "rate" },
  { name: "cpu.basic.system", derive: "rate" },
  { name: "cpu.basic.nice", derive: "rate" },
  { name: "memory.used" },
  { name: "memory.swap-used" },
  { name: "disk.all.read", units: "bytes", derive: "rate" },
  { name: "disk.all.written", units: "bytes", derive: "rate" },
  { name: "network.interface.rx", units: "bytes", derive: "rate" },
  { name: "network.interface.tx", units: "bytes", derive: "rate" },
  { name: "cgroup.cpu.usage", derive: "rate" },
  { name: "cgroup.memory.usage" },
  { name: "cpu.core.user", derive: "rate" },
  { name: "cpu.core.system", derive: "rate" },
  { name: "cpu.core.nice", derive: "rate" },
  { name: "disk.dev.read", units: "bytes", derive: "rate" },
  { name: "disk.dev.written", units: "bytes", derive: "rate" },
  { name: "mount.total", units: "bytes" },
  { name: "mount.used", units: "bytes" },
];

const PRIVILEGED_METRICS = [
  { name: "disk.cgroup.read", units: "bytes", derive: "rate" },
  { name: "disk.cgroup.written", units: "bytes", derive: "rate" },
];

function decompressSamples(samples, state) {
  samples.forEach((sample, i) => {
    if (Array.isArray(sample)) {
      if (!state[i]) state[i] = [];
      sample.forEach((inst, k) => {
        if (typeof inst === "number") state[i][k] = inst;
      });
    } else if (typeof sample === "number") {
      state[i] = sample;
    }
  });
}

function fmtBytes(val) {
  if (typeof val !== "number" || !Number.isFinite(val)) return "—";
  if (hasCockpit() && typeof window.cockpit.format_bytes === "function") {
    return window.cockpit.format_bytes(val);
  }
  if (val >= 1024 ** 3) return `${(val / 1024 ** 3).toFixed(2)} GiB`;
  if (val >= 1024 ** 2) return `${(val / 1024 ** 2).toFixed(1)} MiB`;
  if (val >= 1024) return `${(val / 1024).toFixed(0)} KiB`;
  return `${Math.round(val)} B`;
}

function topServices(names, values, n = 3) {
  if (!Array.isArray(names) || !Array.isArray(values)) return [];
  const merged = [];
  names.forEach((k, i) => {
    const v = values[i];
    if (typeof k === "string" && k.endsWith(".service") && typeof v === "number" && v > 0) {
      merged.push([k.replace(/.*\//, "").replace(/\.service$/, ""), v]);
    }
  });
  merged.sort((a, b) => b[1] - a[1]);
  return merged.slice(0, n);
}

export default function CurrentMetrics({ lanIp }) {
  const [metrics, setMetrics] = useState({
    cpuUsed: null,
    cpuCores: [],
    loadAvg: null,
    memUsed: null,
    memTotal: null,
    swapUsed: null,
    swapTotal: null,
    disksRead: null,
    disksWritten: null,
    mounts: [],
    netIfaces: [],
    topCPU: [],
    topMem: [],
    topDisk: [],
  });

  const refs = useRef({
    ch: null,
    privCh: null,
    loadTimer: null,
    loadInFlight: false,
    loadAbort: null,
    samples: [],
    privSamples: [],
    netNames: [],
    cgroupCPUNames: [],
    cgroupMemNames: [],
    cgroupDiskNames: [],
    mountPoints: [],
    memTotal: null,
    swapTotal: null,
    numCpu: 1,
  });

  useEffect(() => {
    if (!hasCockpit()) return;
    let unmounted = false;
    const initAbort = new AbortController();

    readFileOnce("/proc/meminfo", { signal: initAbort.signal })
      .then((content) => {
        if (unmounted || !content) return;
        const mTotal = content.match(/^MemTotal:\s+(\d+)\s+kB/m);
        const sTotal = content.match(/^SwapTotal:\s+(\d+)\s+kB/m);
        if (mTotal) refs.current.memTotal = parseInt(mTotal[1], 10) * 1024;
        if (sTotal) refs.current.swapTotal = parseInt(sTotal[1], 10) * 1024;
      })
      .catch(() => {});

    const pollLoad = () => {
      const r = refs.current;
      if (unmounted || !isPageVisible() || r.loadInFlight) return;
      r.loadInFlight = true;
      const controller = new AbortController();
      r.loadAbort = controller;
      readFileOnce("/proc/loadavg", { signal: controller.signal })
        .then((content) => {
          if (unmounted || !content) return;
          setMetrics((prev) => ({ ...prev, loadAvg: content.trim().split(/\s+/).slice(0, 3) }));
        })
        .catch(() => {})
        .finally(() => {
          r.loadInFlight = false;
          if (r.loadAbort === controller) r.loadAbort = null;
          if (!unmounted && isPageVisible()) {
            if (r.loadTimer) window.clearTimeout(r.loadTimer);
            r.loadTimer = window.setTimeout(pollLoad, INTERVAL);
          }
        });
    };

    const onMessage = (_ev, message) => {
      let data;
      try {
        data = JSON.parse(message);
      } catch {
        return;
      }
      const r = refs.current;
      if (!Array.isArray(data)) {
        r.samples = [];
        r.netNames = data.metrics?.[7]?.instances?.slice() || [];
        r.cgroupCPUNames = data.metrics?.[9]?.instances?.slice() || [];
        r.cgroupMemNames = data.metrics?.[10]?.instances?.slice() || [];
        r.mountPoints = data.metrics?.[16]?.instances?.slice() || [];
        return;
      }
      data.forEach((s) => decompressSamples(s, r.samples));
      const s = r.samples;
      const cores = [];
      if (Array.isArray(s[11]) && Array.isArray(s[12]) && Array.isArray(s[13])) {
        r.numCpu = Math.max(1, s[11].length);
        for (let i = 0; i < s[11].length; i++) {
          cores.push(Math.min(100, Math.round(((s[11][i] || 0) + (s[12][i] || 0) + (s[13][i] || 0)) / 10)));
        }
      }
      const cpuUsed =
        typeof s[0] === "number"
          ? Math.min(100, Math.round((s[0] + (s[1] || 0) + (s[2] || 0)) / 10 / r.numCpu))
          : null;

      const netIfaces = r.netNames.map((name, i) => ({
        name,
        rx: s[7]?.[i] ?? null,
        tx: s[8]?.[i] ?? null,
      }));

      const mounts = (s[16] || []).map((total, i) => {
        const used = s[17]?.[i] ?? 0;
        return {
          target: r.mountPoints[i] || `mount-${i}`,
          use: total > 0 ? Math.round((used / total) * 100) : null,
          avail: total > 0 ? total - used : null,
        };
      });

      setMetrics((prev) => ({
        ...prev,
        cpuUsed,
        cpuCores: cores,
        memUsed: typeof s[3] === "number" ? s[3] : prev.memUsed,
        memTotal: r.memTotal,
        swapUsed: typeof s[4] === "number" ? s[4] : prev.swapUsed,
        swapTotal: r.swapTotal,
        disksRead: typeof s[5] === "number" ? s[5] : prev.disksRead,
        disksWritten: typeof s[6] === "number" ? s[6] : prev.disksWritten,
        mounts,
        netIfaces,
        topCPU: topServices(r.cgroupCPUNames, s[9]).map(([name, val]) => ({
          name,
          val: `${(val / 10 / r.numCpu).toFixed(1)}%`,
        })),
        topMem: topServices(r.cgroupMemNames, s[10]).map(([name, val]) => ({
          name,
          val: fmtBytes(val),
        })),
      }));
    };

    const onPrivMessage = (_ev, message) => {
      let data;
      try {
        data = JSON.parse(message);
      } catch {
        return;
      }
      const r = refs.current;
      if (!Array.isArray(data)) {
        r.privSamples = [];
        r.cgroupDiskNames = data.metrics?.[0]?.instances?.slice() || [];
        return;
      }
      data.forEach((s) => decompressSamples(s, r.privSamples));
      const p = r.privSamples;
      const merged = [];
      r.cgroupDiskNames.forEach((k, i) => {
        if (typeof k === "string" && k.endsWith(".service")) {
          const rd = p[0]?.[i] || 0;
          const wr = p[1]?.[i] || 0;
          if (rd + wr > 0) {
            merged.push({ name: k.replace(/.*\//, "").replace(/\.service$/, ""), rd, wr, total: rd + wr });
          }
        }
      });
      merged.sort((a, b) => b.total - a.total);
      setMetrics((prev) => ({ ...prev, topDisk: merged.slice(0, 3) }));
    };

    const onChClose = () => {
      const r = refs.current;
      if (r.ch) {
        r.ch.removeEventListener("message", onMessage);
        r.ch.removeEventListener("close", onChClose);
        r.ch = null;
      }
    };

    const onPrivClose = () => {
      const r = refs.current;
      if (r.privCh) {
        r.privCh.removeEventListener("message", onPrivMessage);
        r.privCh.removeEventListener("close", onPrivClose);
        r.privCh = null;
      }
    };

    const openChannels = () => {
      const r = refs.current;
      if (!isPageVisible()) return;
      if (!r.ch) {
        r.ch = window.cockpit.channel({ payload: "metrics1", source: "internal", interval: INTERVAL, metrics: CURRENT_METRICS });
        r.ch.addEventListener("message", onMessage);
        r.ch.addEventListener("close", onChClose);
      }
      if (!r.privCh) {
        r.privCh = window.cockpit.channel({ superuser: "try", payload: "metrics1", source: "internal", interval: INTERVAL, metrics: PRIVILEGED_METRICS });
        r.privCh.addEventListener("message", onPrivMessage);
        r.privCh.addEventListener("close", onPrivClose);
      }
      if (!r.loadTimer && !r.loadInFlight) pollLoad();
    };

    const closeChannels = () => {
      const r = refs.current;
      if (r.ch) {
        r.ch.removeEventListener("message", onMessage);
        r.ch.removeEventListener("close", onChClose);
        r.ch.close();
        r.ch = null;
      }
      if (r.privCh) {
        r.privCh.removeEventListener("message", onPrivMessage);
        r.privCh.removeEventListener("close", onPrivClose);
        r.privCh.close();
        r.privCh = null;
      }
      if (r.loadTimer) {
        window.clearTimeout(r.loadTimer);
        r.loadTimer = null;
      }
      r.loadAbort?.abort();
      r.loadAbort = null;
      r.samples = [];
      r.privSamples = [];
    };

    const onVis = () => {
      if (isPageVisible()) openChannels();
      else closeChannels();
    };

    openChannels();
    const offVis = onVisibilityChange(onVis);
    return () => {
      unmounted = true;
      initAbort.abort();
      offVis();
      closeChannels();
    };
  }, []);

  const memPct =
    metrics.memUsed !== null && metrics.memTotal
      ? Math.min(100, Math.round((metrics.memUsed / metrics.memTotal) * 100))
      : null;

  const rootMount = metrics.mounts.find((m) => m.target === "/") || metrics.mounts[0] || null;
  const secMount = metrics.mounts.find((m) => m.target !== rootMount?.target) || null;
  const maxCore = metrics.cpuCores.length ? Math.max(...metrics.cpuCores) : null;
  const primaryNet = metrics.netIfaces.find((n) => n.name !== "lo" && !n.name.startsWith("tailscale")) || metrics.netIfaces[0];

  return (
    <>
      <div className="tx3-grid tx3-four">
        <V5Card
          title="CPU"
          extra={<small className="tx3-muted">{metrics.cpuCores.length ? `${metrics.cpuCores.length} cores` : "—"}</small>}
        >
          <div className="tx3-value">{metrics.cpuUsed !== null ? `${metrics.cpuUsed}%` : "—"}</div>
          <V5MetricBar value={metrics.cpuUsed} />
          <V5KV label="Load" value={metrics.loadAvg ? metrics.loadAvg.join(" / ") : "—"} />
          <V5KV
            label="Cores"
            value={metrics.cpuCores.length ? `${metrics.cpuCores.length} · max ${maxCore}%` : "—"}
          />
          {metrics.topCPU.length > 0 ? (
            <div className="tx3-scroll">
              <table className="tx3-table" aria-label="Top CPU services">
                <thead><tr><th>Service</th><th>CPU</th></tr></thead>
                <tbody>
                  {metrics.topCPU.map((s) => (
                    <tr key={s.name}><td>{s.name}</td><td>{s.val}</td></tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
        </V5Card>

        <V5Card
          title="Memory"
          extra={
            <small className="tx3-muted">
              {metrics.memUsed !== null && metrics.memTotal ? `${fmtBytes(metrics.memUsed)} / ${fmtBytes(metrics.memTotal)}` : "—"}
            </small>
          }
        >
          <div className="tx3-value">{memPct !== null ? `${memPct}%` : "—"}</div>
          <V5MetricBar value={memPct} />
          <V5KV
            label="Swap"
            value={metrics.swapUsed !== null ? `${fmtBytes(metrics.swapUsed)}${metrics.swapTotal ? ` / ${fmtBytes(metrics.swapTotal)}` : ""}` : "—"}
          />
          {metrics.topMem.length > 0 ? (
            <div className="tx3-scroll">
              <table className="tx3-table" aria-label="Top Memory services">
                <thead><tr><th>Service</th><th>RAM</th></tr></thead>
                <tbody>
                  {metrics.topMem.map((s) => (
                    <tr key={s.name}><td>{s.name}</td><td>{s.val}</td></tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
        </V5Card>

        <V5Card
          title="Storage"
          extra={<small className="tx3-muted">{rootMount?.avail != null ? `${fmtBytes(rootMount.avail)} free` : "—"}</small>}
        >
          <div className="tx3-value">{rootMount?.use != null ? `${rootMount.use}%` : "—"}</div>
          <V5MetricBar value={rootMount?.use} />
          {secMount ? <V5KV label={secMount.target} value={secMount.avail != null ? `${fmtBytes(secMount.avail)} free` : "—"} /> : null}
          <V5KV
            label="Read / Write"
            value={
              metrics.disksRead !== null
                ? `${fmtBytes(metrics.disksRead)}/s / ${fmtBytes(metrics.disksWritten)}/s`
                : "—"
            }
          />
          {metrics.topDisk.length > 0 ? (
            <div className="tx3-scroll">
              <table className="tx3-table" aria-label="Top Disk services">
                <thead><tr><th>Service</th><th>Write</th></tr></thead>
                <tbody>
                  {metrics.topDisk.map((s) => (
                    <tr key={s.name}><td>{s.name}</td><td>{`${fmtBytes(s.wr)}/s`}</td></tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
        </V5Card>

        <V5Card
          title="Network"
          extra={primaryNet ? <StatusBadge state="online" text="Online" /> : <StatusBadge state="unavailable" text="Unavailable" />}
        >
          <V5KV label="Primary" value={primaryNet?.name || "—"} />
          <V5KV label="LAN" value={lanIp || "—"} />
          <div className="tx3-scroll">
            <table className="tx3-table" aria-label="Network interfaces">
              <thead><tr><th>Interface</th><th>In</th><th>Out</th></tr></thead>
              <tbody>
                {metrics.netIfaces.length > 0 ? (
                  metrics.netIfaces.slice(0, 4).map((n) => (
                    <tr key={n.name}>
                      <td>{n.name}</td>
                      <td>{n.rx !== null ? `${fmtBytes(n.rx)}/s` : "—"}</td>
                      <td>{n.tx !== null ? `${fmtBytes(n.tx)}/s` : "—"}</td>
                    </tr>
                  ))
                ) : (
                  <tr><td colSpan={3}>—</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </V5Card>
      </div>

      <div className="tx3-row tx3-section" style={{ justifyContent: "flex-end" }}>
        <Button variant="secondary" size="sm" onClick={() => jumpTo("/metrics")}>
          Metrics &amp; History ↗
        </Button>
      </div>
    </>
  );
}
