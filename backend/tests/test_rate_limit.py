import asyncio

import pytest

from app.core.rate_limit import (
    RateLimitExceeded,
    SlidingWindowRateLimiter,
)


def test_rate_limit_exceeded():

    async def run():

        limiter = SlidingWindowRateLimiter()

        await limiter.check("user-1", 2)
        await limiter.check("user-1", 2)

        with pytest.raises(RateLimitExceeded) as exc:
            await limiter.check(
                "user-1",
                2,
            )

        assert exc.value.retry_after > 0

    asyncio.run(run())


def test_users_are_isolated():

    async def run():

        limiter = SlidingWindowRateLimiter()

        await limiter.check("user-1", 1)
        await limiter.check("user-2", 1)

        with pytest.raises(RateLimitExceeded):
            await limiter.check(
                "user-1",
                1,
            )

    asyncio.run(run())


def test_rate_limit_expires(monkeypatch):

    current_time = [100.0]

    monkeypatch.setattr(
        "app.core.rate_limit.monotonic",
        lambda: current_time[0],
    )

    async def run():

        limiter = SlidingWindowRateLimiter()

        await limiter.check("user-1", 1)

        with pytest.raises(RateLimitExceeded):
            await limiter.check("user-1", 1)

        current_time[0] += 61

        await limiter.check("user-1", 1)

    asyncio.run(run())


def test_rate_limiter_key_capacity():

    async def run():

        limiter = SlidingWindowRateLimiter(max_keys=1)

        await limiter.check("user-1", 10)

        with pytest.raises(RateLimitExceeded):
            await limiter.check(
                "user-2",
                10,
            )

    asyncio.run(run())
