"""The ONNX models that were added: each is a file, with another next to it that says what it does."""
import json
import os
import uuid
from dataclasses import dataclass, field, replace
from typing import Any

from .. import config
from ..model_names import PLAIN
from ..providers.base import Model
from .base import About
from .purpose import COCO, guess

_MODEL, _NOTES, _UNFINISHED = ".onnx", ".json", ".part"


@dataclass(frozen=True)
class OnnxModel(Model):
    names: list[str] = field(default_factory=list)  # of the objects, in the order of the model
    kinds: int = 0  # how many it knows, or 0 if its file does not say
    assumed: bool = False  # the names are not from the file, but a guess


def _path(name: str, ending: str) -> str:
    return os.path.join(config.ONNX_DIR, name + ending)


def file_of(model: OnnxModel) -> str:
    return _path(model.name, _MODEL)


def new_file() -> str:
    """Where a file can be written until it is known to be a model."""
    os.makedirs(config.ONNX_DIR, exist_ok=True)
    return _path(uuid.uuid4().hex, _UNFINISHED)


def forget_unfinished() -> None:
    """Remove what was left when the app was ended in the middle of something."""
    if os.path.isdir(config.ONNX_DIR):
        for name in os.listdir(config.ONNX_DIR):
            if name.endswith(_UNFINISHED):
                os.remove(os.path.join(config.ONNX_DIR, name))


def _notes(name: str) -> dict[str, Any]:
    """What is known about a model. Without that, it can still be described anew."""
    known: dict[str, Any] = {"does": "", "kinds": 0, "names": []}
    try:
        with open(_path(name, _NOTES), encoding="utf-8") as f:
            notes = json.load(f)
        return {key: notes[key] if type(notes[key]) is type(usual) else usual for key, usual in known.items()}
    except (OSError, ValueError, LookupError, TypeError):
        return known


def _write(name: str, does: str, kinds: int, names: list[str]) -> None:
    file = new_file()
    with open(file, "w", encoding="utf-8") as f:
        json.dump({"does": does, "kinds": kinds, "names": names}, f, ensure_ascii=False, indent=1)
    os.replace(file, _path(name, _NOTES))


def get(name: str) -> OnnxModel | None:
    if not PLAIN.fullmatch(name):
        return None
    try:
        size = os.path.getsize(_path(name, _MODEL))
    except OSError:
        return None
    notes = _notes(name)
    return OnnxModel(name, size, "", "", "", [notes["does"]] if notes["does"] else [], False, "onnx",
                     notes["names"], notes["kinds"])


def listed() -> list[OnnxModel]:
    if not os.path.isdir(config.ONNX_DIR):
        return []
    names = sorted(name.removesuffix(_MODEL) for name in os.listdir(config.ONNX_DIR) if name.endswith(_MODEL))
    return [model for model in map(get, names) if model]


def add(name: str, file: str, about: About) -> OnnxModel:
    """Keep a file from new_file() under this name, with a guess of what it does."""
    does, kinds = guess(about)
    assumed = not about.names and kinds == len(COCO)
    _write(name, does, kinds, COCO if assumed else about.names)
    os.replace(file, _path(name, _MODEL))
    model = get(name)
    assert model  # noqa: S101 - it was just put there
    return replace(model, assumed=assumed)


def describe(name: str, does: str, names: list[str]) -> bool:
    model = get(name)
    if model:
        _write(name, does, model.kinds, names)
    return model is not None


def remove(name: str) -> bool:
    if not get(name):
        return False
    os.remove(_path(name, _MODEL))
    if os.path.exists(_path(name, _NOTES)):
        os.remove(_path(name, _NOTES))
    return True
