"""Collector package aggregating all /proc and /sys metric collectors."""

import time
from datetime import datetime, timezone
from pathlib import Path

from sysmon.collectors.cpu import collect_cpu
from sysmon.collectors.disk import collect_disks
from sysmon.collectors.memory import collect_memory
from sysmon.collectors.network import collect_network
from sysmon.collectors.process import collect_processes
from sysmon.models import RawSample


class SystemCollector:
    """Stateless coordinator that reads a complete RawSample from /proc and /sys."""

    def __init__(
        self,
        proc_root: Path = Path("/proc"),
        sys_root: Path = Path("/sys"),
        include_loopback: bool = False,
    ) -> None:
        self._proc_root = proc_root
        self._sys_root = sys_root
        self._include_loopback = include_loopback

    def sample(self) -> RawSample:
        """Capture a complete raw system sample at the current instant."""
        mono = time.monotonic()
        wall = datetime.now(timezone.utc)
        return RawSample(
            monotonic_time=mono,
            wall_time=wall,
            cpu=collect_cpu(self._proc_root, self._sys_root),
            memory=collect_memory(self._proc_root),
            disks=collect_disks(self._proc_root),
            network=collect_network(
                self._proc_root,
                self._sys_root,
                include_loopback=self._include_loopback,
            ),
            processes=collect_processes(self._proc_root),
        )


__all__ = [
    "SystemCollector",
    "collect_cpu",
    "collect_disks",
    "collect_memory",
    "collect_network",
    "collect_processes",
]
