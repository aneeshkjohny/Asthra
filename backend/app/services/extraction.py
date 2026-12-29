"""The text of attached files. Each is read once, and what was read is kept until the file goes."""
import asyncio
import os
from dataclasses import dataclass, field
from weakref import WeakValueDictionary

from fastapi.concurrency import run_in_threadpool

from .. import config, ingest
from ..logging_setup import log
from ..models import extraction as stored
from ..providers.base import Provider, Unavailable

VERSION = 1  # add one when a change to ingest.py or to this file makes the result differ
TOO_LONG = "only the first {:,} characters were read."
_locks: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()  # no file is read twice at once


@dataclass
class Extraction:
    text: str
    notes: list[str]  # what was left out, to be said after the file's name
    readable: bool = True
    images: list[str] = field(default_factory=list)  # pages that nobody could read, for a vision model


def _extractor() -> str:
    """Names everything that the result depends on, apart from the file."""
    return f"{VERSION} {config.MAX_EXTRACT_CHARS} {config.MAX_OCR_PAGES} {config.OCR_MODEL}"


async def read(server: Provider | None, path: str, name: str, kind: str) -> Extraction:
    """The text of a file. Without a server, scanned pages are left for a later call to read."""
    file_id, extractor = os.path.basename(path), _extractor()
    async with _locks.setdefault(file_id, asyncio.Lock()):
        if known := await run_in_threadpool(stored.get, file_id, extractor):
            return Extraction(*known)
        result, finished = await _read(server, path, name, kind)
        if finished and os.path.isfile(path):  # it can have been deleted meanwhile
            await run_in_threadpool(stored.put, file_id, extractor, result.text, result.notes,
                                    result.readable)
        return result


async def prepare(path: str, name: str, kind: str) -> None:
    """Read a file that was just added, so that the first message about it need not wait."""
    try:
        if kind != "image":
            await read(None, path, name, kind)
    except Exception as e:  # said when a message needs the file
        log.warning("Could not read a file that was added: %s", type(e).__name__)


async def _read(server: Provider | None, path: str, name: str, kind: str) -> tuple[Extraction, bool]:
    """What the file says, and whether reading it again would give the same."""
    limits = ingest.Limits(chars=config.MAX_EXTRACT_CHARS, scans=config.MAX_OCR_PAGES)
    try:
        contents = await run_in_threadpool(ingest.read, path, name, kind, limits)
    except ingest.Unreadable as e:
        log.warning("Could not read a file: %s", type(e.__cause__ or e).__name__)
        return Extraction("", [str(e)], readable=False), True
    if contents.scans and not server:
        return Extraction("", []), False

    finished, images, notes = True, [], contents.notes
    for page, picture in contents.scans.items():
        text = ""
        try:
            text = await server.ocr(picture) if server else ""
        except Unavailable:
            finished = False
        if text.strip():
            contents.pages[page] = text
        else:
            images.append(picture)
    text, end = "\n\n".join(p for p in contents.pages if p.strip()).strip(), ""
    if images and not ingest.is_thin(text):
        # A model without vision rejects images, so a document that has text must
        # not come to depend on them. Only one with next to no text does.
        notes.append(f"{len(images)} scanned page(s) could not be read.")
        end, images = f"\n\n[{len(images)} page(s) could not be read]", []
    if len(text) > config.MAX_EXTRACT_CHARS:
        notes.append(TOO_LONG.format(config.MAX_EXTRACT_CHARS))
        text = text[:config.MAX_EXTRACT_CHARS]
        end = f"\n\n[... truncated at {config.MAX_EXTRACT_CHARS} chars ...]" + end
    if not text and not images:
        notes.append("no readable text was found.")
    return Extraction(text + end, notes, images=images), finished and not images
