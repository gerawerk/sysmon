"""Disk usage and mount point collector reading /proc/mounts and os.statvfs."""

import os
from collections.abc import Callable
from pathlib import Path

from sysmon.models import DiskUsage
from sysmon.utils.procfs import read_proc_text, unescape_mount_path

DEFAULT_PROC_ROOT = Path("/proc")

_VIRTUAL_FS_TYPES = frozenset(
    {
        "autofs",
        "binfmt_misc",
        "bpf",
        "cgroup",
        "cgroup2",
        "configfs",
        "debugfs",
        "devpts",
        "devtmpfs",
        "efivarfs",
        "fuse.gvfsd-fuse",
        "fuse.portal",
        "fusectl",
        "hugetlbfs",
        "mqueue",
        "nsfs",
        "overlay",
        "proc",
        "pstore",
        "ramfs",
        "rpc_pipefs",
        "securityfs",
        "selinuxfs",
        "squashfs",
        "sysfs",
        "tmpfs",
        "tracefs",
    }
)


def collect_disks(
    proc_root: Path = DEFAULT_PROC_ROOT,
    statvfs_fn: Callable[[str], os.statvfs_result] = os.statvfs,
) -> tuple[DiskUsage, ...]:
    """Collect mounted filesystem usage, filtering pseudo/virtual filesystems."""
    mounts_text = read_proc_text(proc_root / "mounts")
    if mounts_text is None:
        return ()

    results: list[DiskUsage] = []
    seen_devices: set[str] = set()

    for line in mounts_text.splitlines():
        parts = line.split()
        if len(parts) < 3:
            continue
        device = unescape_mount_path(parts[0])
        mountpoint = unescape_mount_path(parts[1])
        fstype = parts[2]

        if fstype in _VIRTUAL_FS_TYPES:
            continue
        if not device.startswith("/") and ":" not in device:
            continue
        if device in seen_devices:
            continue

        try:
            stat = statvfs_fn(mountpoint)
        except OSError:
            continue

        block_size = stat.f_frsize if stat.f_frsize > 0 else stat.f_bsize
        total_bytes = stat.f_blocks * block_size
        if total_bytes <= 0:
            continue

        free_bytes = stat.f_bavail * block_size
        used_bytes = max(0, (stat.f_blocks - stat.f_bfree) * block_size)
        denom = used_bytes + free_bytes
        percent = (used_bytes / denom) * 100.0 if denom > 0 else 0.0

        seen_devices.add(device)
        results.append(
            DiskUsage(
                device=device,
                mountpoint=mountpoint,
                fstype=fstype,
                total_bytes=total_bytes,
                used_bytes=used_bytes,
                free_bytes=free_bytes,
                percent=min(100.0, max(0.0, percent)),
            )
        )

    return tuple(results)
