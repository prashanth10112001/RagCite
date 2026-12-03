import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import aclosing, suppress

from anyio import CancelScope


def sse_event(
    event_type: str,
    **payload,
) -> str:

    data = {
        "type": event_type,
        **payload,
    }

    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"


async def with_heartbeat(
    stream: AsyncIterator[str],
    interval: float = 15,
) -> AsyncIterator[str]:

    pending = None

    async with aclosing(stream):
        try:
            while True:
                if pending is None:
                    pending = asyncio.create_task(anext(stream))

                done, _ = await asyncio.wait(
                    {pending},
                    timeout=interval,
                )

                if not done:
                    yield ": heartbeat\n\n"
                    continue

                task = pending
                pending = None

                try:
                    event = task.result()

                except StopAsyncIteration:
                    break

                yield event

        finally:
            if pending is not None:
                pending.cancel()

                with CancelScope(shield=True):
                    with suppress(
                        asyncio.CancelledError,
                        StopAsyncIteration,
                    ):
                        await pending
