import asyncio

from app.utils.sse import with_heartbeat


def test_sse_heartbeat():

    async def source():

        await asyncio.sleep(0.05)

        yield "data: completed\n\n"

    async def run():

        events = [
            event
            async for event in with_heartbeat(
                source(),
                interval=0.01,
            )
        ]

        assert ": heartbeat\n\n" in events

        assert events[-1] == ("data: completed\n\n")

    asyncio.run(run())


def test_sse_stream_without_delay():

    async def source():

        yield "data: first\n\n"
        yield "data: second\n\n"

    async def run():

        events = [
            event
            async for event in with_heartbeat(
                source(),
                interval=10,
            )
        ]

        assert events == [
            "data: first\n\n",
            "data: second\n\n",
        ]

    asyncio.run(run())
