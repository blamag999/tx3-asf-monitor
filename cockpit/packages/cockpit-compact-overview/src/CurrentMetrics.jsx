import React, { useEffect, useRef, useState } from "react";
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
  Gallery,
  Progress,
} from "@patternfly/react-core";
import { Table, Tbody, Td, Th, Thead, Tr } from "@patternfly/react-table";
import { hasCockpit, jumpTo } from "../../../shared/cockpitApi.js";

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

function topServices(names, values, n = 5) {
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

export default function CurrentMetrics() {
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

    window.cockpit
      .file("/proc/meminfo")
      .read()
      .then((content) => {
        if (unmounted || !content) return;
        const mTotal = content.match(/^MemTotal:\s+(\d+)\s+kB/m);
        const sTotal = content.match(/^SwapTotal:\s+(\d+)\s+kB/m);
        if (mTotal) refs.current.memTotal = parseInt(mTotal[1], 10) * 1024;
        if (sTotal) refs.current.swapTotal = parseInt(sTotal[1], 10) * 1024;
      })
      .catch(() => {});

    const pollLoad = () => {
      if (unmounted || document.hidden || window.cockpit.hidden) return;
      window.cockpit
        .file("/proc/loadavg")
        .read()
        .then((content) => {
          if (unmounted || !content) return;
          const parts = content.trim().split(/\s+/).slice(0, 3);
          setMetrics((prev) => ({ ...prev, loadAvg: parts }));
        })
        .catch(() => {});
      refs.current.loadTimer = window.setTimeout(pollLoad, INTERVAL);
    };

    const onMessage = (_ev, message) => {
      const data = JSON.parse(message);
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
      const data = JSON.parse(message);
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
      setMetrics((prev) => ({ ...prev, topDisk: merged.slice(0, 5) }));
    };

    const openChannels = () => {
      const r = refs.current;
      if (document.hidden || window.cockpit.hidden) return;
      if (!r.ch) {
        r.ch = window.cockpit.channel({ payload: "metrics1", source: "internal", interval: INTERVAL, metrics: CURRENT_METRICS });
        r.ch.addEventListener("message", onMessage);
      }
      if (!r.privCh) {
        r.privCh = window.cockpit.channel({ superuser: "try", payload: "metrics1", source: "internal", interval: INTERVAL, metrics: PRIVILEGED_METRICS });
        r.privCh.addEventListener("message", onPrivMessage);
      }
      if (!r.loadTimer) pollLoad();
    };

    const closeChannels = () => {
      const r = refs.current;
      if (r.ch) {
        r.ch.removeEventListener("message", onMessage);
        r.ch.close();
        r.ch = null;
      }
      if (r.privCh) {
        r.privCh.removeEventListener("message", onPrivMessage);
        r.privCh.close();
        r.privCh = null;
      }
      if (r.loadTimer) {
        window.clearTimeout(r.loadTimer);
        r.loadTimer = null;
      }
    };

    const onVis = () => {
      if (document.hidden || window.cockpit.hidden) closeChannels();
      else openChannels();
    };

    openChannels();
    document.addEventListener("visibilitychange", onVis);
    window.cockpit.addEventListener("visibilitychange", onVis);
    return () => {
      unmounted = true;
      document.removeEventListener("visibilitychange", onVis);
      window.cockpit.removeEventListener("visibilitychange", onVis);
      closeChannels();
    };
  }, []);

  const memPct =
    metrics.memUsed !== null && metrics.memTotal
      ? Math.min(100, Math.round((metrics.memUsed / metrics.memTotal) * 100))
      : null;

  return (
    <Card isCompact style={{ marginBottom: "1rem" }}>
      <CardHeader
        actions={{
          actions: (
            <Button variant="link" size="sm" onClick={() => jumpTo("/metrics")}>
              Metrics &amp; History
            </Button>
          ),
        }}
      >
        <CardTitle>Current Metrics</CardTitle>
      </CardHeader>
      <CardBody>
        <Gallery hasGutter minWidths={{ default: "240px" }}>
          <Card isPlain isCompact>
            <CardTitle>CPU</CardTitle>
            <CardBody>
              {metrics.cpuUsed !== null ? (
                <Progress value={metrics.cpuUsed} title={`Usage: ${metrics.cpuUsed}%`} size="sm" />
              ) : (
                <p>Usage: —</p>
              )}
              <DescriptionList isHorizontal isCompact style={{ marginTop: "0.5rem" }}>
                <DescriptionListGroup>
                  <DescriptionListTerm>Load</DescriptionListTerm>
                  <DescriptionListDescription>{metrics.loadAvg ? metrics.loadAvg.join(" / ") : "—"}</DescriptionListDescription>
                </DescriptionListGroup>
                <DescriptionListGroup>
                  <DescriptionListTerm>Cores</DescriptionListTerm>
                  <DescriptionListDescription>
                    {metrics.cpuCores.length > 0 ? metrics.cpuCores.map((c) => `${c}%`).join(" · ") : "—"}
                  </DescriptionListDescription>
                </DescriptionListGroup>
              </DescriptionList>
              {metrics.topCPU.length > 0 ? (
                <Table variant="compact" aria-label="Top CPU services" style={{ marginTop: "0.5rem" }}>
                  <Thead><Tr><Th>Service</Th><Th>CPU</Th></Tr></Thead>
                  <Tbody>
                    {metrics.topCPU.map((s) => (
                      <Tr key={s.name}><Td>{s.name}</Td><Td>{s.val}</Td></Tr>
                    ))}
                  </Tbody>
                </Table>
              ) : null}
            </CardBody>
          </Card>

          <Card isPlain isCompact>
            <CardTitle>Memory</CardTitle>
            <CardBody>
              {memPct !== null ? (
                <Progress value={memPct} title={`${fmtBytes(metrics.memUsed)} / ${fmtBytes(metrics.memTotal)}`} size="sm" />
              ) : (
                <p>RAM: —</p>
              )}
              <DescriptionList isHorizontal isCompact style={{ marginTop: "0.5rem" }}>
                <DescriptionListGroup>
                  <DescriptionListTerm>Swap</DescriptionListTerm>
                  <DescriptionListDescription>
                    {metrics.swapUsed !== null ? `${fmtBytes(metrics.swapUsed)}${metrics.swapTotal ? ` / ${fmtBytes(metrics.swapTotal)}` : ""}` : "—"}
                  </DescriptionListDescription>
                </DescriptionListGroup>
              </DescriptionList>
              {metrics.topMem.length > 0 ? (
                <Table variant="compact" aria-label="Top Memory services" style={{ marginTop: "0.5rem" }}>
                  <Thead><Tr><Th>Service</Th><Th>RAM</Th></Tr></Thead>
                  <Tbody>
                    {metrics.topMem.map((s) => (
                      <Tr key={s.name}><Td>{s.name}</Td><Td>{s.val}</Td></Tr>
                    ))}
                  </Tbody>
                </Table>
              ) : null}
            </CardBody>
          </Card>

          <Card isPlain isCompact>
            <CardTitle>Disks</CardTitle>
            <CardBody>
              <DescriptionList isHorizontal isCompact>
                <DescriptionListGroup>
                  <DescriptionListTerm>Read</DescriptionListTerm>
                  <DescriptionListDescription>{metrics.disksRead !== null ? `${fmtBytes(metrics.disksRead)}/s` : "—"}</DescriptionListDescription>
                </DescriptionListGroup>
                <DescriptionListGroup>
                  <DescriptionListTerm>Write</DescriptionListTerm>
                  <DescriptionListDescription>{metrics.disksWritten !== null ? `${fmtBytes(metrics.disksWritten)}/s` : "—"}</DescriptionListDescription>
                </DescriptionListGroup>
              </DescriptionList>
              {metrics.mounts.length > 0 ? (
                <Table variant="compact" aria-label="Mounts" style={{ marginTop: "0.5rem" }}>
                  <Thead><Tr><Th>Mount</Th><Th>Use</Th><Th>Avail</Th></Tr></Thead>
                  <Tbody>
                    {metrics.mounts.slice(0, 5).map((m) => (
                      <Tr key={m.target}>
                        <Td>{m.target}</Td>
                        <Td>{m.use !== null ? `${m.use}%` : "—"}</Td>
                        <Td>{fmtBytes(m.avail)}</Td>
                      </Tr>
                    ))}
                  </Tbody>
                </Table>
              ) : null}
              {metrics.topDisk.length > 0 ? (
                <Table variant="compact" aria-label="Top Disk services" style={{ marginTop: "0.5rem" }}>
                  <Thead><Tr><Th>Service</Th><Th>R/W</Th></Tr></Thead>
                  <Tbody>
                    {metrics.topDisk.map((s) => (
                      <Tr key={s.name}><Td>{s.name}</Td><Td>{`${fmtBytes(s.rd)}/s / ${fmtBytes(s.wr)}/s`}</Td></Tr>
                    ))}
                  </Tbody>
                </Table>
              ) : null}
            </CardBody>
          </Card>

          <Card isPlain isCompact style={{ minWidth: 0, overflowWrap: "anywhere" }}>
            <CardTitle>Network</CardTitle>
            <CardBody>
              {metrics.netIfaces.length > 0 ? (
                <Table variant="compact" aria-label="Network interfaces">
                  <Thead><Tr><Th>Interface</Th><Th>In</Th><Th>Out</Th></Tr></Thead>
                  <Tbody>
                    {metrics.netIfaces.map((n) => (
                      <Tr key={n.name}>
                        <Td>{n.name}</Td>
                        <Td>{n.rx !== null ? `${fmtBytes(n.rx)}/s` : "—"}</Td>
                        <Td>{n.tx !== null ? `${fmtBytes(n.tx)}/s` : "—"}</Td>
                      </Tr>
                    ))}
                  </Tbody>
                </Table>
              ) : (
                <p>—</p>
              )}
            </CardBody>
          </Card>
        </Gallery>
      </CardBody>
    </Card>
  );
}
