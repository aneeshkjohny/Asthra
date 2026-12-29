"""Controller: the list of models, and the turns of a chat."""
import json
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import aclosing
from dataclasses import replace
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse

from .. import config, model_server, providers
from ..models import conversation as conversations
from ..models import skills as skills_model
from ..providers.base import Provider, TooLong, Unavailable
from ..schemas import TurnIn
from ..services import chat as chat_service
from ..services import context, prompt, turns

router = APIRouter()
PROTOCOL = 1  # see docs/reply-stream.md for when this changes
MAX_ATTEMPTS = 4  # to fit a prompt into the model's window


@router.get("/api/models")
async def list_models() -> Any:
    server = providers.current()
    try:
        return await server.list_models(timeout=10)
    except Unavailable as e:
        raise HTTPException(502, f"Ollama unreachable at {model_server.shown(server.address)}: {e}") from None


async def _reply(server: Provider, conv: dict[str, Any], body: TurnIn, invoked: list[str],
                 history: list[dict[str, Any]]) -> AsyncIterator[turns.Event]:
    """The events of a reply. `status` and `warning` events come first and are not part of it."""
    system, proj = await run_in_threadpool(prompt.instructions, conv, invoked)
    # Reading attachments (and OCR) can take minutes, so the reader is told about it.
    if any(m.get("attachments") for m in history) or (proj and proj["n_files"]):
        yield {"type": "status", "text": "Reading attachments…"}
    unread: list[str] = []
    details = await server.details(conv["model"])
    entries = await prompt.entries(server, history, "vision" in details.capabilities, unread)
    files = await prompt.project_files(server, proj, unread) if proj else []
    for warning in dict.fromkeys(unread):  # history is read again, so a file can repeat
        yield {"type": "warning", "text": warning}
    yield {"type": "status", "text": "Waiting for the model…"}

    size = context.window(conv["model"], details.context_length)
    room = context.room(size, conv["settings"].get("max_tokens"))
    scale = 1.0  # real tokens for each estimated one
    for attempt in range(MAX_ATTEMPTS):
        request, warnings = prompt.request(conv, body, size, int(room / scale), entries, files, system)
        if attempt == MAX_ATTEMPTS - 1 and not request.truncate:
            request = replace(request, truncate=True)
            warnings.append(f"This chat is longer than {conv['model']} can read at once. "
                            "Some of it may be missing.")
        try:
            async for event in chat_service.generate(server, request):
                while warnings:
                    yield {"type": "warning", "text": warnings.pop(0)}
                yield event
            return
        except TooLong as e:
            scale = max(scale * 1.1, 1.02 * e.tokens / context.prompt_tokens(request.messages, request.tools))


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
                                 lambda history: _reply(server, conv, body, invoked, history))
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
