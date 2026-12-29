"""A test in the playground: one input for one model, without a chat, a project or skills."""
import asyncio
import time
from collections.abc import AsyncIterator

from ..logging_setup import log, where
from ..providers.base import Provider, Request, TooLong
from ..schemas import RunIn
from . import context, turns
from .chat import generate

# What the model is told for each kind of test.
_INSTRUCTIONS = {
    "make": ("Write what the user describes as one complete HTML page. Put its style and its script into the "
             "page. It has no access to the internet, so use nothing from there: no libraries, fonts or "
             "pictures. Answer with the whole page in one code block that starts with ```html, and nothing "
             "else."),
}


class Test(turns.Written):
    """One model and its result."""

    def __init__(self, server: Provider, body: RunIn) -> None:
        super().__init__()
        self.server = server
        self.body = body

    async def write(self) -> None:
        started = time.perf_counter()
        last: turns.Event = {}  # the `done` or `error` event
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
                        else:
                            self.events.put_nowait(event)
        except asyncio.CancelledError:
            pass  # see end()
        except Exception as e:
            log.error("Could not run a test. %s", where(e))
            last = turns.failure("Something went wrong while running the test", "internal")
        self.writing = False
        last = last or {"type": "done", "reason": "stopped"}
        log.info("test task=%s model=%r finish=%s in %.2fs", self.body.task, self.body.model,
                 last.get("reason") or last.get("code"), time.perf_counter() - started)
        self.events.put_nowait(last)
        self.close()


def start(server: Provider, body: RunIn) -> Test:
    """Begin a test. It ends when nobody listens any more."""
    test = Test(server, body)
    test.task = asyncio.create_task(test.write())
    return test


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
