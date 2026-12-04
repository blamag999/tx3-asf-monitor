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
import { hasCockpit, jumpTo } from "../../../shared/cockpitApi.js";

const METRICS_CONFIG = {
  source: "direct",
  metrics: [
    { name: "cpu.basic.user", derive: "rate" },
    { name: "cpu.basic.system", derive: "rate" },
    { name: "memory.used" },
    { name: "memory.free" },
    { name: "disk.all.read", derive: "rate" },
    { name: "disk.all.written", derive: "rate" },
    { name: "network.all.rx", derive: "rate" },
    { name: "network.all.tx", derive: "rate" },
  ],
};

function fmtBytes(val) {
  if (typeof val !== "number" || !Number.isFinite(val)) return "—";
  if (val >= 1024 ** 3) return `${(val / 1024 ** 3).toFixed(2)} GiB`;
  if (val >= 1024 ** 2) return `${(val / 1024 ** 2).toFixed(1)} MiB`;
  if (val >= 1024) return `${(val / 1024).toFixed(0)} KiB`;
  return `${Math.round(val)} B`;
}

export default function CurrentMetrics() {
  const [samples, setSamples] = useState(null);
  const channelRef = useRef(null);

  useEffect(() => {
    if (!hasCockpit() || typeof window.cockpit.metrics !== "function") return;

    const openChannel = () => {
      if (channelRef.current || document.hidden) return;
      const ch = window.cockpit.metrics(1000, METRICS_CONFIG);
      ch.addEventListener("data", (_ev, data) => {
        if (Array.isArray(data) && data.length > 0) {
          setSamples(data[data.length - 1]);
        }
      });
      ch.follow();
      channelRef.current = ch;
    };

    const closeChannel = () => {
      if (channelRef.current) {
        channelRef.current.close();
        channelRef.current = null;
      }
    };

    const onVisibility = () => {
      if (document.hidden) closeChannel();
      else openChannel();
    };

    openChannel();
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      document.removeEventListener("visibilitychange", onVisibility);
      closeChannel();
    };
  }, []);

  const cpuPct = samples ? Math.min(100, Math.round(((samples[0] || 0) + (samples[1] || 0)) * 100)) : 0;
  const memUsed = samples ? samples[2] : null;
  const memFree = samples ? samples[3] : null;
  const memTotal = typeof memUsed === "number" && typeof memFree === "number" ? memUsed + memFree : null;
  const memPct = memTotal ? Math.round((memUsed / memTotal) * 100) : 0;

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
        <Gallery hasGutter minWidths={{ default: "220px" }}>
          <Card isPlain isCompact>
            <CardTitle>CPU</CardTitle>
            <CardBody>
              <Progress value={cpuPct} title="CPU usage" size="sm" />
            </CardBody>
          </Card>

          <Card isPlain isCompact>
            <CardTitle>Memory</CardTitle>
            <CardBody>
              <Progress
                value={memPct}
                title={memTotal ? `${fmtBytes(memUsed)} / ${fmtBytes(memTotal)}` : "Memory"}
                size="sm"
              />
            </CardBody>
          </Card>

          <Card isPlain isCompact>
            <CardTitle>Disks I/O</CardTitle>
            <CardBody>
              <DescriptionList isHorizontal isCompact>
                <DescriptionListGroup>
                  <DescriptionListTerm>Read</DescriptionListTerm>
                  <DescriptionListDescription>{samples ? `${fmtBytes(samples[4])}/s` : "—"}</DescriptionListDescription>
                </DescriptionListGroup>
                <DescriptionListGroup>
                  <DescriptionListTerm>Write</DescriptionListTerm>
                  <DescriptionListDescription>{samples ? `${fmtBytes(samples[5])}/s` : "—"}</DescriptionListDescription>
                </DescriptionListGroup>
              </DescriptionList>
            </CardBody>
          </Card>

          <Card isPlain isCompact style={{ minWidth: 0, overflowWrap: "anywhere" }}>
            <CardTitle>Network</CardTitle>
            <CardBody>
              <DescriptionList isHorizontal isCompact>
                <DescriptionListGroup>
                  <DescriptionListTerm>RX</DescriptionListTerm>
                  <DescriptionListDescription>{samples ? `${fmtBytes(samples[6])}/s` : "—"}</DescriptionListDescription>
                </DescriptionListGroup>
                <DescriptionListGroup>
                  <DescriptionListTerm>TX</DescriptionListTerm>
                  <DescriptionListDescription>{samples ? `${fmtBytes(samples[7])}/s` : "—"}</DescriptionListDescription>
                </DescriptionListGroup>
              </DescriptionList>
            </CardBody>
          </Card>
        </Gallery>
      </CardBody>
    </Card>
  );
}
