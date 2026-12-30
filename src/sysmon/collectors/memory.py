"""Memory and swap collector reading /proc/meminfo."""

from pathlib import Path

from sysmon.models import MemoryRaw
from sysmon.utils.procfs import read_proc_text

DEFAULT_PROC_ROOT = Path("/proc")


def collect_memory(proc_root: Path = DEFAULT_PROC_ROOT) -> MemoryRaw:
    """Collect RAM and swap usage in bytes from /proc/meminfo."""
    text = read_proc_text(proc_root / "meminfo")
    if text is None:
        raise RuntimeError(f"Unable to read {proc_root / 'meminfo'}")

    fields: dict[str, int] = {}
    for line in text.splitlines():
        if ":" not in line:
            continue
        key, rest = line.split(":", 1)
        parts = rest.strip().split()
        if not parts:
            continue
        try:
            # /proc/meminfo values are in KiB
            fields[key] = int(parts[0]) * 1024
        except ValueError:
            continue

    total = fields.get("MemTotal", 0)
    free = fields.get("MemFree", 0)
    buffers = fields.get("Buffers", 0)
    cached = fields.get("Cached", 0)
    sreclaimable = fields.get("SReclaimable", 0)

    if "MemAvailable" in fields:
        available = fields["MemAvailable"]
    else:
        available = min(total, free + buffers + cached + sreclaimable)

    return MemoryRaw(
        total_bytes=total,
        available_bytes=available,
        free_bytes=free,
        buffers_bytes=buffers,
        cached_bytes=cached,
        swap_total_bytes=fields.get("SwapTotal", 0),
        swap_free_bytes=fields.get("SwapFree", 0),
    )
