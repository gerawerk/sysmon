"""Unit tests for CPU, load, uptime, and optional thermal collector."""

from pathlib import Path

import pytest

from sysmon.collectors.cpu import collect_cpu, read_cpu_temperature


def test_collect_cpu_parses_stat_load_uptime(fake_proc: Path, fake_sys: Path) -> None:
    (fake_proc / "stat").write_text(
        "cpu  1000 100 300 5000 200 10 20 5 0 0\n"
        "cpu0 500 50 150 2500 100 5 10 2 0 0\n"
        "cpu1 500 50 150 2500 100 5 10 3 0 0\n"
        "intr 12345\n",
        encoding="utf-8",
    )
    (fake_proc / "loadavg").write_text("0.42 0.38 0.31 1/256 1234\n", encoding="utf-8")
    (fake_proc / "uptime").write_text("12345.67 45678.90\n", encoding="utf-8")

    sample = collect_cpu(fake_proc, fake_sys)
    assert sample.aggregate.user == 1000
    assert sample.aggregate.steal == 5
    assert len(sample.per_core) == 2
    assert sample.per_core[0].label == "cpu0"
    assert sample.per_core[1].label == "cpu1"
    assert sample.load_avg == (0.42, 0.38, 0.31)
    assert sample.uptime_seconds == pytest.approx(12345.67)
    assert sample.temperature_celsius is None


def test_collect_cpu_missing_stat_raises(fake_proc: Path, fake_sys: Path) -> None:
    with pytest.raises(RuntimeError, match="Unable to read"):
        collect_cpu(fake_proc, fake_sys)


def test_read_cpu_temperature_hwmon_and_thermal_fallback(fake_sys: Path) -> None:
    hwmon = fake_sys / "class" / "hwmon" / "hwmon0"
    hwmon.mkdir(parents=True)
    (hwmon / "name").write_text("coretemp\n", encoding="utf-8")
    (hwmon / "temp1_input").write_text("54250\n", encoding="utf-8")

    assert read_cpu_temperature(fake_sys) == pytest.approx(54.25)

    # Remove hwmon and test thermal_zone fallback
    (hwmon / "temp1_input").unlink()
    zone = fake_sys / "class" / "thermal" / "thermal_zone0"
    zone.mkdir(parents=True)
    (zone / "type").write_text("x86_pkg_temp\n", encoding="utf-8")
    (zone / "temp").write_text("61000\n", encoding="utf-8")

    assert read_cpu_temperature(fake_sys) == pytest.approx(61.0)

    # Implausible temperature is ignored
    (zone / "temp").write_text("999000\n", encoding="utf-8")
    assert read_cpu_temperature(fake_sys) is None
