"""CPU, load average, uptime, and optional thermal sensor collector."""

from pathlib import Path

from sysmon.models import CpuSampleRaw, CpuTimesRaw
from sysmon.utils.procfs import read_proc_text

DEFAULT_PROC_ROOT = Path("/proc")
DEFAULT_SYS_ROOT = Path("/sys")

_PREFERRED_HWMON_NAMES = ("coretemp", "k10temp", "zenpower", "cpu_thermal", "acpitz")
_PREFERRED_THERMAL_TYPES = ("x86_pkg_temp", "cpu-thermal", "cpu_thermal", "acpitz")


def _parse_cpu_times(label: str, fields: list[str]) -> CpuTimesRaw:
    """Parse up to 8 jiffie columns from a /proc/stat cpu line."""
    nums = [int(v) for v in fields[:8]]
    while len(nums) < 8:
        nums.append(0)
    return CpuTimesRaw(
        label=label,
        user=nums[0],
        nice=nums[1],
        system=nums[2],
        idle=nums[3],
        iowait=nums[4],
        irq=nums[5],
        softirq=nums[6],
        steal=nums[7],
    )


def _parse_millidegrees(raw: str | None) -> float | None:
    """Convert millidegree Celsius string from /sys into °C if plausible."""
    if raw is None:
        return None
    try:
        celsius = int(raw.strip()) / 1000.0
    except ValueError:
        return None
    if -50.0 <= celsius <= 150.0:
        return celsius
    return None


def read_cpu_temperature(sys_root: Path = DEFAULT_SYS_ROOT) -> float | None:
    """Read optional CPU package/core temperature in °C from /sys, or None if unavailable."""
    hwmon_dir = sys_root / "class" / "hwmon"
    if hwmon_dir.is_dir():
        candidates: list[tuple[int, float]] = []
        try:
            entries = sorted(hwmon_dir.iterdir())
        except OSError:
            entries = []
        for entry in entries:
            name_raw = read_proc_text(entry / "name")
            if name_raw is None:
                continue
            name = name_raw.strip().lower()
            if name in _PREFERRED_HWMON_NAMES:
                temp = _parse_millidegrees(read_proc_text(entry / "temp1_input"))
                if temp is not None:
                    candidates.append((_PREFERRED_HWMON_NAMES.index(name), temp))
        if candidates:
            candidates.sort(key=lambda item: item[0])
            return candidates[0][1]

    thermal_dir = sys_root / "class" / "thermal"
    if thermal_dir.is_dir():
        zone_candidates: list[tuple[int, float]] = []
        try:
            zones = sorted(thermal_dir.iterdir())
        except OSError:
            zones = []
        for zone in zones:
            if not zone.name.startswith("thermal_zone"):
                continue
            ztype_raw = read_proc_text(zone / "type")
            if ztype_raw is None:
                continue
            ztype = ztype_raw.strip().lower()
            if ztype in _PREFERRED_THERMAL_TYPES:
                temp = _parse_millidegrees(read_proc_text(zone / "temp"))
                if temp is not None:
                    zone_candidates.append((_PREFERRED_THERMAL_TYPES.index(ztype), temp))
        if zone_candidates:
            zone_candidates.sort(key=lambda item: item[0])
            return zone_candidates[0][1]

    return None


def collect_cpu(
    proc_root: Path = DEFAULT_PROC_ROOT,
    sys_root: Path = DEFAULT_SYS_ROOT,
) -> CpuSampleRaw:
    """Collect CPU times, load averages, uptime, and optional CPU temperature."""
    stat_text = read_proc_text(proc_root / "stat")
    if stat_text is None:
        raise RuntimeError(f"Unable to read {proc_root / 'stat'}")

    aggregate: CpuTimesRaw | None = None
    per_core: list[CpuTimesRaw] = []

    for line in stat_text.splitlines():
        if not line.startswith("cpu"):
            continue
        parts = line.split()
        if len(parts) < 5:
            continue
        label = parts[0]
        if label == "cpu":
            aggregate = _parse_cpu_times(label, parts[1:])
        elif label[3:].isdigit():
            per_core.append(_parse_cpu_times(label, parts[1:]))

    if aggregate is None:
        raise RuntimeError(f"Missing aggregate 'cpu' line in {proc_root / 'stat'}")

    load_text = read_proc_text(proc_root / "loadavg") or "0.0 0.0 0.0"
    load_parts = load_text.split()
    try:
        load_avg = (float(load_parts[0]), float(load_parts[1]), float(load_parts[2]))
    except (IndexError, ValueError):
        load_avg = (0.0, 0.0, 0.0)

    uptime_text = read_proc_text(proc_root / "uptime") or "0.0"
    try:
        uptime_seconds = float(uptime_text.split()[0])
    except (IndexError, ValueError):
        uptime_seconds = 0.0

    temperature = read_cpu_temperature(sys_root)

    return CpuSampleRaw(
        aggregate=aggregate,
        per_core=tuple(per_core),
        load_avg=load_avg,
        uptime_seconds=uptime_seconds,
        temperature_celsius=temperature,
    )
