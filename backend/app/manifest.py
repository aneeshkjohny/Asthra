"""models.json: the models the app suggests or relies on. Others work too, with cautious defaults."""
import json
import os
from dataclasses import dataclass
from typing import Any

_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models.json")


@dataclass(frozen=True)
class Entry:
    name: str
    digest: str  # of the build the entry describes: the publisher can put another one under the same name
    context: int  # tokens to use: more would need more memory, even where the model could read more
    capabilities: list[str]
    licence: str
    evaluated: str | None  # the day its answers were last checked (YYYY-MM-DD)
    suggested: dict[str, Any] | None  # offered by start.sh, smallest first
    ocr_prompt: str = ""  # what a model for scanned pages has to be asked
    tests: str = ""  # "38 of 45": how many tests of evals/ it passed

    def abilities(self) -> list[str]:
        """In the words of Ollama."""
        return ["completion" if ability == "chat" else ability for ability in self.capabilities]


with open(_FILE, encoding="utf-8") as _file:
    _data = json.load(_file)
_ENTRIES = {entry["name"]: Entry(**entry) for entry in _data["models"]}

OCR_MODEL = next(e.name for e in _ENTRIES.values() if "ocr" in e.capabilities)


def find(name: str) -> Entry | None:
    return _ENTRIES.get(name if ":" in name else f"{name}:latest")


def suggested() -> list[dict[str, Any]]:
    return [{"name": entry.name, "why": entry.suggested["why"], "gb": entry.suggested["download_gb"],
             "capabilities": entry.abilities(), "tests": entry.tests}
            for entry in _ENTRIES.values() if entry.suggested]


def context(name: str) -> int:
    entry = find(name)
    return entry.context if entry else _data["default_context"]


def ocr_prompt(name: str) -> str:
    entry = find(name)
    return entry.ocr_prompt if entry and entry.ocr_prompt else "OCR:"


def differs(name: str, digest: str | None) -> bool:
    """Whether this is known to be another build than the listed one."""
    entry = find(name)
    return bool(entry and digest and digest != entry.digest)
