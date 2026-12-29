"""One reply: what goes to the model, and its answer with the tools it asks for along the way."""
from collections.abc import AsyncIterator
from dataclasses import replace
from typing import Any

from fastapi.concurrency import run_in_threadpool

from .. import tools
from ..providers.base import Delta, Failed, Provider, Request, ToolCalls, TooLong, Usage
from ..schemas import TurnIn
from . import context, prompt, turns

# How often the model may ask for tools in one reply. They are fast and local; this
# guards against a model that keeps asking.
MAX_ROUNDS = 6
MAX_ATTEMPTS = 4  # to fit a prompt into the model's window


async def reply(server: Provider, conv: dict[str, Any], body: TurnIn, invoked: list[str],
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
            async for event in generate(server, request):
                while warnings:
                    yield {"type": "warning", "text": warnings.pop(0)}
                yield event
            return
        except TooLong as e:
            scale = max(scale * 1.1, 1.02 * e.tokens / context.prompt_tokens(request.messages, request.tools))


async def generate(server: Provider, request: Request) -> AsyncIterator[dict[str, Any]]:
    """The events of a reply, for the browser. The last one is `done` or `error`.

    Raises TooLong, before any event, if the request does not fit and may not be truncated.
    """
    messages = list(request.messages)  # grows with each round of tools
    request = replace(request, messages=messages)
    usage = Usage()
    reason = "tool_limit"  # kept if every round asked for another tool

    for _ in range(MAX_ROUNDS):
        calls: list[dict[str, Any]] = []
        failed: Failed | None = None
        async for event in server.stream_chat(request):
            if isinstance(event, Delta):
                if event.thinking:
                    yield {"type": "thinking", "text": event.thinking}
                if event.content:
                    yield {"type": "delta", "text": event.content}
            elif isinstance(event, ToolCalls):
                calls = event.calls
            elif isinstance(event, Failed):
                failed = event
            else:
                usage += event.usage
                reason = event.reason
        if failed:
            status = {"status": failed.status} if failed.status else {}
            yield {"type": "error", "text": failed.message, "code": failed.code, **status}
            return
        if not calls or not request.tools:  # never run tools that were not offered
            break

        request = replace(request, truncate=True)  # by now it is too late to choose what to drop
        messages.append({"role": "assistant", "content": "", "tool_calls": calls})
        for call in calls:
            name, args = call["function"].get("name", ""), call["function"]["arguments"]
            result = await run_in_threadpool(tools.execute, name, args)
            messages.append({"role": "tool", "name": name, "content": result})
            yield {"type": "tool", "name": name, "args": args, "result": result}
    else:
        reason = "tool_limit"

    yield {"type": "done", "reason": reason, "stats": {
        "duration_s": round(usage.total_ns / 1e9, 2),
        "eval_count": usage.reply_tokens,
        "eval_duration_s": round((usage.reply_tokens and usage.reply_ns / 1e9) or 0, 2),
        "prompt_eval_count": usage.prompt_tokens,
    }}
