"""Responsive Rich layout and panel builders for SystemSnapshot."""

from rich import box
from rich.console import Group, RenderableType
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from sysmon.config import UIState
from sysmon.models import CpuUsage, NetMetrics, ProcessMetrics, SystemSnapshot
from sysmon.utils.formatters import (
    format_bytes,
    format_duration,
    format_percent,
    format_rate,
    make_bar,
    make_sparkline,
    truncate_text,
)

_WIDE_BREAKPOINT = 110


def _percent_style(percent: float, no_color: bool) -> str:
    if no_color:
        return ""
    if percent >= 85.0:
        return "bold red"
    if percent >= 60.0:
        return "yellow"
    return "green"


def _border_style(no_color: bool, *, active: bool = False) -> str:
    if no_color:
        return ""
    return "cyan" if active else "bright_black"


def _state_style(proc_state: str, no_color: bool) -> str:
    if no_color:
        return ""
    if proc_state == "R":
        return "bold green"
    if proc_state == "D":
        return "bold red"
    if proc_state == "Z":
        return "magenta"
    return "dim"


def _make_segmented_cpu_bar(cpu: CpuUsage, width: int, no_color: bool) -> Text:
    """Build an htop-style segmented CPU bar (user/system/iowait/idle)."""
    if no_color:
        return Text(make_bar(cpu.total_percent, width, ascii_only=True))

    usr_w = round((max(0.0, min(100.0, cpu.user_percent)) / 100.0) * width)
    sys_w = round((max(0.0, min(100.0, cpu.system_percent)) / 100.0) * width)
    io_w = round((max(0.0, min(100.0, cpu.iowait_percent)) / 100.0) * width)
    total_w = min(width, usr_w + sys_w + io_w)
    # Trim overflow proportionally from iowait -> sys -> usr
    overflow = (usr_w + sys_w + io_w) - total_w
    if overflow > 0:
        cut = min(io_w, overflow)
        io_w -= cut
        overflow -= cut
    if overflow > 0:
        cut = min(sys_w, overflow)
        sys_w -= cut
        overflow -= cut
    if overflow > 0:
        usr_w = max(0, usr_w - overflow)

    idle_w = max(0, width - (usr_w + sys_w + io_w))
    bar = Text()
    if usr_w > 0:
        bar.append("█" * usr_w, style="green")
    if sys_w > 0:
        bar.append("█" * sys_w, style="red")
    if io_w > 0:
        bar.append("█" * io_w, style="yellow")
    if idle_w > 0:
        bar.append("░" * idle_w, style="bright_black")
    return bar


def _make_usage_bar(percent: float, width: int, no_color: bool) -> Text:
    """Build a threshold-colored usage bar with ASCII fallback when no_color=True."""
    if no_color:
        return Text(make_bar(percent, width, ascii_only=True))
    clamped = max(0.0, min(100.0, percent))
    filled = round((clamped / 100.0) * width)
    empty = max(0, width - filled)
    bar = Text()
    if filled > 0:
        bar.append("█" * filled, style=_percent_style(clamped, no_color=False))
    if empty > 0:
        bar.append("░" * empty, style="bright_black")
    return bar


def _build_header(snapshot: SystemSnapshot, state: UIState, no_color: bool) -> Panel:
    load = f"{snapshot.load_avg[0]:.2f} {snapshot.load_avg[1]:.2f} {snapshot.load_avg[2]:.2f}"
    temp_str = (
        f"  |  Temp: {snapshot.cpu_temperature_celsius:.1f}°C"
        if snapshot.cpu_temperature_celsius is not None
        else ""
    )
    ts_str = snapshot.timestamp.astimezone().strftime("%H:%M:%S")

    text = Text()
    text.append("sysmon", style="" if no_color else "bold cyan")
    text.append(f"  |  {snapshot.hostname}")
    text.append(f"  |  Up: {format_duration(snapshot.uptime_seconds)}")
    text.append(f"  |  Load: {load}{temp_str}")
    text.append(f"  |  {ts_str}")
    if state.paused:
        text.append("  [PAUSED]", style="" if no_color else "bold yellow")
    return Panel(text, box=box.ROUNDED, border_style=_border_style(no_color), padding=(0, 1))


def _build_cpu_panel(
    snapshot: SystemSnapshot,
    state: UIState,
    panel_width: int,
    no_color: bool,
) -> Panel:
    cpu = snapshot.cpu_total
    bar_w = 18 if panel_width >= 54 else 12
    cpu_table = Table.grid(expand=True, padding=(0, 1))
    cpu_table.add_column(width=6)
    cpu_table.add_column(width=bar_w + 2)
    cpu_table.add_column(width=7, justify="right")
    cpu_table.add_column(ratio=1)

    cpu_style = _percent_style(cpu.total_percent, no_color)
    cpu_table.add_row(
        Text("Total", style="" if no_color else "bold"),
        _make_segmented_cpu_bar(cpu, bar_w, no_color),
        Text(format_percent(cpu.total_percent), style=cpu_style),
        Text(
            f"usr {cpu.user_percent:.1f}%  "
            f"sys {cpu.system_percent:.1f}%  "
            f"io {cpu.iowait_percent:.1f}%",
            style="" if no_color else "dim",
        ),
    )

    body_parts: list[RenderableType] = [cpu_table]

    spark_w = max(12, min(36, panel_width - 18))
    spark = make_sparkline(state.cpu_history, width=spark_w, max_value=100.0)
    hist_line = Text()
    hist_line.append("Trend ", style="" if no_color else "dim")
    hist_line.append(spark, style="" if no_color else "cyan")
    body_parts.append(hist_line)

    if state.show_per_core and snapshot.cpu_cores:
        cores_per_row = max(2, (panel_width - 4) // 14)
        core_line = Text()
        for idx, core in enumerate(snapshot.cpu_cores):
            if idx > 0 and idx % cores_per_row == 0:
                core_line.append("\n")
            c_style = _percent_style(core.total_percent, no_color)
            core_line.append(f"{core.label:<5} ", style="" if no_color else "dim")
            core_line.append(f"{core.total_percent:5.1f}%  ", style=c_style)
        body_parts.append(core_line)

    return Panel(
        Group(*body_parts),
        title="CPU",
        box=box.ROUNDED,
        border_style=_border_style(no_color),
        padding=(0, 1),
    )


def _build_memory_panel(
    snapshot: SystemSnapshot,
    panel_width: int,
    no_color: bool,
) -> Panel:
    mem = snapshot.memory
    bar_w = 18 if panel_width >= 54 else 12
    mem_table = Table.grid(expand=True, padding=(0, 1))
    mem_table.add_column(width=5)
    mem_table.add_column(width=bar_w + 2)
    mem_table.add_column(width=7, justify="right")
    mem_table.add_column(ratio=1, justify="right")

    mem_style = _percent_style(mem.percent, no_color)
    mem_table.add_row(
        Text("RAM", style="" if no_color else "bold"),
        _make_usage_bar(mem.percent, bar_w, no_color),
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
        _make_usage_bar(mem.swap_percent, bar_w, no_color),
        Text(format_percent(mem.swap_percent), style=swap_style),
        Text(swap_detail),
    )

    avail_line = Text(
        f"Available: {format_bytes(mem.available_bytes)}",
        style="" if no_color else "dim",
    )
    return Panel(
        Group(mem_table, avail_line),
        title="Memory",
        box=box.ROUNDED,
        border_style=_border_style(no_color),
        padding=(0, 1),
    )


def _build_disks_panel(
    snapshot: SystemSnapshot,
    panel_width: int,
    no_color: bool,
) -> Panel:
    disk_table = Table(box=None, expand=True, pad_edge=False)
    mount_w = max(10, panel_width - 36)
    disk_table.add_column("Mount", no_wrap=True, max_width=mount_w)
    disk_table.add_column("FS", width=6, no_wrap=True)
    disk_table.add_column("Used / Total", justify="right", no_wrap=True)
    disk_table.add_column("Use%", justify="right", width=6, no_wrap=True)

    for disk in snapshot.disks[:6]:
        d_style = _percent_style(disk.percent, no_color)
        disk_table.add_row(
            truncate_text(disk.mountpoint, mount_w),
            disk.fstype,
            f"{format_bytes(disk.used_bytes)} / {format_bytes(disk.total_bytes)}",
            Text(format_percent(disk.percent), style=d_style),
        )
    if not snapshot.disks:
        disk_table.add_row("-", "-", "No mounted block devices", "-")

    return Panel(
        disk_table,
        title="Disks",
        box=box.ROUNDED,
        border_style=_border_style(no_color),
        padding=(0, 1),
    )


def _filter_network(
    interfaces: tuple[NetMetrics, ...],
    show_inactive: bool,
) -> tuple[list[NetMetrics], int]:
    if show_inactive:
        return list(interfaces), 0
    active: list[NetMetrics] = []
    hidden = 0
    for iface in interfaces:
        is_active = (
            iface.operstate == "up" or iface.rx_bytes_per_sec > 0.0 or iface.tx_bytes_per_sec > 0.0
        )
        if is_active:
            active.append(iface)
        else:
            hidden += 1
    return active, hidden


def _build_network_panel(
    snapshot: SystemSnapshot,
    state: UIState,
    panel_width: int,
    no_color: bool,
) -> Panel:
    visible_ifaces, hidden_count = _filter_network(snapshot.network, state.show_inactive_net)

    spark_w = max(10, min(20, (panel_width - 24) // 2))
    rx_spark = make_sparkline(state.net_rx_history, width=spark_w)
    tx_spark = make_sparkline(state.net_tx_history, width=spark_w)

    trend_line = Text()
    trend_line.append("RX ▼ ", style="" if no_color else "green")
    trend_line.append(rx_spark, style="" if no_color else "green")
    trend_line.append("  TX ▲ ", style="" if no_color else "cyan")
    trend_line.append(tx_spark, style="" if no_color else "cyan")

    net_table = Table(box=None, expand=True, pad_edge=False)
    net_table.add_column("Iface", no_wrap=True)
    net_table.add_column("State", width=5, no_wrap=True)
    net_table.add_column("RX/s", justify="right", no_wrap=True)
    net_table.add_column("TX/s", justify="right", no_wrap=True)
    net_table.add_column("Total RX / TX", justify="right", no_wrap=True)

    for iface in visible_ifaces[:6]:
        state_style = "" if no_color else ("green" if iface.operstate == "up" else "dim")
        net_table.add_row(
            truncate_text(iface.name, 12),
            Text(iface.operstate[:4], style=state_style),
            format_rate(iface.rx_bytes_per_sec),
            format_rate(iface.tx_bytes_per_sec),
            f"{format_bytes(iface.rx_total_bytes)} / {format_bytes(iface.tx_total_bytes)}",
        )
    if not visible_ifaces:
        msg = "No active interfaces (press 'n' to show all)" if hidden_count else "No interfaces"
        net_table.add_row("-", "-", "-", "-", msg)

    title = f"Network ({hidden_count} hidden)" if hidden_count > 0 else "Network"
    return Panel(
        Group(trend_line, net_table),
        title=title,
        box=box.ROUNDED,
        border_style=_border_style(no_color),
        padding=(0, 1),
    )


def _build_process_table(
    title: str,
    processes: tuple[ProcessMetrics, ...],
    *,
    sort_col: str,
    active: bool,
    panel_width: int,
    no_color: bool,
) -> Panel:
    table = Table(box=None, expand=True, pad_edge=False)
    cpu_hdr = "CPU% ▼" if sort_col == "cpu" and active else "CPU%"
    mem_hdr = "MEM% ▼" if sort_col == "mem" and active else "MEM%"

    table.add_column("PID", justify="right", width=7, no_wrap=True)
    table.add_column("USER", width=9, no_wrap=True)
    table.add_column("S", width=2, justify="center", no_wrap=True)
    table.add_column(cpu_hdr, justify="right", width=7, no_wrap=True)
    table.add_column(mem_hdr, justify="right", width=7, no_wrap=True)
    table.add_column("RSS", justify="right", width=9, no_wrap=True)
    table.add_column("COMMAND", ratio=1, no_wrap=True)

    # Fixed columns + gaps consume ~48 chars; give remaining width to COMMAND
    cmd_max = max(16, panel_width - 50)

    for idx, proc in enumerate(processes):
        cpu_style = _percent_style(min(100.0, proc.cpu_percent), no_color)
        row_style = "" if (no_color or idx % 2 == 0) else "on grey11"
        table.add_row(
            str(proc.pid),
            truncate_text(proc.username, 9),
            Text(proc.state, style=_state_style(proc.state, no_color)),
            Text(format_percent(proc.cpu_percent), style=cpu_style),
            format_percent(proc.mem_percent),
            format_bytes(proc.rss_bytes),
            truncate_text(proc.command, cmd_max),
            style=row_style,
        )

    panel_title = f"* {title}" if (active and no_color) else title
    return Panel(
        table,
        title=panel_title,
        box=box.ROUNDED,
        border_style=_border_style(no_color, active=active),
        padding=(0, 1),
    )


def _pair_or_stack(
    left: RenderableType,
    right: RenderableType,
    *,
    wide: bool,
) -> RenderableType:
    if not wide:
        return Group(left, right)
    grid = Table.grid(expand=True)
    grid.add_column(ratio=1)
    grid.add_column(ratio=1)
    grid.add_row(left, right)
    return grid


def _build_footer(state: UIState, no_color: bool) -> Text:
    text = Text()
    text.append(
        f" [q] Quit  [p/Space] {'Resume' if state.paused else 'Pause'}  "
        f"[c/m] Sort  [t] Cores  [n] Net All  "
        f"[+/-] Interval ({state.interval:.1f}s)  [?] Help",
        style="" if no_color else "dim",
    )
    if state.show_help:
        text.append(
            "\n CPU% uses Irix mode (>100% on multi-core)  |  "
            "Inactive NICs hidden by default ('n' to toggle)",
            style="" if no_color else "dim",
        )
    return text


def render_snapshot(
    snapshot: SystemSnapshot,
    state: UIState,
    *,
    interactive: bool = True,
    no_color: bool = False,
    width: int = 120,
) -> Group:
    """Build the complete responsive Rich renderable tree for a SystemSnapshot."""
    wide = width >= _WIDE_BREAKPOINT
    panel_width = (width // 2) if wide else width

    cpu_mem = _pair_or_stack(
        _build_cpu_panel(snapshot, state, panel_width, no_color),
        _build_memory_panel(snapshot, panel_width, no_color),
        wide=wide,
    )
    disk_net = _pair_or_stack(
        _build_disks_panel(snapshot, panel_width, no_color),
        _build_network_panel(snapshot, state, panel_width, no_color),
        wide=wide,
    )
    processes = _pair_or_stack(
        _build_process_table(
            "Top 8 by CPU",
            snapshot.top_cpu_processes,
            sort_col="cpu",
            active=(state.sort_by == "cpu"),
            panel_width=panel_width,
            no_color=no_color,
        ),
        _build_process_table(
            "Top 8 by Memory",
            snapshot.top_mem_processes,
            sort_col="mem",
            active=(state.sort_by == "mem"),
            panel_width=panel_width,
            no_color=no_color,
        ),
        wide=wide,
    )

    parts: list[RenderableType] = [
        _build_header(snapshot, state, no_color),
        cpu_mem,
        disk_net,
        processes,
    ]
    if interactive:
        parts.append(_build_footer(state, no_color))
    return Group(*parts)
