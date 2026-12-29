"""A turn of a chat: what goes to the model, and its answer with the tools it asks for along the way."""
from collections.abc import AsyncIterator
from contextlib import aclosing
from dataclasses import dataclass, replace
from typing import Any

from fastapi.concurrency import run_in_threadpool

from .. import config, tools
from ..providers.base import Delta, Failed, Provider, Request, ToolCalls, TooLong, Usage
from ..schemas import TurnIn
from . import context, prompt, repetition, turns
from .stores import Conversations, Messages, Projects, Skills

# How often the model may ask for tools in one reply. They are fast and local; this
# guards against a model that keeps asking.
MAX_ROUNDS = 6
MAX_ATTEMPTS = 4  # to fit a prompt into the model's window


class NotAllowed(Exception):
    """The settings of the app rule this out."""


@dataclass(frozen=True)
class Chats:
    """Takes questions and has them answered by the model server, with what the repositories hold."""
    server: Provider
    conversations: Conversations
    messages: Messages
    projects: Projects
    skills: Skills

    async def start(self, chat: str, body: TurnIn) -> turns.Turn:
        """Save the question and begin its reply, which can then be listened to.

        Raises NotAllowed, turns.NotFound, turns.Busy or turns.NothingToAnswer. Then nothing has changed.
        """
        conv = await run_in_threadpool(self.conversations.get, chat)
        if not conv:
            raise turns.NotFound("Conversation not found")
        conv["model"] = body.model or conv["model"]
        if not config.ALLOW_CLOUD_MODELS and self.server.is_cloud_model(conv["model"]):
            raise NotAllowed("Cloud models are disabled on this server")
        text, invoked = await run_in_threadpool(self.skills.extract_invocations, body.content)
        question = None if body.regenerate else turns.Question(text, body.attachments, body.replaces)
        return await turns.start(self.messages, chat, conv["model"], question,
                                 lambda history: self._reply(conv, body, invoked, history))

    async def _reply(self, conv: dict[str, Any], body: TurnIn, invoked: list[str],
                     history: list[dict[str, Any]]) -> AsyncIterator[turns.Event]:
        """The events of a reply. `status` and `warning` events come first and are not part of it."""
        system, proj = await run_in_threadpool(prompt.instructions, self.projects, self.skills, conv, invoked)
        # Reading attachments (and OCR) can take minutes, so the reader is told about it.
        if any(m.get("attachments") for m in history) or (proj and proj["n_files"]):
            yield {"type": "status", "text": "Reading attachments…"}
        unread: list[str] = []
        details = await self.server.details(conv["model"])
        size = context.window(conv["model"], details.context_length)
        room = context.room(size, conv["settings"].get("max_tokens"))
        material = await prompt.gather(self.server, self.projects, history, system, proj,
                                       "vision" in details.capabilities, room, unread)
        for warning in dict.fromkeys(unread):  # history is read again, so a file can repeat
            yield {"type": "warning", "text": warning}
        yield {"type": "status", "text": "Waiting for the model…"}

        scale = 1.0  # real tokens for each estimated one
        for attempt in range(MAX_ATTEMPTS):
            request, warnings, sources = prompt.request(conv, body, size, int(room / scale), material)
            if attempt == MAX_ATTEMPTS - 1 and not request.truncate:
                request = replace(request, truncate=True)
                warnings.append(f"This chat is longer than {conv['model']} can read at once. "
                                "Some of it may be missing.")
            try:
                async for event in generate(self.server, request):
                    while warnings:
                        yield {"type": "warning", "text": warnings.pop(0)}
                    if sources:
                        yield {"type": "sources", "files": sources}
                        sources = []
                    yield event
                return
            except TooLong as e:
                guess = context.prompt_tokens(request.messages, request.tools)
                scale = max(scale * 1.1, 1.02 * e.tokens / guess)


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
        thinking = content = ""
        unchecked = 0  # characters
        async with aclosing(server.stream_chat(request)) as answer:  # the server stops when this is left
            async for event in answer:
                if isinstance(event, Delta):
                    if event.thinking:
                        yield {"type": "thinking", "text": event.thinking}
                    if event.content:
                        yield {"type": "delta", "text": event.content}
                    thinking += event.thinking
                    content += event.content
                    unchecked += len(event.thinking) + len(event.content)
                    if unchecked >= repetition.CHECK_EVERY:
                        unchecked = 0
                        if repetition.loops(thinking) or repetition.loops(content):
                            yield {"type": "done", "reason": "repetition"}
                            return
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
