"""Unit tests for responsive Rich UI layout and key handling."""

import threading
from datetime import datetime, timezone

from rich.console import Console

from sysmon.config import UIState
from sysmon.models import (
    CpuUsage,
    DiskUsage,
    MemoryMetrics,
    NetMetrics,
    ProcessMetrics,
    SystemSnapshot,
)
from sysmon.ui.app import _handle_key, _record_history
from sysmon.ui.layout import render_snapshot


def _sample_snapshot() -> SystemSnapshot:
    return SystemSnapshot(
        timestamp=datetime(2026, 12, 31, 12, 0, 0, tzinfo=timezone.utc),
        hostname="arch-box",
        uptime_seconds=7200.0,
        load_avg=(0.5, 0.4, 0.3),
        cpu_total=CpuUsage("cpu", 45.0, 30.0, 10.0, 5.0),
        cpu_cores=(
            CpuUsage("cpu0", 50.0, 35.0, 10.0, 5.0),
            CpuUsage("cpu1", 40.0, 25.0, 10.0, 5.0),
        ),
        cpu_temperature_celsius=55.0,
        memory=MemoryMetrics(16 * 1024**3, 8 * 1024**3, 8 * 1024**3, 50.0, 0, 0, 0.0),
        disks=(
            DiskUsage(
                "/dev/nvme0n1p2", "/", "ext4", 100 * 1024**3, 40 * 1024**3, 60 * 1024**3, 40.0
            ),
        ),
        network=(
            NetMetrics("wlan0", "up", 1024.0, 512.0, 10000, 5000, 0, 0),
            NetMetrics("eth0", "down", 0.0, 0.0, 0, 0, 0, 0),
        ),
        top_cpu_processes=(
            ProcessMetrics(101, "gera21", "R", 142.5, 3.2, 256 * 1024**2, 4, "python worker.py"),
        ),
        top_mem_processes=(
            ProcessMetrics(101, "gera21", "R", 142.5, 3.2, 256 * 1024**2, 4, "python worker.py"),
        ),
    )


def _render_to_str(width: int, no_color: bool, state: UIState) -> str:
    console = Console(width=width, no_color=no_color, force_terminal=False)
    with console.capture() as capture:
        console.print(
            render_snapshot(
                _sample_snapshot(),
                state,
                interactive=True,
                no_color=no_color,
                width=width,
            )
        )
    return capture.get()


def test_layout_hides_inactive_net_by_default_and_toggles() -> None:
    snap = _sample_snapshot()
    state = UIState()
    _record_history(state, snap)

    wide_out = _render_to_str(width=130, no_color=True, state=state)
    assert "Network (1 hidden)" in wide_out
    assert "wlan0" in wide_out
    assert "eth0" not in wide_out
    assert "142.5%" in wide_out
    assert "CPU% ▼" in wide_out

    stop = threading.Event()
    assert _handle_key("n", state, stop) is True
    assert state.show_inactive_net is True
    wide_all = _render_to_str(width=130, no_color=True, state=state)
    assert "eth0" in wide_all


def test_layout_narrow_stacks_cleanly() -> None:
    state = UIState()
    narrow_out = _render_to_str(width=80, no_color=False, state=state)
    assert "sysmon" in narrow_out
    assert "Top 8 by CPU" in narrow_out
    assert "Top 8 by Memory" in narrow_out
