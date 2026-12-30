"""Finding objects in pictures, their shapes and the depth, for the playground.

ONNX models do this, without Ollama.
"""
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
    """One `objects` or `depth` event for each picture, in their order."""
    pictures = body.pictures or []
    begin = time.perf_counter()
    model = await run_in_threadpool(store.get, body.model)
    if not model or model.capabilities != [body.task]:
        does = "estimate depth" if body.task == "depth" else f"{body.task} objects"
        yield _error("model_error", f"{body.model} is not one of your models that {does}.")
        return
    paths = [os.path.join(config.UPLOAD_DIR, picture) for picture in pictures]
    if not all(map(os.path.isfile, paths)):
        yield _error("no_picture", "A picture is no longer there. Choose it again.")
        return
    try:
        found = await isolated.detect(store.file_of(model), paths, len(model.names) or model.kinds,
                                      body.task)
    except Unusable as e:
        yield _error("model_error", f"{model.name} {e}")
        return
    except BadPicture as e:
        which = f"Picture {e.args[0] + 1}" if len(pictures) > 1 else "This picture"
        yield _error("bad_picture", f"{which} cannot be read. It may be damaged.")
        return

    names = dict(enumerate(model.names))
    for picture, seen in zip(pictures, found, strict=True):
        if "map" in seen:
            yield {"type": "depth", "picture": picture, "map": seen["map"]}
            continue
        items = [{"name": names.get(item["kind"]) or f"Kind {item['kind'] + 1}",
                  **{key: value for key, value in item.items() if key != "kind"}} for item in seen["items"]]
        yield {"type": "objects", "picture": picture, "items": items}
    yield {"type": "done", "reason": "stop", "stats": {
        "duration_s": round(time.perf_counter() - begin, 2),
        "picture_s": round(statistics.median(seen["seconds"] for seen in found), 4)}}


def as_line(event: Event) -> str:
    """How the result for one picture is saved."""
    result = {key: value for key, value in event.items() if key != "type"}
    return json.dumps(result, ensure_ascii=False) + "\n"


def title(content: str) -> str:
    """What was found, the most frequent kind first: "cat (2), couch". Some models do not tell the objects
    of a kind apart, and give each kind its share of the picture."""
    pictures = [json.loads(line) for line in content.strip().split("\n")]
    if "map" in pictures[0]:
        return f"Depth of {len(pictures)} pictures" if len(pictures) > 1 else "Depth of a picture"
    items = [item for picture in pictures for item in picture["items"]]
    kinds = Counter(item["name"] for item in items if item.get("score", 1) >= _LIKELY).most_common()
    single = all("score" in item for item in items)
    return ", ".join(f"{name} ({n})" if n > 1 and single else name for name, n in kinds) or "Nothing found"
