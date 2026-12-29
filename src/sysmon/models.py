"""Immutable data models for raw /proc samples and computed system snapshots."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class CpuTimesRaw:
    """Raw cumulative CPU jiffies from /proc/stat."""

    label: str
    user: int
    nice: int
    system: int
    idle: int
    iowait: int
    irq: int
    softirq: int
    steal: int

    @property
    def active(self) -> int:
        """Total non-idle jiffies."""
        return self.user + self.nice + self.system + self.irq + self.softirq + self.steal

    @property
    def total(self) -> int:
        """Total jiffies across all tracked states."""
        return self.active + self.idle + self.iowait


@dataclass(frozen=True, slots=True)
class CpuSampleRaw:
    """Raw CPU, load average, uptime, and optional temperature sample."""

    aggregate: CpuTimesRaw
    per_core: tuple[CpuTimesRaw, ...]
    load_avg: tuple[float, float, float]
    uptime_seconds: float
    temperature_celsius: float | None = None


@dataclass(frozen=True, slots=True)
class MemoryRaw:
    """Raw memory and swap values in bytes from /proc/meminfo."""

    total_bytes: int
    available_bytes: int
    free_bytes: int
    buffers_bytes: int
    cached_bytes: int
    swap_total_bytes: int
    swap_free_bytes: int


@dataclass(frozen=True, slots=True)
class DiskUsage:
    """Filesystem usage for a mounted block device."""

    device: str
    mountpoint: str
    fstype: str
    total_bytes: int
    used_bytes: int
    free_bytes: int
    percent: float


@dataclass(frozen=True, slots=True)
class NetInterfaceRaw:
    """Raw cumulative network interface counters from /proc/net/dev."""

    name: str
    rx_bytes: int
    tx_bytes: int
    rx_packets: int
    tx_packets: int
    rx_errors: int
    tx_errors: int
    operstate: str = "unknown"


@dataclass(frozen=True, slots=True)
class ProcessRaw:
    """Raw per-process sample from /proc/[pid]/*."""

    pid: int
    starttime: int
    name: str
    cmdline: str
    state: str
    uid: int
    username: str
    utime: int
    stime: int
    rss_bytes: int
    threads: int


@dataclass(frozen=True, slots=True)
class RawSample:
    """Complete raw system sample at a single point in time."""

    monotonic_time: float
    wall_time: datetime
    cpu: CpuSampleRaw
    memory: MemoryRaw
    disks: tuple[DiskUsage, ...]
    network: tuple[NetInterfaceRaw, ...]
    processes: tuple[ProcessRaw, ...]


@dataclass(frozen=True, slots=True)
class CpuUsage:
    """Computed CPU utilization percentages over an interval."""

    label: str
    total_percent: float
    user_percent: float
    system_percent: float
    iowait_percent: float


@dataclass(frozen=True, slots=True)
class MemoryMetrics:
    """Computed memory and swap metrics."""

    total_bytes: int
    used_bytes: int
    available_bytes: int
    percent: float
    swap_total_bytes: int
    swap_used_bytes: int
    swap_percent: float


@dataclass(frozen=True, slots=True)
class NetMetrics:
    """Computed network interface throughput and cumulative traffic."""

    name: str
    operstate: str
    rx_bytes_per_sec: float
    tx_bytes_per_sec: float
    rx_total_bytes: int
    tx_total_bytes: int
    rx_errors: int
    tx_errors: int


@dataclass(frozen=True, slots=True)
class ProcessMetrics:
    """Computed per-process CPU% and memory% metrics."""

    pid: int
    username: str
    state: str
    cpu_percent: float
    mem_percent: float
    rss_bytes: int
    threads: int
    command: str


@dataclass(frozen=True, slots=True)
class SystemSnapshot:
    """Computed point-in-time system snapshot ready for UI or JSON rendering."""

    timestamp: datetime
    hostname: str
    uptime_seconds: float
    load_avg: tuple[float, float, float]
    cpu_total: CpuUsage
    cpu_cores: tuple[CpuUsage, ...]
    cpu_temperature_celsius: float | None
    memory: MemoryMetrics
    disks: tuple[DiskUsage, ...]
    network: tuple[NetMetrics, ...]
    top_cpu_processes: tuple[ProcessMetrics, ...]
    top_mem_processes: tuple[ProcessMetrics, ...]
