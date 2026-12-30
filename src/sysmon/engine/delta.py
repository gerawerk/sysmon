"""Stateful delta calculator converting consecutive RawSamples into SystemSnapshots."""

import socket

from sysmon.models import (
    CpuTimesRaw,
    CpuUsage,
    MemoryMetrics,
    NetMetrics,
    ProcessMetrics,
    RawSample,
    SystemSnapshot,
)
from sysmon.utils.procfs import get_clk_tck


def _clamp_percent(value: float) -> float:
    return max(0.0, min(100.0, value))


def _compute_cpu_usage(prev: CpuTimesRaw | None, curr: CpuTimesRaw) -> CpuUsage:
    if prev is None:
        return CpuUsage(
            label=curr.label,
            total_percent=0.0,
            user_percent=0.0,
            system_percent=0.0,
            iowait_percent=0.0,
        )

    total_delta = curr.total - prev.total
    if total_delta <= 0:
        return CpuUsage(
            label=curr.label,
            total_percent=0.0,
            user_percent=0.0,
            system_percent=0.0,
            iowait_percent=0.0,
        )

    active_delta = max(0, curr.active - prev.active)
    user_delta = max(0, (curr.user + curr.nice) - (prev.user + prev.nice))
    curr_sys = curr.system + curr.irq + curr.softirq
    prev_sys = prev.system + prev.irq + prev.softirq
    sys_delta = max(0, curr_sys - prev_sys)
    iowait_delta = max(0, curr.iowait - prev.iowait)

    return CpuUsage(
        label=curr.label,
        total_percent=_clamp_percent((active_delta / total_delta) * 100.0),
        user_percent=_clamp_percent((user_delta / total_delta) * 100.0),
        system_percent=_clamp_percent((sys_delta / total_delta) * 100.0),
        iowait_percent=_clamp_percent((iowait_delta / total_delta) * 100.0),
    )


class MetricsEngine:
    """Computes CPU, network, and process deltas from consecutive RawSamples."""

    def __init__(
        self,
        clk_tck: int | None = None,
        hostname: str | None = None,
        top_n: int = 8,
    ) -> None:
        self._clk_tck = clk_tck if clk_tck is not None else get_clk_tck()
        self._hostname = hostname if hostname is not None else socket.gethostname()
        self._top_n = top_n
        self._prev: RawSample | None = None

    def update(self, sample: RawSample) -> SystemSnapshot:
        """Compute a SystemSnapshot from the new sample and previous state."""
        prev = self._prev
        dt = (sample.monotonic_time - prev.monotonic_time) if prev is not None else 0.0

        cpu_total = _compute_cpu_usage(
            prev.cpu.aggregate if prev is not None else None,
            sample.cpu.aggregate,
        )

        prev_cores = {core.label: core for core in prev.cpu.per_core} if prev is not None else {}
        cpu_cores = tuple(
            _compute_cpu_usage(prev_cores.get(core.label), core) for core in sample.cpu.per_core
        )

        mem = sample.memory
        mem_used = max(0, mem.total_bytes - mem.available_bytes)
        mem_pct = (
            _clamp_percent((mem_used / mem.total_bytes) * 100.0) if mem.total_bytes > 0 else 0.0
        )
        swap_used = max(0, mem.swap_total_bytes - mem.swap_free_bytes)
        swap_pct = (
            _clamp_percent((swap_used / mem.swap_total_bytes) * 100.0)
            if mem.swap_total_bytes > 0
            else 0.0
        )
        memory_metrics = MemoryMetrics(
            total_bytes=mem.total_bytes,
            used_bytes=mem_used,
            available_bytes=mem.available_bytes,
            percent=mem_pct,
            swap_total_bytes=mem.swap_total_bytes,
            swap_used_bytes=swap_used,
            swap_percent=swap_pct,
        )

        prev_nets = {iface.name: iface for iface in prev.network} if prev is not None else {}
        net_metrics: list[NetMetrics] = []
        for iface in sample.network:
            prev_iface = prev_nets.get(iface.name)
            if prev_iface is not None and dt > 0.0:
                rx_delta = max(0, iface.rx_bytes - prev_iface.rx_bytes)
                tx_delta = max(0, iface.tx_bytes - prev_iface.tx_bytes)
                rx_bps = rx_delta / dt
                tx_bps = tx_delta / dt
            else:
                rx_bps = 0.0
                tx_bps = 0.0
            net_metrics.append(
                NetMetrics(
                    name=iface.name,
                    operstate=iface.operstate,
                    rx_bytes_per_sec=rx_bps,
                    tx_bytes_per_sec=tx_bps,
                    rx_total_bytes=iface.rx_bytes,
                    tx_total_bytes=iface.tx_bytes,
                    rx_errors=iface.rx_errors,
                    tx_errors=iface.tx_errors,
                )
            )

        prev_procs = {(p.pid, p.starttime): p for p in prev.processes} if prev is not None else {}
        proc_metrics: list[ProcessMetrics] = []
        for proc in sample.processes:
            prev_proc = prev_procs.get((proc.pid, proc.starttime))
            if prev_proc is not None and dt > 0.0 and self._clk_tck > 0:
                tick_delta = max(0, (proc.utime + proc.stime) - (prev_proc.utime + prev_proc.stime))
                # Irix mode: 100% = 1 full CPU core; multi-core processes can exceed 100%.
                cpu_pct = max(0.0, ((tick_delta / self._clk_tck) / dt) * 100.0)
            else:
                cpu_pct = 0.0

            proc_mem_pct = (
                _clamp_percent((proc.rss_bytes / mem.total_bytes) * 100.0)
                if mem.total_bytes > 0
                else 0.0
            )
            proc_metrics.append(
                ProcessMetrics(
                    pid=proc.pid,
                    username=proc.username,
                    state=proc.state,
                    cpu_percent=cpu_pct,
                    mem_percent=proc_mem_pct,
                    rss_bytes=proc.rss_bytes,
                    threads=proc.threads,
                    command=proc.cmdline,
                )
            )

        top_cpu = tuple(
            sorted(
                proc_metrics,
                key=lambda p: (-p.cpu_percent, -p.mem_percent, p.pid),
            )[: self._top_n]
        )
        top_mem = tuple(
            sorted(
                proc_metrics,
                key=lambda p: (-p.mem_percent, -p.cpu_percent, p.pid),
            )[: self._top_n]
        )

        self._prev = sample
        return SystemSnapshot(
            timestamp=sample.wall_time,
            hostname=self._hostname,
            uptime_seconds=sample.cpu.uptime_seconds,
            load_avg=sample.cpu.load_avg,
            cpu_total=cpu_total,
            cpu_cores=cpu_cores,
            cpu_temperature_celsius=sample.cpu.temperature_celsius,
            memory=memory_metrics,
            disks=sample.disks,
            network=tuple(net_metrics),
            top_cpu_processes=top_cpu,
            top_mem_processes=top_mem,
        )
