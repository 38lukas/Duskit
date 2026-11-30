"""Real Clock and Rng implementations, wired in ``app.py``."""

import random
import time


class SystemClock:
    def now(self) -> float:
        return time.monotonic()


def system_rng() -> random.Random:
    """``random.Random`` already satisfies the Rng port."""
    return random.Random()
