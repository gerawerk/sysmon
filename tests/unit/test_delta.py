"""Unit tests for MetricsEngine delta calculations."""

from datetime import datetime, timezone

import pytest

from sysmon.engine.delta import MetricsEngine
from sysmon.models import (
    CpuSampleRaw,
    CpuTimesRaw,
    MemoryRaw,
    NetInterfaceRaw,
    ProcessRaw,
    RawSample,
)


def _sample(
    mono: float,
    cpu_user: int,
    cpu_idle: int,
    rx: int,
    tx: int,
    procs: tuple[ProcessRaw, ...],
) -> RawSample:
    return RawSample(
        monotonic_time=mono,
        wall_time=datetime(2026, 12, 31, 12, 0, 0, tzinfo=timezone.utc),
        cpu=CpuSampleRaw(
            aggregate=CpuTimesRaw("cpu", cpu_user, 0, 0, cpu_idle, 0, 0, 0, 0),
            per_core=(CpuTimesRaw("cpu0", cpu_user, 0, 0, cpu_idle, 0, 0, 0, 0),),
            load_avg=(0.5, 0.4, 0.3),
            uptime_seconds=1000.0,
            temperature_celsius=48.5,
        ),
        memory=MemoryRaw(
            total_bytes=1000,
            available_bytes=400,
            free_bytes=200,
            buffers_bytes=100,
            cached_bytes=100,
            swap_total_bytes=500,
            swap_free_bytes=250,
        ),
        disks=(),
        network=(NetInterfaceRaw("eth0", rx, tx, 10, 10, 0, 0, "up"),),
        processes=procs,
    )


def test_delta_engine_cpu_net_and_irix_process_cpu() -> None:
    engine = MetricsEngine(clk_tck=100, hostname="test-host", top_n=8)

    p1_t0 = ProcessRaw(10, 100, "worker", "worker", "R", 0, "root", 100, 0, 200, 4)
    p2_t0 = ProcessRaw(20, 200, "reused", "old", "S", 0, "root", 500, 0, 100, 1)
    s0 = _sample(10.0, 100, 900, 1000, 500, (p1_t0, p2_t0))

    snap0 = engine.update(s0)
    assert snap0.cpu_total.total_percent == 0.0
    assert snap0.network[0].rx_bytes_per_sec == 0.0
    assert snap0.memory.percent == pytest.approx(60.0)
    assert snap0.memory.swap_percent == pytest.approx(50.0)
    assert snap0.cpu_temperature_celsius == pytest.approx(48.5)

    # 1 second later:
    # - CPU: +50 user, +50 idle -> 50% total
    # - Net: +2048 rx, +1024 tx -> 2048 B/s, 1024 B/s
    # - p1: +250 ticks at CLK_TCK=100 over 1s -> 250.0% (Irix multi-core >100%)
    # - p2: same PID 20 but different starttime (999) -> treated as new -> 0.0%
    p1_t1 = ProcessRaw(10, 100, "worker", "worker", "R", 0, "root", 350, 0, 200, 4)
    p2_t1 = ProcessRaw(20, 999, "reused", "new", "R", 0, "root", 20, 0, 500, 1)
    s1 = _sample(11.0, 150, 950, 3048, 1524, (p1_t1, p2_t1))

    snap1 = engine.update(s1)
    assert snap1.cpu_total.total_percent == pytest.approx(50.0)
    assert snap1.network[0].rx_bytes_per_sec == pytest.approx(2048.0)
    assert snap1.network[0].tx_bytes_per_sec == pytest.approx(1024.0)
    assert snap1.top_cpu_processes[0].pid == 10
    assert snap1.top_cpu_processes[0].cpu_percent == pytest.approx(250.0)
    assert snap1.top_mem_processes[0].pid == 20
    assert snap1.top_mem_processes[0].cpu_percent == 0.0
