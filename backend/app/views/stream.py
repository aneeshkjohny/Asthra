"""View layer: the events of a reply as docs/reply-stream.md describes them."""
import json
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import aclosing
from typing import Any

from fastapi.responses import StreamingResponse

PROTOCOL = 1  # see docs/reply-stream.md for when this changes


async def _as_sse(events: AsyncGenerator[dict[str, Any] | None]) -> AsyncIterator[str]:
    extra = {"protocol": PROTOCOL}  # in the first one
    async with aclosing(events) as listening:  # so that a lost connection is noticed at once
        async for event in listening:
            if event is None:
                yield ": waiting\n\n"
                continue
            yield f"data: {json.dumps({**event, **extra})}\n\n"
            extra = {}


def answer(events: AsyncGenerator[dict[str, Any] | None]) -> StreamingResponse:
    return StreamingResponse(_as_sse(events), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
