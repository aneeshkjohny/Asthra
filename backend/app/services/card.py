"""Whose turn it is on the graphics card. It rarely has room for two.

Replies share it, up to ASTHRA_MAX_GENERATIONS of them. A program other than the model server gets it alone.
"""
import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any

from .. import config, model_server
from ..providers.base import Provider

WAITING = "Waiting for another reply or test to finish…"
Say = Callable[[dict[str, Any]], None]  # takes an event, as described in docs/reply-stream.md

_places = asyncio.Semaphore(config.MAX_GENERATIONS)
_program = asyncio.Lock()  # one other program at a time


@asynccontextmanager
async def shared(say: Say) -> AsyncIterator[None]:
    """For a reply, and for a test that a model of the model server or of Asthra itself answers."""
    if _places.locked():
        say({"type": "status", "text": WAITING})
    async with _places:
        yield


@asynccontextmanager
async def alone(server: Provider, say: Say) -> AsyncIterator[None]:
    """For another program on this computer. Replies wait until it is done, and their models leave the card.

    A model server on another computer has a card of its own. Then only other programs are waited for.
    """
    if _program.locked():
        say({"type": "status", "text": WAITING})
    async with _program:
        taken = 0
        try:
            if model_server.on_this_computer(server.address):
                told = False
                while taken < config.MAX_GENERATIONS:
                    if _places.locked() and not told:
                        say({"type": "status", "text": WAITING})
                        told = True
                    await _places.acquire()
                    taken += 1
                await server.leave_the_card()
            yield
        finally:
            for _ in range(taken):
                _places.release()
