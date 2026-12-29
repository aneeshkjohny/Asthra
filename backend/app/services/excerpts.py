"""The parts of files that are too long to give whole: the ones that match the question best."""
import unicodedata
from dataclasses import dataclass, field
from typing import Any, NamedTuple

from ..models import extraction as stored
from . import context

SIZE = 1200  # characters in a chunk, at most
BEST = 6  # chunks for one reply. More would be slower to read, and small models would lose the thread
EARLIER = 2  # of these for the question before, which one like "and when was that?" is about
OPENING = 300  # characters of a file's start that go with its chunks: what it is, or what the columns are
_ENDS = ("\n\n", "\n", ". ", "。", " ")  # where to split, the best first


class Chunk(NamedTuple):
    page: int | None  # counted from 1, if the file has more than one
    text: str


Row = dict[str, Any]  # of the table chunks


@dataclass
class File:
    id: str  # the name it is stored under
    name: str
    text: str = ""
    start: list[Row] = field(default_factory=list)  # chunks that are in the message with the file
    block: str = ""  # how they are written there


@dataclass
class Found:
    """What fits the question, before it is known how much of it the model has room for."""
    files: list[File] = field(default_factory=list)
    best: list[Row] = field(default_factory=list)  # the best first
    openings: dict[str, Row] = field(default_factory=dict)  # file -> its first chunk
    counts: dict[str, int] = field(default_factory=dict)  # file -> how many chunks it has


def split(pages: list[str]) -> list[Chunk]:
    chunks = []
    for number, text in enumerate(pages, start=1):
        while text.strip():
            end = len(text)
            if end > SIZE:
                cuts = (text.rfind(mark, SIZE // 2, SIZE) + len(mark) for mark in _ENDS
                        if text.rfind(mark, SIZE // 2, SIZE) >= 0)
                end = next((cut for cut in cuts if cut <= SIZE), SIZE)
            if text[:end].strip():
                chunks.append(Chunk(number if len(pages) > 1 else None, text[:end]))
            text = text[end:]
    return chunks


def query(question: str) -> str:
    """Matches a text with any three characters in a row of the question. The rare ones count most."""
    letters = "".join(c if unicodedata.category(c)[0] in "LNM" or c in "\u200c\u200d" else " "
                      for c in question)
    words = letters.split()
    if len(words) > 80:  # a long message says what it is about at its start or its end
        words = words[:40] + words[-40:]
    pieces: dict[str, None] = {}
    for word in words:
        for text in (f" {word}", f"{word} ") if len(word) == 2 else (word,):
            pieces.update(dict.fromkeys(text[i:i + 3].lower() for i in range(len(text) - 2)))
    return " OR ".join(f'"{piece}"' for piece in pieces)


def written(rows: list[Row]) -> str:
    """Chunks for the model, with their pages. Chunks that follow one another are joined."""
    out, before = [], None
    for row in rows:
        if before and row["id"] == before["id"] + 1 and row["page"] == before["page"]:
            out.append(row["text"])
        else:
            mark = f"[page {row['page']}]" if row["page"] else "[...]" if before else ""
            out.append(("\n\n" if before else "") + (mark + "\n" if mark else "") + row["text"].lstrip())
        before = row
    return "".join(out).strip()


def start(file_id: str, characters: int, tokens: int) -> list[Row]:
    """The chunks at the start of a file that are no longer than this together, but at least one."""
    rows: list[Row] = []
    for row in stored.first(file_id, characters * 2 // SIZE + 2):
        characters -= len(row["text"])
        tokens -= context.tokens(row["text"]) + 8
        if rows and (characters < 0 or tokens < 0):
            break
        rows.append(row)
    return rows


def find(files: list[File], question: str, earlier: str = "") -> Found:
    """Look in these files for what matches the question, and the one before it."""
    if not files:
        return Found()
    after = {f.id: f.start[-1]["id"] if f.start else 0 for f in files}
    best: dict[int, Row] = {}
    for text, count in ((question, BEST - EARLIER if earlier else BEST), (earlier, BEST)):
        if wanted := query(text):
            for row in stored.search(after, wanted, BEST)[:count]:
                if len(best) < BEST:
                    best.setdefault(row["id"], row)
    openings = {f.id: rows[0] for f in files if (rows := f.start or stored.first(f.id, 1))}
    unseen = [openings[f.id] for f in files if not f.start and f.id in openings]
    counts = {f.id: stored.count(f.id) for f in files}
    return Found(files, list(best.values()) or unseen[:BEST], openings, counts)


def choose(found: Found, tokens_left: int) -> dict[str, list[Row]]:
    """What there is room for: file -> its chunks, in the order of the file."""
    chosen: dict[str, dict[int, Row]] = {}
    for row in found.best:
        added = {row["id"]: row}
        if row["file_id"] not in chosen:
            opening = found.openings[row["file_id"]]
            added = {opening["id"]: {**opening, "text": opening["text"][:OPENING]}, **added}
        cost = sum(context.tokens(r["text"]) + 8 for r in added.values()) + (32 if len(added) > 1 else 0)
        if cost > tokens_left:
            continue
        chosen.setdefault(row["file_id"], {}).update(added)
        tokens_left -= cost
    return {file: [rows[i] for i in sorted(rows)] for file, rows in chosen.items()}


def sources(found: Found, chosen: dict[str, list[Row]],
            messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """What the model gets of each file, for the reader: the chosen parts, and the start if it was sent."""
    out = []
    for f in found.files:
        sent = f.start if any(f.block in m["content"] for m in messages) else []
        rows = {r["id"]: r for r in [*sent, *chosen.get(f.id, [])]}.values()
        out.append({"name": f.name, "pages": sorted({r["page"] for r in rows if r["page"]}),
                    "parts": len(rows), "of": found.counts[f.id]})
    return out
