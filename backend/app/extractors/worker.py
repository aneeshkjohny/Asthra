"""The process that reads one file: python -m app.extractors.worker

The request comes as JSON on standard input, and the answer goes as JSON to standard output.
"""
import json
import sys
from dataclasses import asdict
from typing import Any

from . import Limits, Unreadable, read

MEMORY = 2 * 1024 ** 3  # bytes


def limit_resources(seconds: int) -> None:
    """The last resort, should the app be gone and not able to end this process.

    The limit on memory works on Linux only: macOS does not enforce one, and Windows has none of
    this. There, a file can use as much memory as it takes until the app's time limit ends it.
    """
    try:
        import resource
    except ImportError:  # Windows
        return
    resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds))
    if sys.platform == "linux":
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))


def answer(request: dict[str, Any]) -> dict[str, Any]:
    try:
        return asdict(read(request["path"], request["name"], Limits(**request["limits"])))
    except Unreadable as e:
        return {"unreadable": str(e), "cause": type(e.__cause__ or e).__name__}
    except MemoryError:
        return {"unreadable": "needs too much memory to read.", "cause": "MemoryError"}
    except OSError as e:
        return {"failed": type(e).__name__}


def main() -> None:
    output, sys.stdout = sys.stdout, sys.stderr  # whatever a library prints is not part of the answer
    request = json.load(sys.stdin)
    limit_resources(request["cpu_seconds"])
    json.dump(answer(request), output)
    output.flush()


if __name__ == "__main__":
    main()
