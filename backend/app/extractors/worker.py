"""The process that reads one file: python -m app.extractors.worker"""
from dataclasses import asdict
from typing import Any

from ..isolation import serve
from . import Limits, Unreadable, read

MEMORY = 2 * 1024 ** 3  # bytes


def answer(request: dict[str, Any]) -> dict[str, Any]:
    try:
        return asdict(read(request["path"], request["name"], Limits(**request["limits"])))
    except Unreadable as e:
        return {"unreadable": str(e), "cause": type(e.__cause__ or e).__name__}
    except MemoryError:
        return {"unreadable": "needs too much memory to read.", "cause": "MemoryError"}
    except OSError as e:
        return {"failed": type(e).__name__}


if __name__ == "__main__":
    serve(answer, MEMORY)
