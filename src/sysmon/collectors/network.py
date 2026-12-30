"""Network interface collector reading /proc/net/dev and /sys/class/net."""

from pathlib import Path

from sysmon.models import NetInterfaceRaw
from sysmon.utils.procfs import read_proc_text

DEFAULT_PROC_ROOT = Path("/proc")
DEFAULT_SYS_ROOT = Path("/sys")


def collect_network(
    proc_root: Path = DEFAULT_PROC_ROOT,
    sys_root: Path = DEFAULT_SYS_ROOT,
    include_loopback: bool = False,
) -> tuple[NetInterfaceRaw, ...]:
    """Collect cumulative network interface statistics from /proc/net/dev."""
    text = read_proc_text(proc_root / "net" / "dev")
    if text is None:
        return ()

    interfaces: list[NetInterfaceRaw] = []
    lines = text.splitlines()
    for line in lines[2:]:
        if ":" not in line:
            continue
        iface_part, stats_part = line.split(":", 1)
        name = iface_part.strip()
        if not name or (name == "lo" and not include_loopback):
            continue

        fields = stats_part.split()
        if len(fields) < 12:
            continue
        try:
            rx_bytes = int(fields[0])
            rx_packets = int(fields[1])
            rx_errors = int(fields[2])
            tx_bytes = int(fields[8])
            tx_packets = int(fields[9])
            tx_errors = int(fields[10])
        except ValueError:
            continue

        operstate_raw = read_proc_text(sys_root / "class" / "net" / name / "operstate")
        operstate = operstate_raw.strip().lower() if operstate_raw else "unknown"

        interfaces.append(
            NetInterfaceRaw(
                name=name,
                rx_bytes=rx_bytes,
                tx_bytes=tx_bytes,
                rx_packets=rx_packets,
                tx_packets=tx_packets,
                rx_errors=rx_errors,
                tx_errors=tx_errors,
                operstate=operstate,
            )
        )

    return tuple(interfaces)
