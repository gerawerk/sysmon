"""Live TUI event loop and non-interactive single-frame runner."""

import sys
import threading
import time

from rich.live import Live

from sysmon.collectors import SystemCollector
from sysmon.config import AppConfig, UIState
from sysmon.engine.delta import MetricsEngine
from sysmon.models import SystemSnapshot
from sysmon.ui.console import create_console
from sysmon.ui.input import KeyReader
from sysmon.ui.layout import render_snapshot


def _record_history(state: UIState, snapshot: SystemSnapshot) -> None:
    """Append latest CPU and aggregate network rates to sparkline buffers."""
    state.cpu_history.append(snapshot.cpu_total.total_percent)
    state.net_rx_history.append(sum(n.rx_bytes_per_sec for n in snapshot.network))
    state.net_tx_history.append(sum(n.tx_bytes_per_sec for n in snapshot.network))


def _handle_key(key: str, state: UIState, stop_event: threading.Event) -> bool:
    """Process a single keypress; return True if UI should re-render immediately."""
    if key in ("q", "Q", "\x03"):
        stop_event.set()
        return False
    if key in ("p", "P", " "):
        state.paused = not state.paused
        return True
    if key in ("c", "C"):
        state.sort_by = "cpu"
        return True
    if key in ("m", "M"):
        state.sort_by = "mem"
        return True
    if key in ("t", "T"):
        state.show_per_core = not state.show_per_core
        return True
    if key in ("n", "N"):
        state.show_inactive_net = not state.show_inactive_net
        return True
    if key in ("+", "="):
        state.interval = max(0.2, round(state.interval - 0.2, 1))
        return True
    if key in ("-", "_"):
        state.interval = min(10.0, round(state.interval + 0.2, 1))
        return True
    if key in ("?", "h", "H"):
        state.show_help = not state.show_help
        return True
    return False


def run_tui(
    config: AppConfig,
    collector: SystemCollector,
    engine: MetricsEngine,
    stop_event: threading.Event,
) -> int:
    """Run either single-frame output (non-TTY/--once) or interactive Rich Live TUI."""
    console = create_console(no_color=config.no_color)
    state = UIState(interval=config.interval)

    # Prime delta engine so initial frame has real CPU, network, and process deltas.
    engine.update(collector.sample())
    priming_delay = min(config.interval, 0.25)
    if stop_event.wait(priming_delay):
        return 0
    snapshot = engine.update(collector.sample())
    _record_history(state, snapshot)

    interactive = (not config.once) and sys.stdout.isatty() and sys.stdin.isatty()
    if not interactive:
        console.print(
            render_snapshot(
                snapshot,
                state,
                interactive=False,
                no_color=config.no_color,
                width=console.size.width,
            )
        )
        return 0

    with (
        KeyReader() as key_reader,
        Live(
            render_snapshot(
                snapshot,
                state,
                interactive=True,
                no_color=config.no_color,
                width=console.size.width,
            ),
            console=console,
            screen=True,
            auto_refresh=False,
        ) as live,
    ):
        while not stop_event.is_set():
            deadline = time.monotonic() + state.interval
            while not stop_event.is_set():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                key = key_reader.read_key(timeout=min(0.05, remaining))
                if key is not None and _handle_key(key, state, stop_event):
                    live.update(
                        render_snapshot(
                            snapshot,
                            state,
                            interactive=True,
                            no_color=config.no_color,
                            width=console.size.width,
                        ),
                        refresh=True,
                    )

            if stop_event.is_set():
                break

            if not state.paused:
                snapshot = engine.update(collector.sample())
                _record_history(state, snapshot)
                live.update(
                    render_snapshot(
                        snapshot,
                        state,
                        interactive=True,
                        no_color=config.no_color,
                        width=console.size.width,
                    ),
                    refresh=True,
                )

    return 0
