import asyncio

import pytest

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


def test_heartbeat_closes_underlying_stream():
    async def run():
        closed = asyncio.Event()

        async def source():
            try:
                yield "data: first\n\n"

                await asyncio.sleep(10)

                yield "data: unexpected\n\n"

            finally:
                closed.set()

        stream = with_heartbeat(
            source(),
            interval=1,
        )

        try:
            first = await anext(stream)

            assert first == "data: first\n\n"

        finally:
            await stream.aclose()

        assert closed.is_set()

    asyncio.run(run())


def test_heartbeat_propagates_source_error():
    async def source():
        yield "data: first\n\n"

        raise RuntimeError("Simulated stream failure")

    async def run():
        stream = with_heartbeat(
            source(),
            interval=1,
        )

        try:
            first = await anext(stream)

            assert first == "data: first\n\n"

            with pytest.raises(
                RuntimeError,
                match="Simulated stream failure",
            ):
                await anext(stream)

        finally:
            await stream.aclose()

    asyncio.run(run())


def test_close_during_pending_heartbeat():
    async def run():
        closed = asyncio.Event()

        async def source():
            try:
                await asyncio.sleep(10)

                yield "data: unexpected\n\n"

            finally:
                closed.set()

        stream = with_heartbeat(
            source(),
            interval=0.01,
        )

        try:
            event = await asyncio.wait_for(
                anext(stream),
                timeout=3,
            )

            assert event == ": heartbeat\n\n"

        finally:
            await stream.aclose()

        assert closed.is_set()

    asyncio.run(run())
