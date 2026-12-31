"""The process that runs a model for speech: python -m app.onnx.listener

It stays for the whole sound, and says what it hears as soon as it does.
"""
import os
from collections.abc import Iterator
from typing import Any

from ..isolation import serve_parts
from .base import NONE_HERE, Unusable
from .worker import load, out_of_memory

MEMORY = 12 * 1024 ** 3  # bytes. The models are larger than those for pictures


def answer(request: dict[str, Any]) -> Iterator[dict[str, Any]]:
    os.putenv("OPENBLAS_NUM_THREADS", "1")
    try:
        import onnxruntime as ort

        from . import listen
    except ImportError as e:
        yield {"unusable": NONE_HERE, "cause": type(e).__name__}
        return
    ort.disable_telemetry_events()
    os.chdir(request["folder"])
    try:
        model = listen.Whisper(request["files"], lambda path: load(ort, path))
        yield from model.listen(listen.read(request["sound"]), request["language"])
    except Unusable as e:
        yield {"unusable": str(e), "cause": type(e.__cause__ or e).__name__}
    except OSError as e:
        yield {"failed": type(e).__name__}
    except Exception as e:  # those of ONNX Runtime have no class in common
        says = "needs too much memory." if out_of_memory(e) else "cannot be run with a sound."
        yield {"unusable": says, "cause": type(e).__name__}


if __name__ == "__main__":
    serve_parts(answer, MEMORY)
