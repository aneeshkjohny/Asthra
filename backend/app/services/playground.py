"""A test in the playground: one input for one model, without a chat, a project or skills."""
import asyncio
import html
import re
import time
from collections.abc import AsyncIterator
from typing import Any

from fastapi.concurrency import run_in_threadpool

from ..logging_setup import log, where
from ..models import run as runs
from ..providers.base import Provider, Request, TooLong
from ..schemas import RunIn
from . import context, repetition, turns
from .chat import generate

# What the model is told for each kind of test.
_INSTRUCTIONS = {
    "make": ("Write what the user describes as one complete HTML page. Put its style and its script into the "
             "page. It has no access to the internet, so use nothing from there: no libraries, fonts or "
             "pictures. Answer with the whole page in one code block that starts with ```html, and nothing "
             "else."),
}
_TITLE_LENGTH = 60

_running: set["Test"] = set()


class Test(turns.Written):
    """One model and its result, which is saved once it is complete."""

    def __init__(self, server: Provider, body: RunIn, run_id: str | None) -> None:
        super().__init__()
        self.server = server
        self.body = body
        self.run_id = run_id  # the run that this is another result of

    async def write(self) -> None:
        started = time.perf_counter()
        last: turns.Event = {}  # the `done` or `error` event
        content = ""
        try:
            if not self.ended:
                self.writing = True
                if turns.slots.locked():
                    self.events.put_nowait({"type": "status", "text": turns.WAITING})
                async with turns.slots:
                    self.events.put_nowait({"type": "status", "text": "Waiting for the model…"})
                    async for event in _answer(self.server, self.body):
                        if event["type"] in ("done", "error"):
                            last = event
                            continue
                        if event["type"] == "delta":
                            content += event["text"]
                        self.events.put_nowait(event)
        except asyncio.CancelledError:
            pass  # see end()
        except Exception as e:
            log.error("Could not run a test. %s", where(e))
            last = turns.failure("Something went wrong while running the test", "internal")
        self.writing = False
        if last.get("type") == "done" and content.strip():
            last = await self._saved(content, last)
        last = last or {"type": "done", "reason": "stopped"}
        log.info("test task=%s model=%r finish=%s in %.2fs", self.body.task, self.body.model,
                 last.get("reason") or last.get("code"), time.perf_counter() - started)
        self.events.put_nowait(last)
        self.close()

    async def _saved(self, content: str, done: turns.Event) -> turns.Event:
        """Save the result, and give the last event with the run that it belongs to."""
        try:
            return {**done, "run": await run_in_threadpool(self._save, content, done)}
        except LookupError:
            return {"type": "error", "code": "not_saved",
                    "text": "This test was deleted in the meantime, so the result was not saved."}
        except Exception as e:
            log.error("Could not save the result of a test. %s", where(e))
            return turns.failure("The result could not be saved", "not_saved")

    def _save(self, content: str, done: turns.Event) -> str:
        if done["reason"] == "repetition":
            content = repetition.once(content)
        given = self.body.model_dump(include={"text"})
        settings = self.body.model_dump(include={"temperature"})
        run_id = self.run_id or runs.add(self.body.task, _title(self.body, content), given, settings)
        runs.add_result(run_id, self.body.model, content, {**done.get("stats", {}), "reason": done["reason"]})
        return run_id

    def close(self) -> None:
        super().close()
        _running.discard(self)


def start(server: Provider, body: RunIn, run_id: str | None = None) -> Test:
    """Begin a test, or another result of the run with this ID. It ends when nobody listens any more."""
    test = Test(server, body, run_id)
    _running.add(test)
    test.task = asyncio.create_task(test.write())
    return test


def again(run: dict[str, Any], model: str) -> RunIn:
    """The same input and settings for another model."""
    return RunIn(task=run["task"], model=model, **run["input"], **run["settings"])


async def stop_all() -> None:
    tests = list(_running)
    for test in tests:
        test.end("stopped")
    await asyncio.gather(*(test.closed.wait() for test in tests))


def _title(body: RunIn, content: str) -> str:
    """The title of the page that was written, or else the beginning of the input."""
    found = re.search(r"<title[^>]*>(.*?)</title>", content, re.IGNORECASE | re.DOTALL)
    title = " ".join(html.unescape(found[1]).split()) if found else ""
    return (title or " ".join(body.text.split()))[:_TITLE_LENGTH]


async def _answer(server: Provider, body: RunIn) -> AsyncIterator[turns.Event]:
    details = await server.details(body.model)
    request = Request(body.model, [{"role": "system", "content": _INSTRUCTIONS[body.task]},
                                   {"role": "user", "content": body.text}],
                      body.temperature, context.window(body.model, details.context_length))
    try:
        async for event in generate(server, request):
            yield event
    except TooLong:
        yield {"type": "error", "code": "too_long",
               "text": f"This input is longer than {body.model} can read at once. "
                       "Shorten it, or choose a model that can read more."}
