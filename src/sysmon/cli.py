"""CLI argument parsing and application dispatch for sysmon."""

import argparse
import signal
import sys
import threading
import time
from collections.abc import Sequence
from pathlib import Path

from sysmon import __version__
from sysmon.collectors import SystemCollector
from sysmon.config import AppConfig
from sysmon.engine.delta import MetricsEngine
from sysmon.output.json_out import snapshot_to_json
from sysmon.ui.app import run_tui


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser."""
    parser = argparse.ArgumentParser(
        prog="sysmon",
        description="Lightweight Linux terminal system monitor reading from /proc and /sys.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="json_output",
        help="Output metrics as JSON (--once for single object, otherwise NDJSON stream).",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Collect a single snapshot and exit.",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=1.0,
        help="Refresh interval in seconds (default: 1.0, must be > 0).",
    )
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="Disable ANSI color output.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def _run_json_mode(
    config: AppConfig,
    collector: SystemCollector,
    engine: MetricsEngine,
    stop_event: threading.Event,
) -> int:
    """Run single-shot or streaming NDJSON output."""
    # Prime delta engine so CPU%, net speeds, and process CPU% are populated.
    engine.update(collector.sample())
    priming_delay = min(config.interval, 0.25)
    if stop_event.wait(priming_delay):
        return 0

    snapshot = engine.update(collector.sample())
    print(snapshot_to_json(snapshot, pretty=config.once), flush=True)
    if config.once:
        return 0

    while not stop_event.wait(config.interval):
        snapshot = engine.update(collector.sample())
        print(snapshot_to_json(snapshot, pretty=False), flush=True)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point for sysmon CLI."""
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.interval <= 0:
        parser.error("--interval must be greater than 0")

    if not sys.platform.startswith("linux") or not Path("/proc/stat").is_file():
        print("Error: sysmon requires Linux with /proc mounted.", file=sys.stderr)
        return 1

    config = AppConfig(
        interval=args.interval,
        once=args.once,
        json_output=args.json_output,
        no_color=args.no_color,
    )

    stop_event = threading.Event()

    def _handle_signal(_signum: int, _frame: object) -> None:
        stop_event.set()

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    collector = SystemCollector()
    engine = MetricsEngine()

    if config.json_output:
        return _run_json_mode(config, collector, engine, stop_event)

    return run_tui(config, collector, engine, stop_event)


if __name__ == "__main__":
    # Ensure monotonic clock is initialized cleanly
    _ = time.monotonic()
    sys.exit(main())
