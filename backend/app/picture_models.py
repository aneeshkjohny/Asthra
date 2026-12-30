"""The models for pictures and video. Each has several files, some of which others need as well.

picture_models.json has those that were tried with Asthra, with the memory of the graphics card that was
enough, the usual size and steps, and the options of the program for all of that. Each file is one fixed
version, with its checksum.
"""
import errno
import json
import os
from asyncio import Lock
from collections import defaultdict
from typing import Any

from . import config, programs
from .fetching import Source, fetch
from .providers.base import Report, Unavailable

PROGRAM = "stable-diffusion.cpp"
_FILE = os.path.join(config.BACKEND_DIR, "picture_models.json")
_UNFINISHED = ".part"

with open(_FILE, encoding="utf-8") as _file:
    _data = json.load(_file)
_MODELS: dict[str, dict[str, Any]] = _data["models"]
_FILES: dict[str, Source] = _data["files"]
_busy: dict[str, Lock] = defaultdict(Lock)  # by file: two models can need the same one


def _path(file: str) -> str:
    return os.path.join(config.PICTURE_MODELS_DIR, file)


def _there(file: str) -> int:
    """How much of a file is there, in bytes."""
    for path in (_path(file), _path(file) + _UNFINISHED):
        if os.path.exists(path):
            return min(os.path.getsize(path), _FILES[file]["size"])
    return 0


def _is_installed(name: str) -> bool:
    return all(os.path.exists(_path(file)) for file in _MODELS[name]["files"].values())


def _only_of(name: str) -> list[str]:
    """Its files that no other model needs which is there."""
    others = {file for other in _MODELS if other != name and _is_installed(other)
              for file in _MODELS[other]["files"].values()}
    return [file for file in _MODELS[name]["files"].values() if file not in others]


def known(name: str) -> bool:
    return name in _MODELS


def about(name: str) -> dict[str, Any]:
    """`missing`: what would be downloaded. `removable`: what would be free after removing it. In bytes."""
    model = _MODELS[name]
    files = model["files"].values()
    return {"name": name, **{key: model[key] for key in ("makes", "maker", "page", "licence", "memory")},
            "size": sum(_FILES[file]["size"] for file in files),
            "missing": sum(_FILES[file]["size"] - _there(file) for file in files),
            "removable": sum(map(_there, _only_of(name))), "installed": _is_installed(name)}


def listed() -> dict[str, Any]:
    """`lacking`: why this computer cannot run any of them, or nothing."""
    return {"models": [about(name) for name in _MODELS], "lacking": programs.about(PROGRAM)["lacking"]}


def _after(before: int, total: int, report: Report) -> Report:
    """Of one file, to report it as a part of all."""
    return lambda done, _: report(before + done, total)


async def install(name: str, report: Report) -> None:
    """One file after the other. If something goes wrong, what is there stays, and the next time goes on."""
    files = _MODELS[name]["files"].values()
    total = sum(_FILES[file]["size"] for file in files)
    before = 0
    try:
        os.makedirs(config.PICTURE_MODELS_DIR, exist_ok=True)
        for file in files:
            async with _busy[file]:
                if not os.path.exists(_path(file)):
                    unfinished = _path(file) + _UNFINISHED
                    await fetch(_FILES[file], unfinished, _after(before, total, report))
                    os.replace(unfinished, _path(file))
            before += _FILES[file]["size"]
            report(before, total)
    except OSError as e:
        raise Unavailable("There is not enough space on the disk." if e.errno == errno.ENOSPC
                          else f"It could not be saved ({e.strerror}).") from None


def remove(name: str) -> bool:
    """Its files, also when only some are there. Those that another model needs stay."""
    found = [path for file in _only_of(name) for path in (_path(file), _path(file) + _UNFINISHED)
             if os.path.exists(path)]
    for path in found:
        os.remove(path)
    return bool(found)
