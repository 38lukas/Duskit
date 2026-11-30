from duskit.core.animation import Animator
from duskit.system import SystemClock, system_rng


def test_system_clock_is_monotonic() -> None:
    clock = SystemClock()
    a = clock.now()
    assert clock.now() >= a


def test_system_rng_stays_in_range_and_fits_the_port() -> None:
    rng = system_rng()
    for _ in range(100):
        assert 2.0 <= rng.uniform(2.0, 6.0) <= 6.0
    Animator(SystemClock(), rng).tick(0.0, 0.0)
