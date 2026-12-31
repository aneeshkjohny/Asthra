"""Run a model file in a process of its own, with a limit on time (and, on Linux, on memory)."""
import asyncio
import os
import sys
import tempfile
from collections.abc import AsyncGenerator, Iterator
from contextlib import aclosing, contextmanager
from typing import Any

from ..isolation import Crashed, ask, ask_parts
from ..logging_setup import log
from .base import About, BadPicture, Unusable, Value

COMMAND = [sys.executable, "-m", "app.onnx.worker"]
LISTEN = [sys.executable, "-m", "app.onnx.listener"]
KILL_AFTER = 120  # seconds
PIECE_AFTER = 600  # the same for half a minute of speech, which a slow computer may have to try again
_slot = asyncio.Semaphore(1)  # one model uses all of the processor


@contextmanager
def _limits(seconds: int) -> Iterator[dict[str, Any]]:
    """What each request has as well: an empty folder to work in, and a limit on the time."""
    try:
        with tempfile.TemporaryDirectory(prefix="asthra-") as folder:
            yield {"folder": folder, "cpu_seconds": seconds * (os.cpu_count() or 1)}
    except TimeoutError:
        log.warning("A model took too long and was ended")
        raise Unusable("took too long, so that was given up.") from None
    except Crashed:
        raise Unusable("stopped unexpectedly. It may be damaged, or need too much memory.") from None


def _checked(answer: dict[str, Any]) -> dict[str, Any]:
    if "failed" in answer:
        raise OSError(answer["failed"])
    if "bad_picture" in answer:
        raise BadPicture(answer["bad_picture"])
    if "unusable" in answer:
        log.warning("Could not use a model: %s", answer["cause"])
        raise Unusable(answer["unusable"])
    return answer


async def _ask(request: dict[str, Any]) -> dict[str, Any]:
    async with _slot:
        with _limits(KILL_AFTER) as limits:
            return _checked(await ask(COMMAND, {**request, **limits}, KILL_AFTER))


async def about(model: str) -> About:
    found = await _ask({"want": "about", "model": model})
    inputs, outputs = ([Value(**value) for value in found[side]] for side in ("inputs", "outputs"))
    return About(inputs, outputs, found["metadata"], found["names"])


async def detect(model: str, pictures: list[str], known: int, want: str = "detect") -> list[dict[str, Any]]:
    """The objects that a model finds in each of these files, see detect.py. It can also `outline` them or
    estimate the `depth`, see the files of these names. `known` is how many kinds it knows, or 0. With
    each picture are the seconds that the model took, without loading it."""
    return (await _ask({"want": want, "model": model, "pictures": pictures, "known": known}))["pictures"]


async def transcribe(files: dict[str, str], sound: str,
                     language: str | None) -> AsyncGenerator[dict[str, Any]]:
    """What is said in a sound: the `language` (a code such as "en"), each sentence as soon as it is known,
    with the seconds `from` and `to` which it was said, and now and then `at`: so much of it is done."""
    request = {"files": files, "sound": sound, "language": language}
    async with _slot:
        with _limits(24 * 3600) as limits:
            async with aclosing(ask_parts(LISTEN, {**request, **limits}, PIECE_AFTER)) as parts:
                async for part in parts:
                    yield _checked(part)
