"""JSON and NDJSON serialization for SystemSnapshot."""

import json
from typing import Any

from sysmon.models import CpuUsage, ProcessMetrics, SystemSnapshot

SCHEMA_VERSION = "1.0"


def _cpu_to_dict(cpu: CpuUsage) -> dict[str, Any]:
    return {
        "label": cpu.label,
        "total_percent": round(cpu.total_percent, 2),
        "user_percent": round(cpu.user_percent, 2),
        "system_percent": round(cpu.system_percent, 2),
        "iowait_percent": round(cpu.iowait_percent, 2),
    }


def _proc_to_dict(proc: ProcessMetrics) -> dict[str, Any]:
    return {
        "pid": proc.pid,
        "username": proc.username,
        "state": proc.state,
        "cpu_percent": round(proc.cpu_percent, 2),
        "mem_percent": round(proc.mem_percent, 2),
        "rss_bytes": proc.rss_bytes,
        "threads": proc.threads,
        "command": proc.command,
    }


def snapshot_to_dict(snapshot: SystemSnapshot) -> dict[str, Any]:
    """Convert a SystemSnapshot into a JSON-serializable dictionary."""
    return {
        "schema_version": SCHEMA_VERSION,
        "timestamp": snapshot.timestamp.isoformat(),
        "hostname": snapshot.hostname,
        "uptime_seconds": round(snapshot.uptime_seconds, 2),
        "load_avg": {
            "1m": round(snapshot.load_avg[0], 2),
            "5m": round(snapshot.load_avg[1], 2),
            "15m": round(snapshot.load_avg[2], 2),
        },
        "cpu": {
            "aggregate": _cpu_to_dict(snapshot.cpu_total),
            "per_core": [_cpu_to_dict(core) for core in snapshot.cpu_cores],
            "temperature_celsius": (
                round(snapshot.cpu_temperature_celsius, 1)
                if snapshot.cpu_temperature_celsius is not None
                else None
            ),
        },
        "memory": {
            "total_bytes": snapshot.memory.total_bytes,
            "used_bytes": snapshot.memory.used_bytes,
            "available_bytes": snapshot.memory.available_bytes,
            "percent": round(snapshot.memory.percent, 2),
        },
        "swap": {
            "total_bytes": snapshot.memory.swap_total_bytes,
            "used_bytes": snapshot.memory.swap_used_bytes,
            "percent": round(snapshot.memory.swap_percent, 2),
        },
        "disks": [
            {
                "device": disk.device,
                "mountpoint": disk.mountpoint,
                "fstype": disk.fstype,
                "total_bytes": disk.total_bytes,
                "used_bytes": disk.used_bytes,
                "free_bytes": disk.free_bytes,
                "percent": round(disk.percent, 2),
            }
            for disk in snapshot.disks
        ],
        "network": [
            {
                "interface": iface.name,
                "operstate": iface.operstate,
                "rx_bytes_per_sec": round(iface.rx_bytes_per_sec, 2),
                "tx_bytes_per_sec": round(iface.tx_bytes_per_sec, 2),
                "rx_total_bytes": iface.rx_total_bytes,
                "tx_total_bytes": iface.tx_total_bytes,
                "rx_errors": iface.rx_errors,
                "tx_errors": iface.tx_errors,
            }
            for iface in snapshot.network
        ],
        "processes": {
            "top_cpu": [_proc_to_dict(p) for p in snapshot.top_cpu_processes],
            "top_mem": [_proc_to_dict(p) for p in snapshot.top_mem_processes],
        },
    }


def snapshot_to_json(snapshot: SystemSnapshot, *, pretty: bool = False) -> str:
    """Serialize a SystemSnapshot to a JSON string."""
    indent = 2 if pretty else None
    return json.dumps(snapshot_to_dict(snapshot), indent=indent)
