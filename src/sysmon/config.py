"""Configuration and UI state models for sysmon."""

from dataclasses import dataclass
from typing import Literal

SortField = Literal["cpu", "mem"]


@dataclass(frozen=True, slots=True)
class AppConfig:
    """Immutable CLI configuration."""

    interval: float = 1.0
    once: bool = False
    json_output: bool = False
    no_color: bool = False


@dataclass(slots=True)
class UIState:
    """Mutable interactive UI state."""

    interval: float = 1.0
    paused: bool = False
    sort_by: SortField = "cpu"
    show_per_core: bool = True
    show_help: bool = False
