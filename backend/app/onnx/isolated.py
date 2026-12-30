"""Run a model file in a process of its own, with a limit on time (and, on Linux, on memory)."""
import asyncio
import os
import sys
import tempfile
from typing import TYPE_CHECKING, Any

from ..isolation import Crashed, ask
from ..logging_setup import log
from .base import NONE_HERE, About, Unusable, Value

if TYPE_CHECKING:
    import numpy as np  # it is missing where there is no ONNX Runtime, and the app starts without it

COMMAND = [sys.executable, "-m", "app.onnx.worker"]
KILL_AFTER = 120  # seconds
_slot = asyncio.Semaphore(1)  # one model uses all of the processor


async def _ask(request: dict[str, Any]) -> dict[str, Any]:
    cpu_seconds = KILL_AFTER * (os.cpu_count() or 1)
    try:
        async with _slot:
            answer = await ask(COMMAND, {**request, "cpu_seconds": cpu_seconds}, KILL_AFTER)
    except TimeoutError:
        log.warning("A model took more than %s seconds and was ended", KILL_AFTER)
        raise Unusable("took too long, so that was given up.") from None
    except Crashed:
        raise Unusable("stopped unexpectedly. It may be damaged, or need too much memory.") from None
    if "failed" in answer:
        raise OSError(answer["failed"])
    if "unusable" in answer:
        log.warning("Could not use a model: %s", answer["cause"])
        raise Unusable(answer["unusable"])
    return answer


async def about(model: str) -> About:
    with tempfile.TemporaryDirectory(prefix="asthra-") as folder:
        found = await _ask({"want": "about", "model": model, "folder": folder})
    inputs, outputs = ([Value(**value) for value in found[side]] for side in ("inputs", "outputs"))
    return About(inputs, outputs, found["metadata"], found["names"])


async def run(model: str, values: "np.ndarray") -> list["np.ndarray"]:
    """The outputs of a model for its one input."""
    try:
        import numpy as np
    except ImportError:
        raise Unusable(NONE_HERE) from None
    with tempfile.TemporaryDirectory(prefix="asthra-") as folder:
        np.save(os.path.join(folder, "input.npy"), values, allow_pickle=False)
        found = await _ask({"want": "run", "model": model, "folder": folder})
        return [np.load(os.path.join(folder, name), allow_pickle=False) for name in found["outputs"]]
