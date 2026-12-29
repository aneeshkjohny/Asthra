"""The text of attached files. Each is read once, and what was read is kept until the file goes."""
import asyncio
import json
import os
from dataclasses import dataclass, field
from weakref import WeakValueDictionary

from fastapi.concurrency import run_in_threadpool

from .. import config, extractors
from ..extractors import isolated
from ..logging_setup import log
from ..models import extraction as stored
from ..providers.base import Provider, Unavailable
from . import excerpts

VERSION = 3  # add one when a change to the extractors or to this file makes the result differ
TOO_LONG = "only the first {:,} characters were read."
_locks: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()  # no file is read twice at once


@dataclass
class Extraction:
    text: str
    notes: list[str]  # what was left out, to be said after the file's name
    readable: bool = True
    images: list[str] = field(default_factory=list)  # pages that nobody could read, for a vision model
    complete: bool = True  # False: a scanned page could be readable another time
    chunks: list[excerpts.Chunk] = field(default_factory=list)  # only when it was just read


def _extractor() -> str:
    """Names everything that the result depends on, apart from the file."""
    return f"{VERSION} {config.MAX_FILE_CHARS} {config.MAX_OCR_PAGES} {config.OCR_MODEL}"


async def read(server: Provider | None, path: str, name: str) -> Extraction:
    """The text of a file. Without a server, scanned pages are left for a later call to read."""
    file_id, extractor = os.path.basename(path), _extractor()
    async with _locks.setdefault(file_id, asyncio.Lock()):
        known = await run_in_threadpool(stored.get, file_id, extractor)
        # Reading a long file again only makes sense if its scanned pages can be read this time.
        if known and (known["complete"] or not (server and await _has_ocr(server))):
            return Extraction(known["text"], json.loads(known["notes"]), bool(known["readable"]))
        result = await _read(server, path, name)
        if not result.images and os.path.isfile(path):  # it can have been deleted meanwhile
            await run_in_threadpool(stored.put, file_id, extractor, result.text, result.notes,
                                    result.readable, result.complete, result.chunks)
        return result


async def _has_ocr(server: Provider) -> bool:
    details = await server.details(config.OCR_MODEL)
    return bool(details.capabilities or details.context_length)


async def prepare(path: str, name: str, kind: str) -> None:
    """Read a file that was just added, so that the first message about it need not wait."""
    try:
        if kind != "image":
            await read(None, path, name)
    except Exception as e:  # said when a message needs the file
        log.warning("Could not read a file that was added: %s", type(e).__name__)


async def _read(server: Provider | None, path: str, name: str) -> Extraction:
    limits = extractors.Limits(chars=config.MAX_FILE_CHARS, scans=config.MAX_OCR_PAGES)
    try:
        contents = await isolated.read(path, name, limits)
    except extractors.Unreadable as e:
        return Extraction("", [str(e)], readable=False)

    complete, images, notes = True, [], contents.notes
    for page, picture in contents.scans.items():
        text = ""
        try:
            text = await server.ocr(picture) if server else ""
        except Unavailable:
            complete = False
        if text.strip():
            contents.pages[page] = text
        else:
            images.append(picture)
            complete = complete and server is not None
    text, end = "\n\n".join(p for p in contents.pages if p.strip()).strip(), ""
    if images and not extractors.is_thin(text):
        # A model without vision rejects images, so a document that has text must
        # not come to depend on them. Only one with next to no text does.
        notes.append(f"{len(images)} scanned page(s) could not be read.")
        end, images = f"\n\n[{len(images)} page(s) could not be read]", []
    if len(text) > config.MAX_FILE_CHARS:
        notes.append(TOO_LONG.format(config.MAX_FILE_CHARS))
        text = text[:config.MAX_FILE_CHARS]
        end = f"\n\n[... truncated at {config.MAX_FILE_CHARS} chars ...]" + end
    if not text and not images:
        notes.append("no readable text was found.")
    return Extraction(text + end, notes, images=images, complete=complete,
                      chunks=excerpts.split(contents.pages))
