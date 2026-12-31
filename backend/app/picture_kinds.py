"""The kinds of models for pictures and video that Asthra can use, whoever published one.

picture_kinds.json says of each how to recognise it (`has` parts of these shapes and `lacks` others), which
files it needs besides its own, with the options of the program for all of them, how much memory of the
graphics card it takes besides its size (`room`), and the usual settings, also of the variants that need
only a few steps (`fast`). The files are fixed versions.
"""
import json
import os
import re
from typing import TYPE_CHECKING, Any

from . import config, weights

if TYPE_CHECKING:
    from .fetching import Source

with open(os.path.join(config.BACKEND_DIR, "picture_kinds.json"), encoding="utf-8") as _file:
    _data = json.load(_file)
KINDS: dict[str, dict[str, Any]] = _data["kinds"]
FILES: "dict[str, Source]" = _data["files"]
_PREFIX = "model.diffusion_model."  # some files have it before each part, though nothing else is in them


# Some models were trained further to need only a few steps. Their files look the same: only the name says so.
_FAST = re.compile(r"turbo|lightning|(?<![a-z])(hyper|lcm|dmd2?)(?![a-z])", re.IGNORECASE)
_STEPS = re.compile(r"(?<!\d)(\d\d?)[ _-]?steps?(?![a-z])", re.IGNORECASE)


def usual(kind: str, name: str) -> tuple[int, dict[str, str]]:
    """The steps and the options of the program for the model of this name."""
    about = KINDS[kind]
    if "fast" not in about or not _FAST.search(name):
        return about["steps"], about["options"]
    said = _STEPS.search(name)
    return int(said[1]) if said and int(said[1]) else about["fast"]["steps"], about["fast"]["options"]


def _fits(kind: dict[str, Any], shapes: weights.Shapes) -> bool:
    return (all(shapes.get(part) == shape for part, shape in kind["has"].items())
            and not any(part in shapes for part in kind["lacks"]))


def recognise(start: bytes) -> str:
    """The kind of the model whose file begins like this, or nothing."""
    shapes = weights.shapes(start)
    bare = {part.removeprefix(_PREFIX): shape for part, shape in shapes.items()}
    return next((name for name, kind in KINDS.items() if _fits(kind, shapes) or _fits(kind, bare)), "")
