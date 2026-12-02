#!/bin/bash
set -Eeuo pipefail
unit=tx3-blocky-test.service
query() { dig @127.0.0.1 -p 5353 +time=2 +tries=1 "$@"; }
ok() {
  local result
  result=$(query "$@") || return 1
  grep -q 'status: NOERROR' <<<"$result" &&
  grep -Eq 'ANSWER: [1-9][0-9]*' <<<"$result"
}
ready=0
for ((i=0;i<30;i++)); do
  if ok example.com A; then ready=1; break; fi
  systemctl is-active --quiet "$unit" || exit 1
  sleep 2
done
(( ready ))
ok example.com A +tcp
# HaGeZi coverage may change; require explicit observed blocking of a listed domain.
blocked=$(query doubleclick.net A)
grep -Eq 'status: NXDOMAIN|[[:space:]]IN[[:space:]]+A[[:space:]]+0\.0\.0\.0([[:space:]]|$)' <<<"$blocked"
metrics=$(curl --fail --silent --show-error --max-time 5 http://127.0.0.1:4000/metrics)
grep -q '^# HELP ' <<<"$metrics"
systemctl show "$unit" -p ActiveState -p MemoryCurrent -p MemoryPeak -p CPUUsageNSec
query example.com A | grep 'Query time:'
echo 'PASS: isolated DNS UDP/TCP, block probe and metrics'
