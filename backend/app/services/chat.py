"""One reply: the model's answer, with the tools it asks for along the way."""
from collections.abc import AsyncIterator
from dataclasses import replace
from typing import Any

from fastapi.concurrency import run_in_threadpool

from .. import tools
from ..providers.base import Delta, Failed, Provider, Request, ToolCalls, Usage

# How often the model may ask for tools in one reply. They are fast and local; this
# guards against a model that keeps asking.
MAX_ROUNDS = 6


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
