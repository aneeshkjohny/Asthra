"""The models for speech that were added from Hugging Face: Whisper, in ONNX files. Asthra runs them
itself."""
import importlib.util
from typing import Any

from . import config, hugging_face
from .model_files import Note, Shelf
from .onnx.base import NONE_HERE

KIND = "Whisper"
shelf = Shelf(config.SPEECH_MODELS_DIR, lambda: [KIND])
about = shelf.about


def _there_is_onnx() -> bool:
    return bool(importlib.util.find_spec("onnxruntime"))


def listed() -> dict[str, Any]:
    """`lacking`: why this computer cannot run any of them, or nothing."""
    return {"models": [about(note) for note in shelf.all()],
            "lacking": "" if _there_is_onnx() else f"Models for speech {NONE_HERE}"}


async def find(name: str) -> Note:
    """From Hugging Face. Unavailable says why Asthra cannot use it."""
    files, licence = await hugging_face.speech_model(name)
    return Note(name=name, kind=KIND, licence=licence, files=files)
