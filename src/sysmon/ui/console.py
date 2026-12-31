"""Rich Console factory respecting --no-color."""

from rich.console import Console


def create_console(no_color: bool = False) -> Console:
    """Create a configured Rich Console instance."""
    return Console(no_color=no_color, highlight=False)
