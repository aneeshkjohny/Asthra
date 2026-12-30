"""A model file that is the body of a request. It can be larger than the memory."""
import hashlib
import shutil
from typing import BinaryIO

from fastapi import HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from .. import config

_KEEP_FREE = 1_000_000_000  # bytes, on the disk with the data
_PIECE = 4 * 1024 * 1024


def size_of(request: Request) -> int:
    try:
        return int(request.headers["content-length"])
    except (KeyError, ValueError):
        raise HTTPException(411, "The size of the file is missing.") from None


def check_space(size: int) -> None:
    if shutil.disk_usage(config.DATA_DIR).free < size + _KEEP_FREE:
        raise HTTPException(507, "There is not enough space on the disk for this file.")


async def receive(request: Request, file: BinaryIO, start: bytes = b"", otherwise: str = "") -> str:
    """Write the body into a file. Returns its SHA-256. One that does not begin like this is refused."""
    checksum = hashlib.sha256()

    def keep(piece: bytes) -> None:
        checksum.update(piece)
        file.write(piece)

    waiting, checked = bytearray(), not start
    async for chunk in request.stream():
        waiting += chunk
        if not checked and len(waiting) >= len(start):
            checked = waiting.startswith(start)
            if not checked:
                break
        if len(waiting) >= _PIECE:
            await run_in_threadpool(keep, bytes(waiting))
            waiting.clear()
    if not checked:
        raise HTTPException(415, otherwise)
    await run_in_threadpool(keep, bytes(waiting))
    return checksum.hexdigest()
