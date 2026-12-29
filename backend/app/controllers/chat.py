"""Controller: the list of models, and the turns of a chat."""
import json
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import aclosing
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse

from .. import config, model_server, providers
from ..models import conversation as conversations
from ..models import skills as skills_model
from ..providers.base import Unavailable
from ..schemas import TurnIn
from ..services import chat as chat_service
from ..services import turns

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


@router.post("/api/conversations/{conv_id}/turns")
async def add_turn(conv_id: str, body: TurnIn) -> StreamingResponse:
    """Add a message to a chat, or answer the last one again, and stream the reply.

    Every stream ends with exactly one `done` or `error` event, sent once the reply has been saved.
    """
    conv = await run_in_threadpool(conversations.get, conv_id)
    if not conv:
        raise HTTPException(404, "Conversation not found")
    conv["model"] = body.model or conv["model"]
    server = providers.current()  # once: a reply stays on the server it started on
    if not config.ALLOW_CLOUD_MODELS and server.is_cloud_model(conv["model"]):
        raise HTTPException(400, "Cloud models are disabled on this server")
    text, invoked = await run_in_threadpool(skills_model.extract_invocations, body.content)
    question = None if body.regenerate else turns.Question(text, body.attachments, body.replaces)
    try:
        turn = await turns.start(conv_id, conv["model"], question,
                                 lambda history: chat_service.reply(server, conv, body, invoked, history))
    except turns.Busy:
        raise HTTPException(409, "This chat is still getting a reply. Stop it, or wait for it.") from None
    except LookupError as e:
        raise HTTPException(400 if body.regenerate else 404, str(e)) from None
    return StreamingResponse(_as_sse(turn.listen()), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/api/conversations/{conv_id}/stop")
async def stop(conv_id: str) -> dict[str, bool]:
    """End the reply that is being written. What there is of it has been saved when this answers."""
    return {"stopped": await turns.stop(conv_id)}
