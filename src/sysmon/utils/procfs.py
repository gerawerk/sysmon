"""Safe /proc and /sys filesystem helpers and OS constants."""

import os
import pwd
import re
from functools import lru_cache
from pathlib import Path

_OCTAL_ESCAPE_RE = re.compile(r"\\([0-7]{3})")


def get_clk_tck() -> int:
    """Return kernel clock ticks per second (SC_CLK_TCK)."""
    try:
        value = os.sysconf("SC_CLK_TCK")
        return int(value) if value > 0 else 100
    except (OSError, ValueError):
        return 100


def get_page_size() -> int:
    """Return system memory page size in bytes (SC_PAGESIZE)."""
    try:
        value = os.sysconf("SC_PAGESIZE")
        return int(value) if value > 0 else 4096
    except (OSError, ValueError):
        return 4096


@lru_cache(maxsize=512)
def resolve_username(uid: int) -> str:
    """Resolve numeric UID to username, falling back to stringified UID."""
    try:
        return pwd.getpwuid(uid).pw_name
    except KeyError:
        return str(uid)


def read_proc_text(path: Path) -> str | None:
    """Safely read UTF-8 text from a /proc or /sys file, returning None on transient errors."""
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except (FileNotFoundError, ProcessLookupError, PermissionError, OSError):
        return None


def read_proc_bytes(path: Path) -> bytes | None:
    """Safely read raw bytes from a /proc file, returning None on transient errors."""
    try:
        return path.read_bytes()
    except (FileNotFoundError, ProcessLookupError, PermissionError, OSError):
        return None


def unescape_mount_path(raw: str) -> str:
    """Decode octal escape sequences (e.g. \\040 -> space) used in /proc/mounts."""
    return _OCTAL_ESCAPE_RE.sub(lambda m: chr(int(m.group(1), 8)), raw)
