"""Configuration and UI state models for sysmon."""

from collections import deque
from dataclasses import dataclass, field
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
    """Mutable interactive UI state and metric history buffers."""

    interval: float = 1.0
    paused: bool = False
    sort_by: SortField = "cpu"
    show_per_core: bool = True
    show_inactive_net: bool = False
    show_help: bool = False
    cpu_history: deque[float] = field(default_factory=lambda: deque(maxlen=60))
    net_rx_history: deque[float] = field(default_factory=lambda: deque(maxlen=60))
    net_tx_history: deque[float] = field(default_factory=lambda: deque(maxlen=60))
