"""Rng port: injected randomness."""

from typing import Protocol


class Rng(Protocol):
    def uniform(self, a: float, b: float) -> float:
        """Random float between ``a`` and ``b``."""
        ...
