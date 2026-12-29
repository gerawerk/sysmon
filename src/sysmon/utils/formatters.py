"""Pure formatting helpers for terminal rendering."""

_IEC_UNITS = ("B", "KiB", "MiB", "GiB", "TiB", "PiB")


def format_bytes(num_bytes: int | float) -> str:
    """Format a byte count using binary IEC units (B, KiB, MiB, GiB, TiB)."""
    value = float(max(0.0, num_bytes))
    for unit in _IEC_UNITS[:-1]:
        if value < 1024.0:
            return f"{int(value)} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024.0
    return f"{value:.1f} {_IEC_UNITS[-1]}"


def format_rate(bytes_per_sec: float) -> str:
    """Format a byte/sec rate as human-readable throughput."""
    return f"{format_bytes(bytes_per_sec)}/s"


def format_duration(seconds: float) -> str:
    """Format uptime duration in seconds as `Xd Xh Xm` or `Xh Xm Xs`."""
    total = max(0, int(seconds))
    days, rem = divmod(total, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    if days > 0:
        return f"{days}d {hours}h {minutes}m"
    if hours > 0:
        return f"{hours}h {minutes}m {secs}s"
    if minutes > 0:
        return f"{minutes}m {secs}s"
    return f"{secs}s"


def format_percent(value: float) -> str:
    """Format a percentage with one decimal place."""
    return f"{max(0.0, value):.1f}%"


def truncate_text(text: str, max_len: int) -> str:
    """Truncate text to max_len, appending an ellipsis if shortened."""
    if max_len <= 0:
        return ""
    if len(text) <= max_len:
        return text
    if max_len <= 3:
        return text[:max_len]
    return f"{text[: max_len - 3]}..."


def make_bar(percent: float, width: int = 16) -> str:
    """Render a simple ASCII/Unicode progress bar for plain/compact contexts."""
    clamped = max(0.0, min(100.0, percent))
    filled = round((clamped / 100.0) * width)
    return f"[{'#' * filled}{'-' * (width - filled)}]"
