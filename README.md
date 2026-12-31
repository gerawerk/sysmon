# sysmon

A lightweight, production-quality Linux terminal system monitor written in Python 3.10+, reading system metrics directly from `/proc` and `/sys` with `rich` as the sole runtime dependency.

## Features

- **CPU**: Aggregate and per-core utilization, load averages (1m, 5m, 15m), uptime, and optional CPU temperature from `/sys`.
- **Memory & Swap**: RAM and swap usage (`MemTotal - MemAvailable`).
- **Disks**: Mounted filesystem usage via `/proc/mounts` and `os.statvfs()`.
- **Network**: Live RX/TX throughput (Bytes/s) and cumulative traffic per interface.
- **Processes**: Top 8 processes by CPU% (Irix mode, allowing >100% on multi-core systems) and Memory%.
- **Modes**: Interactive live TUI, non-interactive single-frame output, and `--json` (single object with `--once` or NDJSON stream).

## Installation

Requires Linux and Python 3.10+.

```bash
# Recommended: isolated global CLI install via pipx
pipx install git+https://github.com/<your-username>/sysmon.git

# Or with uv
uv tool install git+https://github.com/<your-username>/sysmon.git

# Or from a local clone
git clone https://github.com/<your-username>/sysmon.git
cd sysmon
python3 -m venv .venv
source .venv/bin/activate
pip install .
```

## Usage

```bash
sysmon                  # Live interactive TUI
sysmon --once           # Single static frame
sysmon --json --once    # Single JSON snapshot
sysmon --json           # Continuous NDJSON stream
sysmon --interval 2.0   # Custom refresh interval (seconds)
sysmon --no-color       # Disable ANSI colors
sysmon --version        # Show version
```

## Keybindings

| Key | Action |
| :--- | :--- |
| `q` / `Ctrl+C` | Quit |
| `p` / `Space` | Pause / Resume updates |
| `c` | Sort processes by CPU |
| `m` | Sort processes by Memory |
| `t` | Toggle per-core CPU view |
| `+` / `-` | Decrease / Increase refresh interval |
| `?` / `h` | Toggle help bar |
