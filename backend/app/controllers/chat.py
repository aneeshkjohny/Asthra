"""Controller: the list of models, and the turns of a chat."""
import json
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import aclosing
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from .. import model_server, providers
from ..models import conversation, message, project, skills
from ..providers.base import Unavailable
from ..schemas import TurnIn
from ..services import turns
from ..services.chat import Chats, NotAllowed

router = APIRouter()
PROTOCOL = 1  # see docs/reply-stream.md for when this changes


@router.get("/api/models")
async def list_models() -> Any:
    server = providers.current()
    try:
        return await server.list_models(timeout=10)
    except Unavailable as e:
        raise HTTPException(502, f"Ollama unreachable at {model_server.shown(server.address)}: {e}") from None


async def _as_sse(events: AsyncGenerator[turns.Event | None]) -> AsyncIterator[str]:
    """The events as docs/reply-stream.md describes them."""
    extra = {"protocol": PROTOCOL}  # in the first one
    async with aclosing(events) as listening:  # so that a lost connection is noticed at once
        async for event in listening:
            if event is None:
                yield ": waiting\n\n"
                continue
            yield f"data: {json.dumps({**event, **extra})}\n\n"
            extra = {}


def chats() -> Chats:
    """The service, with the model server that is the chosen one now. A reply stays on it to its end."""
    return Chats(providers.current(), conversation, message, project, skills)


@router.post("/api/conversations/{conv_id}/turns")
async def add_turn(conv_id: str, body: TurnIn,
                   service: Annotated[Chats, Depends(chats)]) -> StreamingResponse:
    """Add a message to a chat, or answer the last one again, and stream the reply.

    Every stream ends with exactly one `done` or `error` event, sent once the reply has been saved.
    """
    try:
        turn = await service.start(conv_id, body)
    except turns.Busy:
        raise HTTPException(409, "This chat is still getting a reply. Stop it, or wait for it.") from None
    except (NotAllowed, turns.NothingToAnswer) as e:
        raise HTTPException(400, str(e)) from None
    except turns.NotFound as e:
        raise HTTPException(404, str(e)) from None
    return StreamingResponse(_as_sse(turn.listen()), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/api/conversations/{conv_id}/stop")
async def stop(conv_id: str) -> dict[str, bool]:
    """End the reply that is being written. What there is of it has been saved when this answers."""
    return {"stopped": await turns.stop(conv_id)}
