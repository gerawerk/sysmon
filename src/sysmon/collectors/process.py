"""Process collector reading /proc/[pid]/stat, statm, and cmdline."""

from pathlib import Path

from sysmon.models import ProcessRaw
from sysmon.utils.procfs import (
    get_page_size,
    read_proc_bytes,
    read_proc_text,
    resolve_username,
)

DEFAULT_PROC_ROOT = Path("/proc")


def _parse_single_process(entry: Path, pid: int, page_size: int) -> ProcessRaw | None:
    """Parse a single /proc/[pid] directory, returning None if process vanished/inaccessible."""
    stat_text = read_proc_text(entry / "stat")
    if stat_text is None:
        return None

    try:
        lparen = stat_text.index("(")
        rparen = stat_text.rindex(")")
    except ValueError:
        return None

    comm = stat_text[lparen + 1 : rparen]
    rest = stat_text[rparen + 2 :].split()
    # rest[0] is field 3 (state); utime=14 -> idx 11, stime=15 -> idx 12,
    # num_threads=20 -> idx 17, starttime=22 -> idx 19
    if len(rest) < 20:
        return None

    try:
        state = rest[0]
        utime = int(rest[11])
        stime = int(rest[12])
        threads = int(rest[17])
        starttime = int(rest[19])
    except ValueError:
        return None

    rss_bytes = 0
    statm_text = read_proc_text(entry / "statm")
    if statm_text is not None:
        statm_parts = statm_text.split()
        if len(statm_parts) >= 2:
            try:
                rss_bytes = int(statm_parts[1]) * page_size
            except ValueError:
                rss_bytes = 0

    cmdline_raw = read_proc_bytes(entry / "cmdline")
    if cmdline_raw:
        cmdline = cmdline_raw.replace(b"\x00", b" ").decode("utf-8", errors="replace").strip()
    else:
        cmdline = ""
    if not cmdline:
        cmdline = f"[{comm}]"

    try:
        uid = entry.stat().st_uid
    except OSError:
        uid = -1
    username = resolve_username(uid) if uid >= 0 else "unknown"

    return ProcessRaw(
        pid=pid,
        starttime=starttime,
        name=comm,
        cmdline=cmdline,
        state=state,
        uid=uid,
        username=username,
        utime=utime,
        stime=stime,
        rss_bytes=rss_bytes,
        threads=threads,
    )


def collect_processes(
    proc_root: Path = DEFAULT_PROC_ROOT,
    page_size: int | None = None,
) -> tuple[ProcessRaw, ...]:
    """Collect raw snapshots for all currently visible processes in /proc."""
    effective_page_size = page_size if page_size is not None else get_page_size()
    processes: list[ProcessRaw] = []

    try:
        entries = list(proc_root.iterdir())
    except OSError:
        return ()

    for entry in entries:
        if not entry.name.isdigit():
            continue
        pid = int(entry.name)
        proc = _parse_single_process(entry, pid, effective_page_size)
        if proc is not None:
            processes.append(proc)

    return tuple(processes)
