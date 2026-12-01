"""Sample resource usage across the machine running kOADiag."""
from __future__ import annotations

import argparse
import ctypes
import json
import os
from pathlib import Path
import platform
import shutil
import sys
import time
from datetime import datetime, timezone

SCHEMA = 'koa.diag.hardware-profile.v1'
SCOPE = 'whole_system'
SAMPLE_INTERVAL = 1.0
GIB = 1024 ** 3


def _windows_reader(logical_processors):
    from ctypes import wintypes

    class MemoryStatus(ctypes.Structure):
        _fields_ = [
            ('length', wintypes.DWORD), ('load', wintypes.DWORD),
            *[(name, ctypes.c_uint64) for name in (
                'total_physical', 'available_physical', 'total_page', 'available_page',
                'total_virtual', 'available_virtual', 'available_extended',
            )],
        ]

    api = ctypes.WinDLL('kernel32', use_last_error=True)
    system_times = api.GetSystemTimes
    system_times.argtypes = [ctypes.POINTER(wintypes.FILETIME)] * 3
    system_times.restype = wintypes.BOOL
    memory_status = api.GlobalMemoryStatusEx
    memory_status.argtypes = [ctypes.POINTER(MemoryStatus)]
    memory_status.restype = wintypes.BOOL

    def ticks(value):
        return (value.dwHighDateTime << 32) | value.dwLowDateTime

    def read():
        idle, kernel, user = (wintypes.FILETIME() for _ in range(3))
        counters = None
        # GetSystemTimes only reports the caller's primary group on larger hosts.
        if logical_processors and logical_processors <= 64 and system_times(idle, kernel, user):
            counters = (ticks(kernel) + ticks(user), ticks(idle))
        memory = MemoryStatus()
        memory.length = ctypes.sizeof(memory)
        physical = (memory.total_physical, memory.available_physical) if memory_status(memory) else None
        return counters, physical

    return read


def _linux_reader():
    cpu = memory = None
    try:
        with Path('/proc/stat').open(encoding='ascii') as stat:
            fields = stat.readline().split()
        if fields[0] == 'cpu':
            values = list(map(int, fields[1:9]))
            cpu = (sum(values), values[3] + values[4])
    except (OSError, ValueError, IndexError):
        pass
    try:
        values = {}
        with Path('/proc/meminfo').open(encoding='ascii') as meminfo:
            for line in meminfo:
                name, _, value = line.partition(':')
                if name in ('MemTotal', 'MemAvailable'):
                    values[name] = int(value.split()[0]) * 1024
        memory = values['MemTotal'], values['MemAvailable']
    except (OSError, ValueError, IndexError, KeyError):
        pass
    return cpu, memory


class HardwareProfile:
    def __init__(self, repositories: Path, reports: Path, interval: float = SAMPLE_INTERVAL):
        self.interval = interval
        self.logical_processors = os.cpu_count()
        self.host = {'platform': sys.platform, 'architecture': platform.machine(),
                     'logical_processors': self.logical_processors}
        self.started_at = datetime.now(timezone.utc).isoformat()
        self.started = time.monotonic()
        self.last_sample = None
        self.sample_count = 0
        self.previous_cpu = None
        self.cpu_samples = 0
        self.cpu_peak = None
        self.cpu_ticks = self.busy_ticks = 0
        self.memory = {}
        self.paths = {'repositories': repositories, 'reports': reports}
        self.storage = {}
        self.read_system = lambda: (None, None)
        if sys.platform == 'win32':
            try:
                self.read_system = _windows_reader(self.logical_processors)
            except (OSError, AttributeError):
                pass
        elif sys.platform.startswith('linux'):
            self.read_system = _linux_reader
        self.sample(force=True)

    def sample(self, *, force=False):
        now = time.monotonic()
        if self.last_sample is not None and now - self.last_sample < self.interval and not force:
            return
        self.last_sample = now
        self.sample_count += 1

        counters, physical = self.read_system()
        if counters is not None:
            previous = self.previous_cpu
            if previous is None or now - previous[0] >= min(self.interval, 0.2):
                self.previous_cpu = (now, *counters)
                if previous is not None:
                    elapsed = counters[0] - previous[1]
                    busy = elapsed - (counters[1] - previous[2])
                    if elapsed > 0 and 0 <= busy <= elapsed:
                        fraction = 100 * busy / elapsed
                        self.cpu_peak = max(self.cpu_peak or 0, fraction)
                        self.cpu_samples += 1
                        self.cpu_ticks += elapsed
                        self.busy_ticks += busy

        if physical and 0 <= physical[1] <= physical[0]:
            total, available = physical
            used = total - available
            self.memory.setdefault('baseline_used_bytes', used)
            self.memory['total_bytes'] = total
            self.memory['peak_used_bytes'] = max(self.memory.get('peak_used_bytes', 0), used)
            self.memory['minimum_available_bytes'] = min(
                self.memory.get('minimum_available_bytes', available), available)
        for label, path in self.paths.items():
            try:
                usage = shutil.disk_usage(path)
            except OSError:
                continue
            row = self.storage.setdefault(label, {'total_bytes': usage.total, 'baseline_free_bytes': usage.free,
                                                  'minimum_free_bytes': usage.free})
            row['final_free_bytes'] = usage.free
            row['minimum_free_bytes'] = min(row['minimum_free_bytes'], usage.free)

    def report(self):
        cpu_average = round(100 * self.busy_ticks / self.cpu_ticks, 1) if self.cpu_ticks else None
        cpu_peak = round(self.cpu_peak, 1) if self.cpu_peak is not None else None
        memory = dict(self.memory)
        if memory:
            memory['increase_over_baseline_bytes'] = memory['peak_used_bytes'] - memory['baseline_used_bytes']
        storage = {
            key: {**row, 'largest_free_space_drop_bytes': row['baseline_free_bytes'] - row['minimum_free_bytes']}
            for key, row in self.storage.items()
        }
        return {
            'schema': SCHEMA, 'scope': SCOPE, 'started_at_utc': self.started_at,
            'elapsed_seconds': round(self.last_sample - self.started, 2),
            'sample_interval_seconds': self.interval, 'sample_count': self.sample_count,
            'host': self.host,
            'cpu': {'observations': self.cpu_samples, 'average_percent': cpu_average,
                    'peak_percent': cpu_peak,
                    'headroom_at_peak_percent': round(100 - cpu_peak, 1) if cpu_peak is not None else None},
            'memory': memory,
            'storage': storage,
        }


def format_overview(profile):
    if not isinstance(profile, dict) or profile.get('schema') != SCHEMA:
        return ''
    values = []
    cpu = profile.get('cpu', {}).get('peak_percent')
    if isinstance(cpu, (int, float)):
        values.append(f'CPU pic {cpu:g} %')
    memory = profile.get('memory', {})
    used, total = memory.get('peak_used_bytes'), memory.get('total_bytes')
    if isinstance(used, int) and isinstance(total, int):
        values.append(f'RAM pic {used / GIB:.1f}/{total / GIB:.1f} Gio')
    disk = profile.get('storage', {}).get('repositories', {}).get('minimum_free_bytes')
    if isinstance(disk, int):
        values.append(f'disque dépôts libre au minimum {disk / GIB:.1f} Gio')
    return 'Poste entier · ' + ' · '.join(values) if values else 'Mesures du poste indisponibles'


def cli(argv=None):
    parser = argparse.ArgumentParser(description='Échantillonnage matériel du poste, sans lancer de campagne.')
    parser.add_argument('--root', type=Path, default=Path.cwd(), help='Emplacement des dépôts')
    parser.add_argument('--tool', type=Path, default=Path.cwd(), help='Emplacement des rapports')
    parser.add_argument('--seconds', type=int, default=60, help='Durée de mesure (1 à 3600 secondes)')
    args = parser.parse_args(argv)
    if not 1 <= args.seconds <= 3600:
        parser.error('--seconds doit être compris entre 1 et 3600')
    if not args.root.is_dir() or not args.tool.is_dir():
        parser.error('--root et --tool doivent désigner des répertoires existants')
    profile = HardwareProfile(args.root, args.tool)
    deadline = profile.started + args.seconds
    while (remaining := deadline - time.monotonic()) > 0:
        time.sleep(min(profile.interval, remaining))
        profile.sample()
    if profile.last_sample < deadline:
        profile.sample(force=True)
    print(json.dumps(profile.report(), indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(cli())
