"""Unit tests for JSON output and CLI flags."""

import json
import sys

import pytest

from sysmon import __version__, cli
from sysmon.output.json_out import SCHEMA_VERSION, snapshot_to_json


def test_cli_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main(["--version"])
    assert exc.value.code == 0
    captured = capsys.readouterr()
    assert __version__ in captured.out


def test_cli_invalid_interval() -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main(["--interval", "0"])
    assert exc.value.code == 2


def test_cli_json_once_live_linux(capsys: pytest.CaptureFixture[str]) -> None:
    if not sys.platform.startswith("linux"):
        pytest.skip("Linux only")
    code = cli.main(["--json", "--once", "--interval", "0.05"])
    assert code == 0
    out = capsys.readouterr().out
    data = json.loads(out)
    assert data["schema_version"] == SCHEMA_VERSION
    assert "cpu" in data
    assert "memory" in data
    assert "processes" in data
    assert len(data["processes"]["top_cpu"]) <= 8
    assert len(data["processes"]["top_mem"]) <= 8


def test_cli_non_interactive_once(capsys: pytest.CaptureFixture[str]) -> None:
    if not sys.platform.startswith("linux"):
        pytest.skip("Linux only")
    code = cli.main(["--once", "--no-color", "--interval", "0.05"])
    assert code == 0
    out = capsys.readouterr().out
    assert "sysmon" in out
    assert "Top 8 by CPU" in out


def test_snapshot_to_json_roundtrip() -> None:
    from datetime import datetime, timezone

    from sysmon.engine.delta import MetricsEngine
    from sysmon.models import CpuSampleRaw, CpuTimesRaw, MemoryRaw, RawSample

    engine = MetricsEngine(hostname="box")
    sample = RawSample(
        monotonic_time=1.0,
        wall_time=datetime(2026, 12, 31, 0, 0, 0, tzinfo=timezone.utc),
        cpu=CpuSampleRaw(
            aggregate=CpuTimesRaw("cpu", 10, 0, 0, 90, 0, 0, 0, 0),
            per_core=(),
            load_avg=(0.1, 0.2, 0.3),
            uptime_seconds=50.0,
            temperature_celsius=None,
        ),
        memory=MemoryRaw(1000, 500, 200, 100, 200, 0, 0),
        disks=(),
        network=(),
        processes=(),
    )
    snap = engine.update(sample)
    parsed = json.loads(snapshot_to_json(snap, pretty=False))
    assert parsed["hostname"] == "box"
    assert parsed["cpu"]["temperature_celsius"] is None
