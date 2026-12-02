"""Read Linux counters. Unavailable observations are represented by None."""
from pathlib import Path
import shutil
import subprocess
import time


def read(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return ''


def number(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def cpu_ticks(line):
    fields = [int(x) for x in line.split()[1:9]]
    return sum(fields), sum(fields[3:5])


def utilization(first, second):
    total = second[0] - first[0]
    idle = second[1] - first[1]
    return round(100 * (total - idle) / total, 2) if 0 <= idle <= total and total else None


def delta(old, new, same_boot):
    if same_boot and old is not None and new is not None and new >= old:
        return new - old


def memory(raw):
    values = {f[0][:-1]: int(f[1]) * 1024 for line in raw.splitlines()
              if len(f := line.split()) == 3 and f[2] == 'kB'}
    total, avail = values.get('MemTotal'), values.get('MemAvailable')
    return total, total - avail if None not in (total, avail) else None


def collect(previous, interface):
    first = cpu_ticks(read('/proc/stat').partition('\n')[0])
    time.sleep(0.25)
    cpu = utilization(first, cpu_ticks(read('/proc/stat').partition('\n')[0]))
    total, used = memory(read('/proc/meminfo'))
    disk = shutil.disk_usage('/')
    freq = number(read('/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq'))
    zones = sorted(Path('/sys/class/thermal').glob('thermal_zone*'))
    temps = [number(read(z / 'temp')) for z in zones
             if any(k in read(z / 'type').lower() for k in ('cpu', 'soc'))]
    temp = next((t for t in temps if t is not None), None)
    swaps = read('/proc/swaps')
    zram = [line.split() for line in swaps.splitlines()[1:] if '/zram' in line]
    try:
        service = subprocess.run(['systemctl', 'show', 'asf.service', '-p', 'MemoryCurrent',
                                  '--value'], capture_output=True, text=True, timeout=5)
        service_mem = number(service.stdout.strip())
    except (OSError, subprocess.TimeoutExpired):
        service_mem = None
    boot = read('/proc/sys/kernel/random/boot_id')
    net = {k: number(read(f'/sys/class/net/{interface}/statistics/{k}_bytes'))
           for k in ('rx', 'tx')}
    state = dict(net, boot=boot)
    load = read('/proc/loadavg').split()
    uptime = read('/proc/uptime').split()
    metrics = dict(cpu=cpu, mhz=freq / 1000 if freq is not None else None,
                   temp=temp / 1000 if temp is not None else None,
                   ram=used, ramTotal=total, disk=disk.used, diskTotal=disk.total,
                   zram=sum(int(s[3])*1024 for s in zram) if swaps else None,
                   zramTotal=sum(int(s[2])*1024 for s in zram) if swaps else None,
                   uptime=int(float(uptime[0])) if uptime else None, asfMem=service_mem,
                   load=float(load[0]) if load else None)
    for key, value in net.items():
        metrics[key] = delta(previous.get(key), value, boot and boot == previous.get('boot'))
    return metrics, state
