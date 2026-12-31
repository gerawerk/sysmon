"""Rich layout and panel builders for SystemSnapshot."""

from rich import box
from rich.console import Group, RenderableType
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from sysmon.config import UIState
from sysmon.models import ProcessMetrics, SystemSnapshot
from sysmon.utils.formatters import (
    format_bytes,
    format_duration,
    format_percent,
    format_rate,
    make_bar,
    truncate_text,
)


def _percent_style(percent: float, no_color: bool) -> str:
    if no_color:
        return ""
    if percent >= 85.0:
        return "bold red"
    if percent >= 60.0:
        return "yellow"
    return "green"


def _build_header(snapshot: SystemSnapshot, state: UIState, no_color: bool) -> Panel:
    load = f"{snapshot.load_avg[0]:.2f} {snapshot.load_avg[1]:.2f} {snapshot.load_avg[2]:.2f}"
    temp_str = (
        f"  |  Temp: {snapshot.cpu_temperature_celsius:.1f}°C"
        if snapshot.cpu_temperature_celsius is not None
        else ""
    )
    paused_str = "  [PAUSED]" if state.paused else ""
    ts_str = snapshot.timestamp.astimezone().strftime("%H:%M:%S")

    text = Text()
    text.append("sysmon", style="" if no_color else "bold cyan")
    text.append(f"  |  {snapshot.hostname}")
    text.append(f"  |  Up: {format_duration(snapshot.uptime_seconds)}")
    text.append(f"  |  Load: {load}{temp_str}")
    text.append(f"  |  {ts_str}")
    if paused_str:
        text.append(paused_str, style="" if no_color else "bold yellow")
    return Panel(text, box=box.ROUNDED, padding=(0, 1))


def _build_cpu_memory_row(snapshot: SystemSnapshot, state: UIState, no_color: bool) -> Table:
    grid = Table.grid(expand=True)
    grid.add_column(ratio=1)
    grid.add_column(ratio=1)

    # CPU panel
    cpu = snapshot.cpu_total
    cpu_table = Table.grid(expand=True, padding=(0, 1))
    cpu_table.add_column(width=8)
    cpu_table.add_column(width=20)
    cpu_table.add_column(width=8, justify="right")
    cpu_table.add_column(ratio=1)

    cpu_style = _percent_style(cpu.total_percent, no_color)
    cpu_table.add_row(
        Text("Total", style="" if no_color else "bold"),
        Text(make_bar(cpu.total_percent, 18), style=cpu_style),
        Text(format_percent(cpu.total_percent), style=cpu_style),
        Text(
            f"usr {cpu.user_percent:.1f}%  "
            f"sys {cpu.system_percent:.1f}%  "
            f"io {cpu.iowait_percent:.1f}%",
            style="" if no_color else "dim",
        ),
    )

    if state.show_per_core and snapshot.cpu_cores:
        core_line = Text()
        for idx, core in enumerate(snapshot.cpu_cores):
            if idx > 0 and idx % 4 == 0:
                core_line.append("\n")
            c_style = _percent_style(core.total_percent, no_color)
            core_line.append(f"{core.label:<5} ")
            core_line.append(f"{core.total_percent:5.1f}%  ", style=c_style)
        cpu_panel_body: RenderableType = Group(cpu_table, core_line)
    else:
        cpu_panel_body = cpu_table

    cpu_panel = Panel(cpu_panel_body, title="CPU", box=box.ROUNDED, padding=(0, 1))

    # Memory & Swap panel
    mem = snapshot.memory
    mem_table = Table.grid(expand=True, padding=(0, 1))
    mem_table.add_column(width=6)
    mem_table.add_column(width=20)
    mem_table.add_column(width=8, justify="right")
    mem_table.add_column(ratio=1, justify="right")

    mem_style = _percent_style(mem.percent, no_color)
    mem_table.add_row(
        Text("RAM", style="" if no_color else "bold"),
        Text(make_bar(mem.percent, 18), style=mem_style),
        Text(format_percent(mem.percent), style=mem_style),
        Text(f"{format_bytes(mem.used_bytes)} / {format_bytes(mem.total_bytes)}"),
    )
    swap_style = _percent_style(mem.swap_percent, no_color)
    swap_detail = (
        f"{format_bytes(mem.swap_used_bytes)} / {format_bytes(mem.swap_total_bytes)}"
        if mem.swap_total_bytes > 0
        else "disabled"
    )
    mem_table.add_row(
        Text("Swap", style="" if no_color else "bold"),
        Text(make_bar(mem.swap_percent, 18), style=swap_style),
        Text(format_percent(mem.swap_percent), style=swap_style),
        Text(swap_detail),
    )
    mem_panel = Panel(mem_table, title="Memory", box=box.ROUNDED, padding=(0, 1))

    grid.add_row(cpu_panel, mem_panel)
    return grid


def _build_disk_net_row(snapshot: SystemSnapshot, no_color: bool) -> Table:
    grid = Table.grid(expand=True)
    grid.add_column(ratio=1)
    grid.add_column(ratio=1)

    disk_table = Table(box=None, expand=True, pad_edge=False)
    disk_table.add_column("Mount", no_wrap=True)
    disk_table.add_column("FS", width=7)
    disk_table.add_column("Used / Total", justify="right")
    disk_table.add_column("Use%", justify="right", width=7)

    for disk in snapshot.disks[:6]:
        d_style = _percent_style(disk.percent, no_color)
        disk_table.add_row(
            truncate_text(disk.mountpoint, 20),
            disk.fstype,
            f"{format_bytes(disk.used_bytes)} / {format_bytes(disk.total_bytes)}",
            Text(format_percent(disk.percent), style=d_style),
        )
    if not snapshot.disks:
        disk_table.add_row("-", "-", "No mounted block devices", "-")

    net_table = Table(box=None, expand=True, pad_edge=False)
    net_table.add_column("Iface", no_wrap=True)
    net_table.add_column("State", width=6)
    net_table.add_column("RX/s", justify="right")
    net_table.add_column("TX/s", justify="right")
    net_table.add_column("Total RX / TX", justify="right")

    for iface in snapshot.network[:6]:
        net_table.add_row(
            truncate_text(iface.name, 12),
            iface.operstate[:5],
            format_rate(iface.rx_bytes_per_sec),
            format_rate(iface.tx_bytes_per_sec),
            f"{format_bytes(iface.rx_total_bytes)} / {format_bytes(iface.tx_total_bytes)}",
        )
    if not snapshot.network:
        net_table.add_row("-", "-", "-", "-", "No active interfaces")

    grid.add_row(
        Panel(disk_table, title="Disks", box=box.ROUNDED, padding=(0, 1)),
        Panel(net_table, title="Network", box=box.ROUNDED, padding=(0, 1)),
    )
    return grid


def _build_process_table(
    title: str,
    processes: tuple[ProcessMetrics, ...],
    active: bool,
    no_color: bool,
) -> Panel:
    table = Table(box=None, expand=True, pad_edge=False)
    table.add_column("PID", justify="right", width=7)
    table.add_column("USER", width=10, no_wrap=True)
    table.add_column("S", width=2, justify="center")
    table.add_column("CPU%", justify="right", width=7)
    table.add_column("MEM%", justify="right", width=6)
    table.add_column("RSS", justify="right", width=9)
    table.add_column("COMMAND", ratio=1, no_wrap=True)

    for proc in processes:
        cpu_style = _percent_style(min(100.0, proc.cpu_percent), no_color)
        table.add_row(
            str(proc.pid),
            truncate_text(proc.username, 10),
            proc.state,
            Text(format_percent(proc.cpu_percent), style=cpu_style),
            format_percent(proc.mem_percent),
            format_bytes(proc.rss_bytes),
            truncate_text(proc.command, 36),
        )

    border_style = "" if (no_color or not active) else "cyan"
    return Panel(table, title=title, box=box.ROUNDED, border_style=border_style, padding=(0, 1))


def _build_processes_row(snapshot: SystemSnapshot, state: UIState, no_color: bool) -> Table:
    grid = Table.grid(expand=True)
    grid.add_column(ratio=1)
    grid.add_column(ratio=1)
    grid.add_row(
        _build_process_table(
            "Top 8 by CPU",
            snapshot.top_cpu_processes,
            active=(state.sort_by == "cpu"),
            no_color=no_color,
        ),
        _build_process_table(
            "Top 8 by Memory",
            snapshot.top_mem_processes,
            active=(state.sort_by == "mem"),
            no_color=no_color,
        ),
    )
    return grid


def _build_footer(state: UIState, no_color: bool) -> Text:
    text = Text()
    text.append(
        f" [q] Quit  [p/Space] {'Resume' if state.paused else 'Pause'}  "
        f"[t] Cores  [+/-] Interval ({state.interval:.1f}s)  [?] Help",
        style="" if no_color else "dim",
    )
    if state.show_help:
        text.append(
            "\n [c]/[m] Highlight CPU/Mem  |  CPU% uses Irix mode (>100% on multi-core)",
            style="" if no_color else "dim",
        )
    return text


def render_snapshot(
    snapshot: SystemSnapshot,
    state: UIState,
    *,
    interactive: bool = True,
    no_color: bool = False,
) -> Group:
    """Build the complete Rich renderable tree for a SystemSnapshot."""
    parts: list[RenderableType] = [
        _build_header(snapshot, state, no_color),
        _build_cpu_memory_row(snapshot, state, no_color),
        _build_disk_net_row(snapshot, no_color),
        _build_processes_row(snapshot, state, no_color),
    ]
    if interactive:
        parts.append(_build_footer(state, no_color))
    return Group(*parts)
