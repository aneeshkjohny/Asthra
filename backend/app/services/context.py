"""Fit a request into what the model can read at once, its context window.

Ollama would leave out the oldest messages without saying so. Here the instructions and the latest
message come first, then the chat from its end backwards, then the project's documents.
The first attempt uses an estimate. If that was too low, Ollama says so and gives the real count.
"""
import json
import re
from dataclasses import dataclass
from itertools import islice
from typing import Any

from .. import config, manifest

IMAGE_TOKENS = 768  # what Ollama counts for a picture
_FRAME = 8  # for the marks a model's template puts around each message
_WORTH_CUTTING = 256  # with less room than this, a message is left out rather than cut
CUT = "\n\n[... cut here: the rest did not fit ...]"


def window(model: str, longest: int | None) -> int:
    """How many tokens to use, for the prompt and the reply together. `longest`: what it was made for."""
    wanted = config.CONTEXT_WINDOW or manifest.context(model)
    return min(wanted, longest) if longest else wanted


def room(size: int, reply: int | None) -> int:
    """What a window of this size leaves for the prompt, when the reply may have this many tokens."""
    return size - min(reply or size // 8, size // 2)


# Each of these is about one token: a short word, three digits, a few letters of the scripts up to
# Arabic, one character of the others, or a mark, also when it is repeated.
_PIECE = re.compile(r"[a-zA-Z]{1,8}|\d{1,3}|[\u0080-\u08ff]{1,4}|[\u0900-\U0010ffff]|\n+|_"
                    r"|([^\w\s])\1{0,15}")


def tokens(text: str) -> int:
    """An estimate. Every model counts differently, and only the model server knows for sure."""
    return sum(1 for _ in _PIECE.finditer(text))


def cut(text: str, room: int) -> str:
    """As much of the start of the text as fits into this many tokens."""
    first_left_out = next(islice(_PIECE.finditer(text), max(room, 0), None), None)
    return text[:first_left_out.start()] if first_left_out else text


def prompt_tokens(messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> int:
    total = tokens(json.dumps(tools)) if tools else 0
    for m in messages:
        total += _FRAME + tokens(m["content"]) + IMAGE_TOKENS * len(m.get("images") or [])
    return total


@dataclass
class Entry:
    """A message for the model, and what it was made from."""
    message: dict[str, Any]  # with the text of its files
    typed: str  # without
    files: list[str]  # their names

    def cost(self) -> int:
        return prompt_tokens([self.message], [])

    def shortened(self, room: int) -> "Entry | None":
        """With less of its files, or None if that is not enough."""
        room -= self.cost() - tokens(self.message["content"]) + tokens(CUT)  # what is left for the text
        if not self.files or room < tokens(self.typed) + _WORTH_CUTTING:
            return None
        content = cut(self.message["content"], room) + CUT
        return Entry({**self.message, "content": content}, self.typed, self.files)


@dataclass
class Fitted:
    messages: list[dict[str, Any]]
    room: int  # tokens left, for the project's documents
    warnings: list[str]
    fits: bool = True


def fit(room: int, model: str, entries: list[Entry], system: str, tools: list[dict[str, Any]]) -> Fitted:
    """Choose what to send of a chat. The last entry is the question, and is always sent."""
    room -= prompt_tokens([{"content": system}] if system else [], tools)
    warnings: list[str] = []

    def shorten(entry: Entry) -> Entry | None:
        shorter = entry.shortened(room)
        if shorter:
            names = ", ".join(entry.files)
            warnings.append(f"{names}: cut short, to fit into what {model} can read at once.")
        return shorter

    *history, latest = entries
    if latest.cost() > room:
        shorter = shorten(latest)
        if not shorter:
            return Fitted([latest.message], 0, [
                f"This message is longer than {model} can read at once. It was sent without the rest of the "
                "chat, and the model may still not see all of it."], fits=False)
        latest = shorter
    room -= latest.cost()

    kept: list[Entry] = []
    for entry in reversed(history):
        fitting = entry if entry.cost() <= room else shorten(entry)
        if not fitting:
            break
        kept.insert(0, fitting)
        room -= fitting.cost()
        if fitting is not entry:
            break
    while kept and kept[0].message["role"] != "user":  # models expect a question first
        room += kept.pop(0).cost()
    if dropped := len(history) - len(kept):
        first = "first message was" if dropped == 1 else f"first {dropped} messages were"
        warnings.append(f"This chat is longer than {model} can read at once, so its {first} not sent.")
    return Fitted([e.message for e in [*kept, latest]], max(room, 0), warnings)
