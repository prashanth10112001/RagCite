import asyncio

from app.core.concurrency import ConcurrencyLimiter


def test_concurrency_capacity():

    async def run():

        limiter = ConcurrencyLimiter(2)

        assert await limiter.try_acquire()
        assert await limiter.try_acquire()

        assert not await limiter.try_acquire()

        await limiter.release()

        assert await limiter.try_acquire()

    asyncio.run(run())


def test_release_does_not_go_negative():

    async def run():

        limiter = ConcurrencyLimiter(1)

        await limiter.release()

        assert limiter.active == 0

    asyncio.run(run())
