"""Non-blocking terminal keyboard reader using termios and select."""

import contextlib
import os
import select
import sys
import termios
import tty
from types import TracebackType


class KeyReader:
    """Context manager putting a TTY stdin into cbreak mode with guaranteed restoration."""

    def __init__(self) -> None:
        self._fd: int | None = None
        self._old_attrs: list[object] | None = None

    def __enter__(self) -> "KeyReader":
        if sys.stdin.isatty():
            try:
                fd = sys.stdin.fileno()
                attrs = termios.tcgetattr(fd)
                tty.setcbreak(fd)
                self._fd = fd
                self._old_attrs = attrs
            except (OSError, termios.error):
                self._fd = None
                self._old_attrs = None
        return self

    def __exit__(
        self,
        _exc_type: type[BaseException] | None,
        _exc_val: BaseException | None,
        _exc_tb: TracebackType | None,
    ) -> None:
        if self._fd is not None and self._old_attrs is not None:
            with contextlib.suppress(OSError, termios.error):
                termios.tcsetattr(self._fd, termios.TCSADRAIN, self._old_attrs)  # type: ignore[arg-type]
            self._fd = None
            self._old_attrs = None

    def read_key(self, timeout: float = 0.05) -> str | None:
        """Read a single keypress within timeout seconds, or return None."""
        if self._fd is None:
            return None
        try:
            ready, _, _ = select.select([self._fd], [], [], max(0.0, timeout))
        except (OSError, ValueError):
            return None
        if not ready:
            return None
        try:
            raw = os.read(self._fd, 1)
        except OSError:
            return None
        if not raw:
            return None
        return raw.decode("utf-8", errors="replace")
