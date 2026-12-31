"""Models that consist of several files from Hugging Face. Each has a note that says what it is.

The files are named after their content. So one that two models need is there once.
"""
import errno
import json
import os
import re
from asyncio import Lock
from collections import defaultdict
from collections.abc import Callable
from contextlib import suppress
from typing import Any, TypedDict
from urllib.parse import unquote, urlsplit

from .fetching import Source, fetch
from .providers.base import Report, Unavailable

_UNFINISHED, _NOTE = ".part", ".json"
_busy: dict[str, Lock] = defaultdict(Lock)  # by file: two models can need the same one


class Note(TypedDict):
    name: str  # as on Hugging Face: hf.co/publisher/model:file
    kind: str
    licence: str
    files: dict[str, Source]  # by what they are for


class Shelf:
    """A folder of such models. Those of a kind that is not among these are passed over."""

    def __init__(self, folder: str, kinds: Callable[[], Any]) -> None:
        self.folder, self.kinds = folder, kinds

    def _path(self, source: Source) -> str:
        name = unquote(urlsplit(source["url"]).path.rsplit("/", 1)[-1])
        return os.path.join(self.folder,
                            f"{source['sha256'][:12]}-{re.sub(r'[^A-Za-z0-9._-]', '_', name)}")

    def paths(self, note: Note) -> dict[str, str]:
        """Where its files are, by what they are for."""
        return {role: self._path(source) for role, source in note["files"].items()}

    def _note_path(self, name: str) -> str:
        return os.path.join(self.folder, re.sub(r"[^A-Za-z0-9._-]", "--", name) + _NOTE)

    def _there(self, source: Source) -> int:
        """How much of a file is there, in bytes."""
        for path in (self._path(source), self._path(source) + _UNFINISHED):
            if os.path.exists(path):
                return min(os.path.getsize(path), source["size"])
        return 0

    def all(self) -> list[Note]:
        notes = []
        if os.path.isdir(self.folder):
            for file in sorted(os.listdir(self.folder)):
                if file.endswith(_NOTE):
                    with (suppress(OSError, ValueError, LookupError, TypeError),
                          open(os.path.join(self.folder, file), encoding="utf-8") as f):
                        note = json.load(f)
                        if note["kind"] in self.kinds() and note["files"] and note["name"]:
                            notes.append(note)
        return notes

    def get(self, name: str) -> Note | None:
        return next((note for note in self.all() if note["name"].lower() == name.lower()), None)

    def _only_of(self, note: Note) -> list[Source]:
        """Its files that no other model needs."""
        others = {self._path(source) for other in self.all() if other["name"] != note["name"]
                  for source in other["files"].values()}
        return [source for source in note["files"].values() if self._path(source) not in others]

    def missing(self, sources: list[Source]) -> int:
        return sum(source["size"] - self._there(source) for source in sources)

    def about(self, note: Note) -> dict[str, Any]:
        """`missing`: what would still be downloaded. `removable`: what would be free without it. In bytes."""
        files = list(note["files"].values())
        return {"name": note["name"], "licence": note["licence"],
                "size": sum(source["size"] for source in files), "missing": self.missing(files),
                "removable": sum(map(self._there, self._only_of(note))),
                "installed": all(map(os.path.exists, self.paths(note).values()))}

    async def install(self, note: Note, report: Report) -> None:
        """One file after the other. If something goes wrong, what is there stays, and the next time goes
        on from there."""
        def after(before: int) -> Report:
            """Of one file, to report it as a part of all."""
            return lambda done, _: report(before + done, total)

        files = list(note["files"].values())
        total = sum(source["size"] for source in files)
        before = 0
        try:
            os.makedirs(self.folder, exist_ok=True)
            with open(self._note_path(note["name"]) + _UNFINISHED, "w", encoding="utf-8") as file:
                json.dump(note, file, indent=1)
            os.replace(self._note_path(note["name"]) + _UNFINISHED, self._note_path(note["name"]))
            for source in files:
                path = self._path(source)
                async with _busy[path]:
                    if not os.path.exists(path):
                        await fetch(source, path + _UNFINISHED, after(before))
                        os.replace(path + _UNFINISHED, path)
                before += source["size"]
                report(before, total)
        except OSError as e:
            raise Unavailable("There is not enough space on the disk." if e.errno == errno.ENOSPC
                              else f"It could not be saved ({e.strerror}).") from None

    def remove(self, note: Note) -> None:
        """Its files, also when only some are there. Those that another model needs stay."""
        for source in self._only_of(note):
            for path in (self._path(source), self._path(source) + _UNFINISHED):
                if os.path.exists(path):
                    os.remove(path)
        os.remove(self._note_path(note["name"]))
