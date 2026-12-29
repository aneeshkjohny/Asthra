"""What an extractor is given, what it gives back, and what the extractors share."""
import time
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Protocol

DAMAGED = "could not be read. It may be damaged or password-protected."


@dataclass(frozen=True)
class Limits:
    """When to stop. All but the first two are far above what an ordinary document has."""
    chars: int
    scans: int  # pages without text to make pictures of
    pages: int = 500
    cells: int = 1_000_000
    seconds: float = 30


@dataclass
class Contents:
    pages: list[str] = field(default_factory=list)  # only a PDF has more than one
    scans: dict[int, str] = field(default_factory=dict)  # page without text -> its picture (JPEG, base64)
    notes: list[str] = field(default_factory=list)  # what was left out, to be said after the file's name


class Unreadable(Exception):
    """The text says why, to be said after the file's name."""


class Extractor(Protocol):
    def supports(self, name: str, head: bytes) -> bool:
        """Whether it reads files of this kind, by the name in lower case and the first bytes."""

    def extract(self, path: str, limits: Limits) -> Contents:
        """The text, up to a little over `limits.chars`: enough to see that there is more.

        Raises Unreadable with a reason to give, or any other exception if the file is damaged.
        """


class Clock:
    def __init__(self, seconds: float) -> None:
        self.seconds = seconds
        self.end = time.monotonic() + seconds

    def is_up(self, contents: Contents) -> bool:
        if time.monotonic() < self.end:
            return False
        contents.notes.append(f"only a part was read, because it took longer than {self.seconds:g} seconds.")
        return True


def gather(lines: Iterable[str], limits: Limits, contents: Contents) -> None:
    """Add the lines to the contents as one page, until there is enough or time is up."""
    clock = Clock(limits.seconds)
    kept, size = [], 0
    for line in lines:
        kept.append(line)
        size += len(line) + 1
        if size > limits.chars + 1 or clock.is_up(contents):
            break
    contents.pages.append("\n".join(kept))
