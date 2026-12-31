"""The models for pictures and video that were added from Hugging Face. Each is a file, with others that its
kind needs (picture_kinds.py), and with a note of what it is.

The files are named after their content. So one that two models need is there once.
"""
import errno
import json
import os
import re
from asyncio import Lock
from collections import defaultdict
from contextlib import suppress
from typing import Any, TypedDict
from urllib.parse import unquote, urlsplit

from . import config, hugging_face, programs
from .fetching import Source, fetch
from .picture_kinds import FILES, KINDS, usual
from .providers.base import Report, Unavailable

PROGRAM = "stable-diffusion.cpp"
_UNFINISHED, _NOTE = ".part", ".json"
_busy: dict[str, Lock] = defaultdict(Lock)  # by file: two models can need the same one


class Note(TypedDict):
    name: str  # as on Hugging Face: hf.co/publisher/model:file
    kind: str
    licence: str
    files: dict[str, Source]  # by the option of the program


def _path(source: Source) -> str:
    name = unquote(urlsplit(source["url"]).path.rsplit("/", 1)[-1])
    return os.path.join(config.PICTURE_MODELS_DIR,
                        f"{source['sha256'][:12]}-{re.sub(r'[^A-Za-z0-9._-]', '_', name)}")


def paths(note: Note) -> dict[str, str]:
    """Where its files are, by the option of the program."""
    return {option: _path(source) for option, source in note["files"].items()}


def _note_path(name: str) -> str:
    return os.path.join(config.PICTURE_MODELS_DIR, re.sub(r"[^A-Za-z0-9._-]", "--", name) + _NOTE)


def _there(source: Source) -> int:
    """How much of a file is there, in bytes."""
    for path in (_path(source), _path(source) + _UNFINISHED):
        if os.path.exists(path):
            return min(os.path.getsize(path), source["size"])
    return 0


def _is_installed(note: Note) -> bool:
    return all(os.path.exists(_path(source)) for source in note["files"].values())


def _all() -> list[Note]:
    notes = []
    if os.path.isdir(config.PICTURE_MODELS_DIR):
        for file in sorted(os.listdir(config.PICTURE_MODELS_DIR)):
            if file.endswith(_NOTE):
                with (suppress(OSError, ValueError, LookupError, TypeError),
                      open(os.path.join(config.PICTURE_MODELS_DIR, file), encoding="utf-8") as f):
                    note = json.load(f)
                    if note["kind"] in KINDS and note["files"] and note["name"]:
                        notes.append(note)
    return notes


def get(name: str) -> Note | None:
    return next((note for note in _all() if note["name"].lower() == name.lower()), None)


def _only_of(note: Note) -> list[Source]:
    """Its files that no other model needs."""
    others = {_path(source) for other in _all() if other["name"] != note["name"]
              for source in other["files"].values()}
    return [source for source in note["files"].values() if _path(source) not in others]


def _missing(sources: list[Source]) -> int:
    return sum(source["size"] - _there(source) for source in sources)


def about(note: Note) -> dict[str, Any]:
    """`missing`: what would still be downloaded. `removable`: what would be free without it. In bytes."""
    kind, files = KINDS[note["kind"]], list(note["files"].values())
    return {"name": note["name"], "kind": note["kind"], "makes": kind["makes"],
            "steps": usual(note["kind"], note["name"])[0], "licence": note["licence"],
            "memory": files[0]["size"] + kind["room"], "size": sum(source["size"] for source in files),
            "missing": _missing(files), "removable": sum(map(_there, _only_of(note))),
            "installed": _is_installed(note)}


def listed() -> dict[str, Any]:
    """`lacking`: why this computer cannot run any of them, or nothing. `ready`: the program is there."""
    return {"models": [about(note) for note in _all()], "lacking": programs.about(PROGRAM)["lacking"],
            "ready": bool(programs.path(PROGRAM))}


def needs(kind: str) -> dict[str, Any]:
    """What a model of this kind needs besides its own file. `known`: the kinds that Asthra can use."""
    files = [FILES[file] for file in KINDS[kind]["files"].values()] if kind else []
    return {"kind": kind, "besides": _missing(files), "room": KINDS[kind]["room"] if kind else 0,
            "known": list(KINDS)}


async def find(name: str) -> Note:
    """From Hugging Face. Unavailable says why Asthra cannot use it."""
    source, kind, licence = await hugging_face.picture_model(name)
    if not kind:
        raise Unavailable(f"Asthra does not know this kind of model. It can use {', '.join(KINDS)}.")
    files = {KINDS[kind]["option"]: source} | {
        option: FILES[file] for option, file in KINDS[kind]["files"].items()}
    return Note(name=name, kind=kind, licence=licence, files=files)


def _after(before: int, total: int, report: Report) -> Report:
    """Of one file, to report it as a part of all."""
    return lambda done, _: report(before + done, total)


async def install(note: Note, report: Report) -> None:
    """One file after the other. If something goes wrong, what is there stays, and the next time goes on."""
    files = list(note["files"].values())
    total = sum(source["size"] for source in files)
    before = 0
    try:
        os.makedirs(config.PICTURE_MODELS_DIR, exist_ok=True)
        with open(_note_path(note["name"]) + _UNFINISHED, "w", encoding="utf-8") as file:
            json.dump(note, file, indent=1)
        os.replace(_note_path(note["name"]) + _UNFINISHED, _note_path(note["name"]))
        for source in files:
            path = _path(source)
            async with _busy[path]:
                if not os.path.exists(path):
                    await fetch(source, path + _UNFINISHED, _after(before, total, report))
                    os.replace(path + _UNFINISHED, path)
            before += source["size"]
            report(before, total)
    except OSError as e:
        raise Unavailable("There is not enough space on the disk." if e.errno == errno.ENOSPC
                          else f"It could not be saved ({e.strerror}).") from None


def remove(note: Note) -> None:
    """Its files, also when only some are there. Those that another model needs stay."""
    for source in _only_of(note):
        for path in (_path(source), _path(source) + _UNFINISHED):
            if os.path.exists(path):
                os.remove(path)
    os.remove(_note_path(note["name"]))
