"""Work in a process of its own, because it can crash, hang or need too much memory.

The request goes as JSON to its standard input, and the answer comes as JSON from its standard output.
"""
import asyncio
import contextlib
import json
import os
import sys
from collections.abc import AsyncGenerator, AsyncIterator, Callable, Iterator
from typing import Any

from .logging_setup import log

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Crashed(Exception):
    """The process ended without an answer."""


@contextlib.asynccontextmanager
async def _started(command: list[str]) -> AsyncIterator[asyncio.subprocess.Process]:
    """A new process, which is gone at the end, also when the reply was stopped."""
    process = await asyncio.create_subprocess_exec(
        *command, cwd=BACKEND, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL)  # a library's messages can quote the file
    try:
        yield process
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()


async def ask(command: list[str], request: dict[str, Any], seconds: float) -> dict[str, Any]:
    """The answer of a new process. It is ended after that time (TimeoutError), or if this is stopped."""
    async with _started(command) as process, asyncio.timeout(seconds):
        output, _ = await process.communicate(json.dumps(request).encode())
    try:
        return json.loads(output)
    except ValueError:
        log.warning("%s ended with code %s", command[-1], process.returncode)
        raise Crashed from None


async def ask_parts(command: list[str], request: dict[str, Any],
                    seconds: float) -> AsyncGenerator[dict[str, Any]]:
    """The same for an answer in several parts, each of which can take that long."""
    async with _started(command) as process:
        assert process.stdin and process.stdout  # noqa: S101 - see above
        with contextlib.suppress(BrokenPipeError, ConnectionResetError):  # then it has ended, see below
            process.stdin.write(json.dumps(request).encode())
            await process.stdin.drain()
            process.stdin.close()
        while True:
            async with asyncio.timeout(seconds):
                line = await process.stdout.readline()
                if not line:
                    await process.wait()
                    break
            yield json.loads(line)
        if process.returncode:
            log.warning("%s ended with code %s", command[-1], process.returncode)
            raise Crashed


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


def serve_parts(answer: Callable[[dict[str, Any]], Iterator[dict[str, Any]]], memory: int) -> None:
    """The same for ask_parts()."""
    output, sys.stdout = sys.stdout, sys.stderr
    request = json.load(sys.stdin)
    limit_resources(request["cpu_seconds"], memory)
    for part in answer(request):
        output.write(json.dumps(part) + "\n")
        output.flush()
