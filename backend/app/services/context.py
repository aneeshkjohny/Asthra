"""Fit a request into what the model can read at once, its context window.

Ollama would leave out the oldest messages without saying so. Here the instructions and the latest
message come first, then the chat from its end backwards, then the project's documents.
"""
import json
from dataclasses import dataclass, field
from typing import Any

from .. import config, manifest
from ..providers.base import Provider

IMAGE_TOKENS = 768  # what Ollama counts for a picture
_FRAME = 8  # for the marks a model's template puts around each message
_WORTH_CUTTING = 256  # with less room than this, a message is left out rather than cut
CUT = "\n\n[... cut here: the rest did not fit ...]"


async def window(server: Provider, model: str) -> int:
    """How many tokens to use, for the prompt and the reply together."""
    wanted = config.CONTEXT_WINDOW or manifest.context(model)
    longest = await server.context_length(model)
    return min(wanted, longest) if longest else wanted


def tokens(text: str) -> int:
    """An estimate that is rather too high: English has about 4 bytes to a token, and Chinese 3."""
    return (len(text.encode("utf-8", "replace")) + 2) // 3


def cut(text: str, room: int) -> str:
    """As much of the start of the text as fits into this many tokens."""
    return text.encode("utf-8", "replace")[:max(room, 0) * 3].decode("utf-8", "ignore")


@dataclass
class Entry:
    """A message for the model, and what it was made from."""
    message: dict[str, Any]  # with the text of its files
    typed: str  # without
    files: list[str]  # their names

    def cost(self) -> int:
        images = len(self.message.get("images") or [])
        return _FRAME + tokens(self.message["content"]) + IMAGE_TOKENS * images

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
    warnings: list[str] = field(default_factory=list)


def fit(size: int, model: str, entries: list[Entry], system: str = "",
        tools: list[dict[str, Any]] | None = None, reply: int | None = None) -> Fitted:
    """Choose what to send of a chat. The last entry is the question, and is always sent."""
    room = size - min(reply or size // 8, size // 2)
    if system:
        room -= _FRAME + tokens(system)
    if tools:
        room -= tokens(json.dumps(tools))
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
                "chat, and the model may still not see all of it."])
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
