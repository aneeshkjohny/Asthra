"""Finding objects in pictures, for the playground. ONNX models do this, without Ollama."""
import json
import os
import statistics
import time
from collections import Counter
from collections.abc import AsyncIterator

from fastapi.concurrency import run_in_threadpool

from .. import config
from ..onnx import BadPicture, Unusable, isolated, store
from ..schemas import RunIn
from .turns import Event

_LIKELY = 0.5  # what a run is called after


def _error(code: str, text: str) -> Event:
    return {"type": "error", "code": code, "text": text}


async def find(body: RunIn) -> AsyncIterator[Event]:
    """One `objects` event for each picture, in their order."""
    pictures = body.pictures or []
    begin = time.perf_counter()
    model = await run_in_threadpool(store.get, body.model)
    if not model or model.capabilities != ["detect"]:
        yield _error("model_error", f"{body.model} is not one of your models that detect objects.")
        return
    paths = [os.path.join(config.UPLOAD_DIR, picture) for picture in pictures]
    if not all(map(os.path.isfile, paths)):
        yield _error("no_picture", "A picture is no longer there. Choose it again.")
        return
    try:
        found = await isolated.detect(store.file_of(model), paths, len(model.names) or model.kinds)
    except Unusable as e:
        yield _error("model_error", f"{model.name} {e}")
        return
    except BadPicture as e:
        which = f"Picture {e.args[0] + 1}" if len(pictures) > 1 else "This picture"
        yield _error("bad_picture", f"{which} cannot be read. It may be damaged.")
        return

    names = dict(enumerate(model.names))
    for picture, seen in zip(pictures, found, strict=True):
        items = [{"name": names.get(item["kind"]) or f"Kind {item['kind'] + 1}",
                  "score": item["score"], "box": item["box"]} for item in seen["items"]]
        yield {"type": "objects", "picture": picture, "items": items}
    yield {"type": "done", "reason": "stop", "stats": {
        "duration_s": round(time.perf_counter() - begin, 2),
        "picture_s": round(statistics.median(seen["seconds"] for seen in found), 4)}}


def as_line(event: Event) -> str:
    """How the objects of one picture are saved."""
    return json.dumps({"picture": event["picture"], "items": event["items"]}, ensure_ascii=False) + "\n"


def title(content: str) -> str:
    """What was found, the most frequent kind first: "cat (2), couch"."""
    items = [item for line in content.strip().split("\n") for item in json.loads(line)["items"]]
    kinds = Counter(item["name"] for item in items if item["score"] >= _LIKELY).most_common()
    return ", ".join(name if n == 1 else f"{name} ({n})" for name, n in kinds) or "Nothing found"
