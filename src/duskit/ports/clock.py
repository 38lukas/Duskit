"""Clock port: injected time source."""

from typing import Protocol


class Clock(Protocol):
    def now(self) -> float:
        """Monotonic time in seconds; only differences are meaningful."""
        ...
