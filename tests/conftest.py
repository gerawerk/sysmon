"""Shared pytest fixtures for synthetic /proc and /sys trees."""

from pathlib import Path

import pytest


@pytest.fixture
def fake_proc(tmp_path: Path) -> Path:
    """Create a synthetic /proc root directory."""
    proc = tmp_path / "proc"
    proc.mkdir()
    (proc / "net").mkdir()
    return proc


@pytest.fixture
def fake_sys(tmp_path: Path) -> Path:
    """Create a synthetic /sys root directory."""
    sys_dir = tmp_path / "sys"
    sys_dir.mkdir()
    return sys_dir
