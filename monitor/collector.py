"""Five-minute oneshot. Atomically checkpoint counters and a bounded retry queue."""
import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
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


def main():
    os.umask(0o077)
    cfg = json.loads(CONFIG.read_text())
    if not (re.fullmatch(r'https://script\.google\.com/macros/s/[\w-]+/exec', cfg['url'])
            and re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,31}', cfg['device'])
            and re.fullmatch(r'[A-Za-z0-9_.-]+', cfg['interface'])
            and re.fullmatch(r'[0-9a-f]{64}', cfg['secret'])):
        sys.exit('Kiểm tra cấu hình monitor.')
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    now = int(time.time())
    values, counters = metrics.collect(state.get('counters', {}), cfg['interface'])
    # Optional local AdGuard DNS TCP endpoint; no credentials or web dependency.
    import socket
    try:
        with socket.create_connection(('192.168.31.11', 53), timeout=1):
            values['dnsAvailable'] = 1
    except OSError:
        values['dnsAvailable'] = 0
    # Opt-in only; a failed optional probe never blocks core telemetry.
    if cfg.get('adguard_enabled') is True or Path('/etc/systemd/system/tx3-asf-monitor.service.d/adguard.conf').is_file():
        try:
            sys.path.insert(0, '/opt/tx3-panel')
            import adguard
            summary = adguard.fetch_summary(timeout=1.0)
            values.update(aghRunning=int(summary['running']) if summary['running'] is not None else None,
                          aghProtection=int(summary['protection_enabled']) if summary['protection_enabled'] is not None else None,
                          aghQueries=summary['queries'], aghBlocked=summary['blocked'],
                          aghPercent=summary['blocked_percent'], aghLatency=summary['latency_ms'])
        except Exception:
            pass
    sample = dict(device=cfg['device'], id=uuid.uuid4().hex, at=now, metrics=values,
                  asf=asf.collect(cfg.get('ipc_password')))
    pending = [p for p in state.get('pending', []) if now - p['at'] < 86400]
    pending.append(sample)
    state = dict(counters=counters, pending=pending[-288:])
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
