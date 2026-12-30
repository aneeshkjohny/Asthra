"""Fetching a file whose size and checksum are known beforehand. It can be larger than the memory."""
import hashlib
import os
from asyncio import create_task, shield, sleep, to_thread, wait
from collections.abc import Callable
from functools import partial
from typing import TypedDict, TypeVar
from urllib.parse import urlsplit

import httpx

from .logging_setup import log
from .providers.base import Report, Unavailable

_PIECE = 8 * 1024 * 1024
_TRIES = 4  # in a row that bring nothing new. Large files often break off on the way
_PAUSE = 2.0  # seconds between them
T = TypeVar("T")


class Source(TypedDict):
    url: str
    size: int
    sha256: str


async def in_thread(work: Callable[[], T]) -> T:
    """If this is cancelled, the work still ends first. Then its files can be closed and removed."""
    task = create_task(to_thread(work))
    try:
        return await shield(task)
    finally:
        await wait([task])


def _size(path: str) -> int:
    return os.path.getsize(path) if os.path.exists(path) else 0


async def _checksum(path: str) -> str:
    checksum = hashlib.sha256()
    with open(path, "rb") as file:
        while piece := await in_thread(partial(file.read, _PIECE)):
            await in_thread(partial(checksum.update, piece))
    return checksum.hexdigest()


async def _go_on(source: Source, path: str, there: int, report: Report) -> int:
    """Fetch the rest of a file. Returns how large it is now."""
    host = urlsplit(source["url"]).hostname
    asked = {"Accept-Encoding": "identity"} | ({"Range": f"bytes={there}-"} if there else {})
    async with (httpx.AsyncClient(timeout=30, follow_redirects=True) as client,
                client.stream("GET", source["url"], headers=asked) as response):
        if response.status_code not in (200, 206):
            raise Unavailable(f"{host} answered with an error (status {response.status_code}).")
        if response.status_code == 200:  # all of it, whatever was asked for
            there = 0
        with open(path, "ab" if there else "wb") as file:
            waiting = bytearray()
            try:
                async for piece in response.aiter_bytes():
                    waiting += piece
                    there += len(piece)
                    if there > source["size"]:
                        break
                    if len(waiting) >= _PIECE:
                        data = bytes(waiting)
                        waiting.clear()  # before writing: that ends also if this is cancelled
                        await in_thread(partial(file.write, data))
                    report(there, source["size"])
            finally:  # also if it broke off: the next time goes on from here
                file.write(waiting)
            return there


async def fetch(source: Source, path: str, report: Report) -> None:
    """Into this file. What is there of it already is not fetched again, and stays if this breaks off."""
    there = furthest = _size(path)
    tries = 0
    while there < source["size"]:
        try:
            there = await _go_on(source, path, there, report)
            break
        except httpx.HTTPError as e:
            there = _size(path)
            tries = 1 if there > furthest else tries + 1
            furthest = max(there, furthest)
            log.warning("A download broke off after %d bytes: %s", there, type(e).__name__)
            if tries == _TRIES:
                raise Unavailable("The download broke off. "
                                  "Is this computer connected to the internet?") from None
            await sleep(_PAUSE)
    report(source["size"], source["size"])
    if there != source["size"] or await _checksum(path) != source["sha256"]:
        os.remove(path)
        raise Unavailable("What came is not the expected file. It was removed again.")
