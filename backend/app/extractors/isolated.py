"""Read a file in a process of its own, with a limit on time (and, on Linux, on memory)."""
import asyncio
import json
import os
import sys
from dataclasses import asdict

from ..logging_setup import log
from .base import DAMAGED, Contents, Limits, Unreadable

BACKEND = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
COMMAND = [sys.executable, "-m", "app.extractors.worker"]
KILL_AFTER = 60  # seconds. An extractor stops by itself after half of that, if it can
_slots = asyncio.Semaphore(2)  # each can need a lot of memory


async def read(path: str, name: str, limits: Limits) -> Contents:
    request = json.dumps({"path": path, "name": name, "limits": asdict(limits), "cpu_seconds": KILL_AFTER})
    async with _slots:
        process = await asyncio.create_subprocess_exec(
            *COMMAND, cwd=BACKEND, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL)  # a library's messages can quote the file
        try:
            async with asyncio.timeout(KILL_AFTER):
                output, _ = await process.communicate(request.encode())
        except TimeoutError:
            log.warning("Reading a file took more than %s seconds and was ended", KILL_AFTER)
            raise Unreadable("took too long to read, so that was given up.") from None
        finally:
            if process.returncode is None:  # also when the reply was stopped
                process.kill()
                await process.wait()
    try:
        answer = json.loads(output)
    except ValueError:
        log.warning("The process that reads files ended with code %s", process.returncode)
        raise Unreadable(DAMAGED) from None
    if "failed" in answer:
        raise OSError(answer["failed"])
    if "unreadable" in answer:
        log.warning("Could not read a file: %s", answer["cause"])
        raise Unreadable(answer["unreadable"])
    answer["scans"] = {int(page): picture for page, picture in answer["scans"].items()}
    return Contents(**answer)
