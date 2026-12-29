"""A turn of a chat: a question and its reply, both saved here.

The reply is written in a task of its own, so it is saved however it ends: complete, failed, stopped
by the reader, or because the browser went away.
"""
import asyncio
import time
from collections.abc import AsyncGenerator, AsyncIterator, Callable
from dataclasses import dataclass, field
from typing import Any

from fastapi.concurrency import run_in_threadpool

from .. import config
from ..logging_setup import log, request_id, where
from . import repetition
from .stores import Messages

Event = dict[str, Any]  # as described in docs/reply-stream.md
HEARTBEAT_SECONDS = 15
WAITING = "Waiting for another reply to finish…"
STOPPED = "*(Stopped.)*"
INTERRUPTED = "*(Reply interrupted.)*"
REPEATED = "*(Stopped: the model kept repeating itself.)*"

_running: dict[str, "Turn"] = {}  # by chat
slots = asyncio.Semaphore(config.MAX_GENERATIONS)  # also for the tests in the playground


class Busy(Exception):
    """The chat is still getting a reply."""


class NotFound(Exception):
    """The chat, or the message to replace, is gone."""


class NothingToAnswer(Exception):
    """The chat has no message by the user."""


@dataclass
class Question:
    content: str
    attachments: list[dict[str, Any]] = field(default_factory=list)
    replaces: str | None = None  # the message whose place it takes, together with what followed


class Written:
    """What a model writes in a task of its own while somebody listens."""

    def __init__(self) -> None:
        self.events: asyncio.Queue[Event | None] = asyncio.Queue()
        self.ended = ""  # early, that is: "stopped" by the reader or "interrupted"
        self.writing = False
        self.task: asyncio.Task[None] | None = None
        self.closed = asyncio.Event()

    async def listen(self) -> AsyncGenerator[Event | None]:
        """The events, for the one who asked. The writing ends when they stop listening.

        None means that nothing has happened for a while.
        """
        try:
            while True:
                try:
                    event = await asyncio.wait_for(self.events.get(), HEARTBEAT_SECONDS)
                except TimeoutError:
                    yield None
                    continue
                if event is None:
                    return
                yield event
        finally:
            self.end("interrupted")

    def end(self, how: str) -> None:
        """End the writing early. It has no effect once everything is written."""
        self.ended = self.ended or how
        if self.writing and self.task:
            self.writing = False
            self.task.cancel()

    def close(self) -> None:
        self.events.put_nowait(None)
        self.closed.set()


class Turn(Written):
    def __init__(self, messages: Messages, chat: str, model: str, regenerate: bool) -> None:
        super().__init__()
        self.messages = messages
        self.chat = chat
        self.model = model
        self.regenerate = regenerate
        self.content = self.thinking = ""
        self.tools: list[dict[str, Any]] = []
        self.sources: list[dict[str, Any]] = []  # the parts of long files that the model got

    async def write(self, history: list[dict[str, Any]], events: AsyncIterator[Event]) -> None:
        started = time.perf_counter()
        last: Event = {}  # the `done` or `error` event
        try:
            if not self.ended:
                self.writing = True
                if slots.locked():
                    self.events.put_nowait({"type": "status", "text": WAITING})
                async with slots:
                    async for event in events:
                        if event["type"] in ("done", "error"):
                            last = event
                        else:
                            self._collect(event)
                            self.events.put_nowait(event)
        except asyncio.CancelledError:
            pass  # see end()
        except Exception as e:
            log.error("Could not produce the reply. %s", where(e))
            last = failure("Something went wrong while preparing the reply", "internal")
        self.writing = False
        if not last and self.ended == "stopped":
            last = {"type": "done", "reason": "stopped"}
        try:
            await run_in_threadpool(self._save, last)
        except LookupError:
            pass  # the chat was deleted
        except Exception as e:
            log.error("Could not save the reply. %s", where(e))
            last = failure("The reply could not be saved", "not_saved")
        _log_reply(self.model, history, last, started)
        self.events.put_nowait(last or {"type": "error", "text": "The reply was interrupted.",
                                        "code": "interrupted"})
        self.close()

    def _collect(self, event: Event) -> None:
        if event["type"] == "delta":
            self.content += event["text"]
        elif event["type"] == "thinking":
            self.thinking += event["text"]
        elif event["type"] == "tool":
            self.tools.append({k: event[k] for k in ("name", "args", "result")})
        elif event["type"] == "sources":
            self.sources = event["files"]

    def _save(self, last: Event) -> None:
        """Save the reply, marked if it is not complete. A new reply that failed never replaces an old one."""
        mark = "" if last.get("type") == "done" else INTERRUPTED
        if last.get("reason") == "stopped":
            mark = STOPPED
        elif last.get("reason") == "repetition":
            mark = REPEATED  # the loop is kept once: the model reads this with the next question
            self.content, self.thinking = repetition.once(self.content), repetition.once(self.thinking)
        worth_saving = self.content or (mark != STOPPED and (self.thinking or self.tools))
        if not worth_saving or (mark == INTERRUPTED and self.regenerate):
            return
        content = f"{self.content}\n\n{mark}".strip() if mark else self.content
        self.messages.add(self.chat, "assistant", content, thinking=self.thinking or None,
                          tools=self.tools, sources=self.sources, replace_last=self.regenerate)

    def close(self) -> None:
        super().close()
        _running.pop(self.chat, None)


async def start(messages: Messages, chat: str, model: str, question: Question | None,
                reply: Callable[[list[dict[str, Any]]], AsyncIterator[Event]]) -> Turn:
    """Save the question and begin the reply. Without a question, the last one is answered again.

    `reply` gets the chat's messages, which end with the question, and gives the events of the reply.
    Raises Busy, NotFound or NothingToAnswer. Then nothing has changed.
    """
    if chat in _running:
        raise Busy
    turn = _running[chat] = Turn(messages, chat, model, regenerate=question is None)
    try:
        history = await run_in_threadpool(_ask, messages, chat, question)
    except BaseException:
        turn.close()
        raise
    turn.task = asyncio.create_task(turn.write(history, reply(history)))
    return turn


def _ask(messages: Messages, chat: str, question: Question | None) -> list[dict[str, Any]]:
    if question:
        try:
            messages.add(chat, "user", question.content, question.attachments, replaces=question.replaces)
        except LookupError as e:
            raise NotFound(str(e)) from None
        messages.auto_title(chat, question.content)
    history = messages.list_for(chat)
    if not question and history and history[-1]["role"] == "assistant":
        history.pop()  # it stays in the chat until the new one is there
    if not any(m["role"] == "user" for m in history):
        raise NothingToAnswer("There is no message to answer")
    return history


def is_running(chat: str) -> bool:
    return chat in _running


async def stop(chat: str, how: str = "stopped") -> bool:
    """End the chat's reply, if one is being written, and wait until it is saved."""
    turn = _running.get(chat)
    if not turn:
        return False
    turn.end(how)
    await turn.closed.wait()
    return True


async def stop_all(how: str = "stopped") -> None:
    await asyncio.gather(*(stop(chat, how) for chat in list(_running)))


def failure(what: str, code: str) -> Event:
    text = f"{what} (request ID {request_id.get()}). The server log has the details."
    return {"type": "error", "text": text, "code": code}


def _log_reply(model: str, history: list[dict[str, Any]], last: Event, started: float) -> None:
    """One line about a reply. `last` is its done or error event."""
    attachments = [a for m in history for a in (m.get("attachments") or [])]
    size = sum(a["size"] for a in attachments if isinstance(a.get("size"), int))
    stats = last.get("stats", {})
    if last.get("type") == "done":
        outcome = f"finish={last['reason']}"
    else:  # no last event: the browser went away
        outcome = f"error={last.get('code', 'interrupted')}"
        if "status" in last:
            outcome += f" status={last['status']}"
    log.info("chat model=%r messages=%d attachments=%d attachment_bytes=%d %s "
             "prompt_tokens=%s reply_tokens=%s in %.2fs",
             model, len(history), len(attachments), size, outcome,
             stats.get("prompt_eval_count", "-"), stats.get("eval_count", "-"), time.perf_counter() - started)
