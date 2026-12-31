"""The models for pictures and video that were added from Hugging Face. Each is a file, with others that its
kind needs (picture_kinds.py)."""
from typing import Any

from . import config, hugging_face, programs
from .model_files import Note, Shelf
from .picture_kinds import FILES, KINDS, usual
from .providers.base import Unavailable

PROGRAM = "stable-diffusion.cpp"
shelf = Shelf(config.PICTURE_MODELS_DIR, lambda: KINDS)


def about(note: Note) -> dict[str, Any]:
    """`memory`: of the graphics card, in bytes. The rest is from the shelf."""
    kind, own = KINDS[note["kind"]], next(iter(note["files"].values()))
    return {**shelf.about(note), "kind": note["kind"], "makes": kind["makes"],
            "steps": usual(note["kind"], note["name"])[0], "memory": own["size"] + kind["room"]}


def listed() -> dict[str, Any]:
    """`lacking`: why this computer cannot run any of them, or nothing. `ready`: the program is there."""
    return {"models": [about(note) for note in shelf.all()], "lacking": programs.about(PROGRAM)["lacking"],
            "ready": bool(programs.path(PROGRAM))}


def needs(kind: str) -> dict[str, Any]:
    """What a model of this kind needs besides its own file. `known`: the kinds that Asthra can use."""
    files = [FILES[file] for file in KINDS[kind]["files"].values()] if kind else []
    return {"kind": kind, "besides": shelf.missing(files), "room": KINDS[kind]["room"] if kind else 0,
            "known": list(KINDS)}


async def find(name: str) -> Note:
    """From Hugging Face. Unavailable says why Asthra cannot use it."""
    source, kind, licence = await hugging_face.picture_model(name)
    if not kind:
        raise Unavailable(f"Asthra does not know this kind of model. It can use {', '.join(KINDS)}.")
    files = {KINDS[kind]["option"]: source} | {
        option: FILES[file] for option, file in KINDS[kind]["files"].items()}
    return Note(name=name, kind=kind, licence=licence, files=files)
