"""Run a model file in a process of its own, with a limit on time (and, on Linux, on memory)."""
import asyncio
import os
import sys
import tempfile
from typing import Any

from ..isolation import Crashed, ask
from ..logging_setup import log
from .base import About, BadPicture, Unusable, Value

COMMAND = [sys.executable, "-m", "app.onnx.worker"]
KILL_AFTER = 120  # seconds
_slot = asyncio.Semaphore(1)  # one model uses all of the processor


async def _ask(request: dict[str, Any]) -> dict[str, Any]:
    cpu_seconds = KILL_AFTER * (os.cpu_count() or 1)
    try:
        async with _slot:
            with tempfile.TemporaryDirectory(prefix="asthra-") as folder:  # an empty one to work in
                limits = {"folder": folder, "cpu_seconds": cpu_seconds}
                answer = await ask(COMMAND, {**request, **limits}, KILL_AFTER)
    except TimeoutError:
        log.warning("A model took more than %s seconds and was ended", KILL_AFTER)
        raise Unusable("took too long, so that was given up.") from None
    except Crashed:
        raise Unusable("stopped unexpectedly. It may be damaged, or need too much memory.") from None
    if "failed" in answer:
        raise OSError(answer["failed"])
    if "bad_picture" in answer:
        raise BadPicture(answer["bad_picture"])
    if "unusable" in answer:
        log.warning("Could not use a model: %s", answer["cause"])
        raise Unusable(answer["unusable"])
    return answer


async def about(model: str) -> About:
    found = await _ask({"want": "about", "model": model})
    inputs, outputs = ([Value(**value) for value in found[side]] for side in ("inputs", "outputs"))
    return About(inputs, outputs, found["metadata"], found["names"])


async def detect(model: str, pictures: list[str], known: int,
                 shapes: bool = False) -> list[dict[str, Any]]:
    """The objects that a model finds in each of these files, see detect.py, or their shapes, see
    outline.py. `known` is how many kinds it knows, or 0. With each picture are the seconds that the
    model took, without loading it."""
    want = "outline" if shapes else "detect"
    return (await _ask({"want": want, "model": model, "pictures": pictures, "known": known}))["pictures"]
