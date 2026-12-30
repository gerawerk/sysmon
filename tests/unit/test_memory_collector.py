"""Unit tests for memory and swap collector."""

from pathlib import Path

import pytest

from sysmon.collectors.memory import collect_memory


def test_collect_memory_with_memavailable(fake_proc: Path) -> None:
    (fake_proc / "meminfo").write_text(
        "MemTotal:       16384000 kB\n"
        "MemFree:         2000000 kB\n"
        "MemAvailable:    8192000 kB\n"
        "Buffers:          500000 kB\n"
        "Cached:          4000000 kB\n"
        "SwapTotal:       2097152 kB\n"
        "SwapFree:        1048576 kB\n",
        encoding="utf-8",
    )
    mem = collect_memory(fake_proc)
    assert mem.total_bytes == 16384000 * 1024
    assert mem.available_bytes == 8192000 * 1024
    assert mem.swap_total_bytes == 2097152 * 1024
    assert mem.swap_free_bytes == 1048576 * 1024


def test_collect_memory_fallback_without_memavailable(fake_proc: Path) -> None:
    (fake_proc / "meminfo").write_text(
        "MemTotal:       10000 kB\n"
        "MemFree:         2000 kB\n"
        "Buffers:         1000 kB\n"
        "Cached:          2000 kB\n"
        "SReclaimable:     500 kB\n",
        encoding="utf-8",
    )
    mem = collect_memory(fake_proc)
    assert mem.available_bytes == 5500 * 1024


def test_collect_memory_missing_raises(fake_proc: Path) -> None:
    with pytest.raises(RuntimeError, match="Unable to read"):
        collect_memory(fake_proc)
