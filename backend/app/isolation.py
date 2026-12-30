"""Work in a process of its own, because it can crash, hang or need too much memory.

The request goes as JSON to its standard input, and the answer comes as JSON from its standard output.
"""
import asyncio
import json
import os
import sys
from collections.abc import Callable
from typing import Any

from .logging_setup import log

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Crashed(Exception):
    """The process ended without an answer."""


async def ask(command: list[str], request: dict[str, Any], seconds: float) -> dict[str, Any]:
    """The answer of a new process. It is ended after that time (TimeoutError), or if this is stopped."""
    process = await asyncio.create_subprocess_exec(
        *command, cwd=BACKEND, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL)  # a library's messages can quote the file
    try:
        async with asyncio.timeout(seconds):
            output, _ = await process.communicate(json.dumps(request).encode())
    finally:
        if process.returncode is None:  # also when the reply was stopped
            process.kill()
            await process.wait()
    try:
        return json.loads(output)
    except ValueError:
        log.warning("%s ended with code %s", command[-1], process.returncode)
        raise Crashed from None


def limit_resources(seconds: int, memory: int) -> None:
    """The last resort, should the app be gone and not able to end this process.

    The limit on memory (in bytes) works on Linux only: macOS does not enforce one, and Windows has
    none of this. There, a file can use as much memory as it takes until the app's time limit ends it.
    """
    try:
        import resource
    except ImportError:  # Windows
        return
    resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds))
    if sys.platform == "linux":
        resource.setrlimit(resource.RLIMIT_AS, (memory, memory))


def serve(answer: Callable[[dict[str, Any]], dict[str, Any]], memory: int) -> None:
    """The other side: answer the one request that this process was started for."""
    output, sys.stdout = sys.stdout, sys.stderr  # whatever a library prints is not part of the answer
    request = json.load(sys.stdin)
    limit_resources(request["cpu_seconds"], memory)
    json.dump(answer(request), output)
    output.flush()
