"""Unit tests for sysmon.utils (procfs and formatters)."""

from pathlib import Path

from sysmon.utils.formatters import (
    format_bytes,
    format_duration,
    format_percent,
    format_rate,
    make_bar,
    make_sparkline,
    truncate_text,
)
from sysmon.utils.procfs import (
    get_clk_tck,
    get_page_size,
    read_proc_bytes,
    read_proc_text,
    resolve_username,
    unescape_mount_path,
)


def test_format_bytes_units() -> None:
    assert format_bytes(0) == "0 B"
    assert format_bytes(512) == "512 B"
    assert format_bytes(1024) == "1.0 KiB"
    assert format_bytes(1024 * 1024 * 2.5) == "2.5 MiB"
    assert format_bytes(1024**3 * 4) == "4.0 GiB"
    assert format_bytes(-10) == "0 B"


def test_format_rate_and_percent() -> None:
    assert format_rate(2048) == "2.0 KiB/s"
    assert format_percent(42.36) == "42.4%"
    assert format_percent(245.1) == "245.1%"
    assert format_percent(-5.0) == "0.0%"


def test_format_duration() -> None:
    assert format_duration(45) == "45s"
    assert format_duration(125) == "2m 5s"
    assert format_duration(3661) == "1h 1m 1s"
    assert format_duration(90061) == "1d 1h 1m"


def test_truncate_text_and_make_bar() -> None:
    assert truncate_text("hello", 10) == "hello"
    assert truncate_text("hello world", 8) == "hello..."
    assert truncate_text("hello", 2) == "he"
    assert truncate_text("hello", 0) == ""
    assert make_bar(50.0, width=10) == "[#####-----]"
    assert make_bar(50.0, width=4, ascii_only=False) == "██░░"
    assert make_bar(150.0, width=4) == "[####]"
    assert make_bar(-10.0, width=4) == "[----]"

    assert make_sparkline([], width=5) == "▁▁▁▁▁"
    assert make_sparkline([0.0, 50.0, 100.0], width=5, max_value=100.0) == "  ▁▅█"
    assert make_sparkline([0.0, 0.0], width=2) == "▁▁"


def test_procfs_helpers(tmp_path: Path) -> None:
    assert get_clk_tck() > 0
    assert get_page_size() > 0
    assert resolve_username(0) == "root"
    assert resolve_username(99999999) == "99999999"

    sample_file = tmp_path / "sample.txt"
    sample_file.write_bytes(b"hello\x00world")
    assert read_proc_text(sample_file) == "hello\x00world"
    assert read_proc_bytes(sample_file) == b"hello\x00world"
    assert read_proc_text(tmp_path / "missing") is None
    assert read_proc_bytes(tmp_path / "missing") is None

    assert unescape_mount_path("/mnt/My\\040Drive") == "/mnt/My Drive"
    assert unescape_mount_path("/mnt/tab\\011here") == "/mnt/tab\there"
