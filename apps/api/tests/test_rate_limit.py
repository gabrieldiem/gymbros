"""The per-key rate limit: a sliding window, counted per key."""

from services.rate_limit import RateLimiter


class Clock:
    """A clock the test moves."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_a_key_gets_its_limit_in_a_window_then_waits():
    clock = Clock()
    limiter = RateLimiter(2, 60, clock)
    assert limiter.allow("a") and limiter.allow("a")
    assert not limiter.allow("a")
    clock.now = 59.9
    assert not limiter.allow("a")
    clock.now = 60.0
    assert limiter.allow("a")


def test_each_key_has_its_own_limit():
    limiter = RateLimiter(1, 60, Clock())
    assert limiter.allow("a")
    assert limiter.allow("b")
    assert not limiter.allow("a")
