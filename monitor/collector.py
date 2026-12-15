"""Five-minute oneshot. Atomically checkpoint counters and a bounded retry queue."""
import base64
import hashlib
import hmac
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
import uuid

import asf
import metrics

STATE = Path('/var/lib/tx3-asf-monitor/state.json')
CONFIG = Path(os.environ.get('CREDENTIALS_DIRECTORY', '/etc/tx3-asf-monitor')) / 'config.json'


def persist(state):
    tmp = STATE.with_suffix('.tmp')
    with tmp.open('w') as f:
        json.dump(state, f, separators=(',', ':'))
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(STATE)


def envelope(sample, secret, timestamp):
    payload = base64.b64encode(json.dumps(sample, separators=(',', ':'),
                                         allow_nan=False).encode()).decode()
    device, uid = sample['device'], sample['id']
    message = f'{device}.{timestamp}.{uid}.{payload}'.encode()
    sig = hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()
    return dict(device=device, ts=timestamp, id=uid, payload=payload, sig=sig)


AGH_FIELDS = {
    'aghRunning': 'running', 'aghProtection': 'protection_enabled',
    'aghQueries': 'queries', 'aghBlocked': 'blocked',
    'aghPercent': 'blocked_percent', 'aghLatency': 'latency_ms',
}


def valid_agh_metric(key, value):
    if value is None:
        return True
    if key in ('aghRunning', 'aghProtection'):
        return type(value) is int and value in (0, 1)
    if key in ('aghQueries', 'aghBlocked'):
        return (type(value) in (int, float) and 0 <= value <= asf.MAX_SAFE_INTEGER
                and int(value) == value)
    # Keep the Apps Script numeric bounds, accounting for Python's unbounded integers.
    return (type(value) in (float, int) and 0 <= value <= sys.float_info.max
            and math.isfinite(value) and (key != 'aghPercent' or value <= 100))


def adguard_metrics():
    try:
        sys.path.insert(0, '/opt/tx3-panel')
        import adguard
        summary = adguard.fetch_summary(timeout=1.0)
        if summary.get('api_ok') is not True:
            return {}
        values = {}
        for key, source in AGH_FIELDS.items():
            value = summary.get(source)
            if key in ('aghRunning', 'aghProtection') and type(value) is bool:
                value = int(value)
            if valid_agh_metric(key, value):
                values[key] = value
        return values
    except Exception:
        return {}


def repair_pending_adguard(sample):
    # Previously queued invalid optional values could block every later upload.
    # Leave accepted samples untouched so retries remain idempotent.
    values = sample['metrics']
    for key in AGH_FIELDS:
        if key in values and not valid_agh_metric(key, values[key]):
            del values[key]


def _valid_local_ipv4(value):
    if not isinstance(value, str):
        return None
    try:
        address = ipaddress.IPv4Address(value)
    except ValueError:
        return None
    if address.is_unspecified or address.is_multicast or address.is_link_local:
        return None
    if not (address.is_loopback or address.is_private):
        return None
    return str(address)


def dns_targets(cfg):
    configured = cfg.get('dns_host')
    if configured:
        address = _valid_local_ipv4(configured)
        return [address] if address else []
    targets = []
    ip_cmd = shutil.which('ip') or '/usr/sbin/ip'
    try:
        output = subprocess.check_output(
            [ip_cmd, '-j', '-4', 'addr', 'show', 'dev', cfg['interface']],
            stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True, timeout=2,
        )
        for device in json.loads(output):
            for item in device.get('addr_info', []):
                if item.get('scope') == 'global':
                    address = _valid_local_ipv4(item.get('local'))
                    if address and address not in targets:
                        targets.append(address)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        pass
    if '127.0.0.1' not in targets:
        targets.append('127.0.0.1')
    return targets


def main():
    os.umask(0o077)
    cfg = json.loads(CONFIG.read_text())
    telemetry = bool(cfg["url"] or cfg["secret"])
    dns_host = cfg.get("dns_host")
    if (not re.fullmatch(r'[A-Za-z0-9_.-]+', cfg["interface"])
            or (dns_host is not None and dns_host != "" and not _valid_local_ipv4(dns_host))
            or (telemetry and not (
                re.fullmatch(r'https://script\.google\.com/macros/s/[\w-]+/exec', cfg["url"])
                and re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,31}', cfg["device"])
                and re.fullmatch(r'[0-9a-f]{64}', cfg["secret"])))):
        sys.exit('Kiểm tra cấu hình monitor.')
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    now = int(time.time())
    values, counters = metrics.collect(state.get('counters', {}), cfg['interface'])
    # Optional local AdGuard DNS TCP endpoint; no credentials or web dependency.
    values['dnsAvailable'] = 0
    for host in dns_targets(cfg):
        try:
            with socket.create_connection((host, 53), timeout=1):
                values['dnsAvailable'] = 1
                break
        except OSError:
            continue
    # Opt-in only; a failed optional probe never blocks core telemetry.
    if cfg.get('adguard_enabled') is True or Path('/etc/systemd/system/tx3-asf-monitor.service.d/adguard.conf').is_file():
        values.update(adguard_metrics())
    sample = dict(device=cfg['device'], id=uuid.uuid4().hex, at=now, metrics=values,
                  asf=asf.collect(cfg.get('ipc_password')))
    if not telemetry:
        persist({**state, "counters": counters, "latest": sample})
        return
    pending = [p for p in state.get('pending', []) if now - p['at'] < 86400]
    for item in pending:
        repair_pending_adguard(item)
    pending.append(sample)
    state = dict(counters=counters, pending=pending[-288:], latest=sample)
    persist(state)
    for item in state['pending'][:12]:
        body = envelope(item, cfg['secret'], int(time.time()))
        request = urllib.request.Request(cfg['url'], data=json.dumps(body).encode(),
                                         headers={'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(request, timeout=12) as response:
                reply = json.loads(response.read(2048))
            if reply != {'ok': True, 'id': item['id']}:
                raise ValueError()
        except (OSError, ValueError):
            sys.exit('Chưa có xác nhận từ máy chủ. Mẫu nằm trong hàng đợi.')
        state['pending'].pop(0)
        persist(state)


if __name__ == '__main__':
    main()
