"""Unit tests for disk usage and mount point collector."""

import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from sysmon.collectors.disk import collect_disks


def _fake_statvfs(blocks: int, bfree: int, bavail: int, frsize: int = 4096) -> os.statvfs_result:
    return SimpleNamespace(  # type: ignore[return-value]
        f_blocks=blocks,
        f_bfree=bfree,
        f_bavail=bavail,
        f_frsize=frsize,
        f_bsize=frsize,
    )


def test_collect_disks_filters_virtual_and_unescapes(fake_proc: Path) -> None:
    (fake_proc / "mounts").write_text(
        "proc /proc proc rw,nosuid 0 0\n"
        "tmpfs /tmp tmpfs rw 0 0\n"
        "/dev/nvme0n1p1 / ext4 rw 0 0\n"
        "/dev/nvme0n1p1 /bind_root ext4 rw 0 0\n"
        "/dev/sda1 /mnt/My\\040Disk btrfs rw 0 0\n"
        "/dev/sdb1 /mnt/broken ext4 rw 0 0\n",
        encoding="utf-8",
    )

    def fake_stat(path: str) -> os.statvfs_result:
        if path == "/":
            return _fake_statvfs(blocks=1000, bfree=400, bavail=350)
        if path == "/mnt/My Disk":
            return _fake_statvfs(blocks=2000, bfree=1000, bavail=1000)
        raise OSError("stale mount")

    disks = collect_disks(fake_proc, statvfs_fn=fake_stat)
    assert len(disks) == 2
    assert disks[0].mountpoint == "/"
    assert disks[0].used_bytes == 600 * 4096
    assert disks[0].percent == pytest.approx((600 / 950) * 100.0)
    assert disks[1].mountpoint == "/mnt/My Disk"
    assert disks[1].percent == pytest.approx(50.0)
