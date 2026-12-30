"""Read a file in a process of its own, with a limit on time (and, on Linux, on memory)."""
import asyncio
import sys
from dataclasses import asdict

from ..isolation import Crashed, ask
from ..logging_setup import log
from .base import DAMAGED, Contents, Limits, Unreadable

COMMAND = [sys.executable, "-m", "app.extractors.worker"]
KILL_AFTER = 60  # seconds. An extractor stops by itself after half of that, if it can
_slots = asyncio.Semaphore(2)  # each can need a lot of memory


async def read(path: str, name: str, limits: Limits) -> Contents:
    request = {"path": path, "name": name, "limits": asdict(limits), "cpu_seconds": KILL_AFTER}
    try:
        async with _slots:
            answer = await ask(COMMAND, request, KILL_AFTER)
    except TimeoutError:
        log.warning("Reading a file took more than %s seconds and was ended", KILL_AFTER)
        raise Unreadable("took too long to read, so that was given up.") from None
    except Crashed:
        raise Unreadable(DAMAGED) from None
    if "failed" in answer:
        raise OSError(answer["failed"])
    if "unreadable" in answer:
        log.warning("Could not read a file: %s", answer["cause"])
        raise Unreadable(answer["unreadable"])
    answer["scans"] = {int(page): picture for page, picture in answer["scans"].items()}
    return Contents(**answer)
