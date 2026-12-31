"""Writing down what is said in a sound, for the playground. ONNX models do this, without Ollama."""
import json
import os
import time
from collections.abc import AsyncGenerator
from contextlib import aclosing

from fastapi.concurrency import run_in_threadpool

from .. import config, sound, speech_models
from ..onnx import Unusable, isolated
from ..schemas import HearIn, RunIn
from .turns import Event


def _error(code: str, text: str) -> Event:
    return {"type": "error", "code": code, "text": text}


async def write(body: RunIn) -> AsyncGenerator[Event]:
    """One `heard` event for each sentence, as soon as it is known."""
    begin = time.perf_counter()
    note = await run_in_threadpool(speech_models.shelf.get, body.model)
    if not note or not speech_models.about(note)["installed"]:
        yield _error("model_error", f"{body.model} is not one of your models for speech.")
        return
    path = os.path.join(config.UPLOAD_DIR, body.sound or "")
    try:
        length = await run_in_threadpool(sound.seconds, path)
    except (OSError, sound.NotThis):
        yield _error("no_sound", "The sound is no longer there. Choose it again.")
        return
    language, asked = None, (body.hear or HearIn()).language
    try:
        async with aclosing(isolated.transcribe(speech_models.shelf.paths(note), path, asked)) as parts:
            async for part in parts:
                if "text" in part:
                    yield {"type": "heard", **part}
                elif "at" in part:
                    share = min(100, round(100 * part["at"] / length))
                    yield {"type": "status", "text": f"Listening… {share}%"}
                language = part.get("language", language)
    except Unusable as e:
        yield _error("model_error", f"{body.model} {e}")
        return
    yield {"type": "done", "reason": "stop", "stats": {
        "duration_s": round(time.perf_counter() - begin, 2), "sound_s": round(length, 2),
        **({"language": language} if language else {})}}


def as_line(event: Event) -> str:
    """How a sentence is saved."""
    return json.dumps({key: event[key] for key in ("from", "to", "text")}, ensure_ascii=False) + "\n"


def title(content: str) -> str:
    """The first words that were said."""
    said = " ".join(json.loads(line)["text"] for line in content.splitlines()[:5])
    return said or "Nobody speaks"
