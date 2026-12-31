"""Making pictures from a description, for the playground. stable-diffusion.cpp does this, without Ollama.

It is started for each test and ends with it: then its memory is free again, and no other port is open.
"""
import asyncio
import os
import re
import shutil
import tempfile
import time
import uuid
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import aclosing

from fastapi.concurrency import run_in_threadpool

from .. import config, picture_models, programs
from ..logging_setup import log
from ..picture_kinds import KINDS, usual
from ..schemas import DrawIn, RunIn
from .turns import Event

_SILENT = 30 * 60  # seconds. On a processor alone, one step can take many minutes
_STEP = re.compile(r"\| *(\d+)/(\d+) - +[\d.]+ ?(?:it/s|s/it)")  # while it loads, there is MB/s instead
_FAILURE = re.compile(r"^\[E\] (.*?)(?: --- \S+:\d+)?$")
_LINE_END = re.compile(r"[\r\n]|\x1b\[K")  # the last: after each step, long before the next line begins
_LONGEST_LINE = 10_000


class _Failed(Exception):
    """With what the program said last about it, or nothing."""


def size(kind: str, shape: str) -> tuple[int, int]:
    """Width and height. In every shape there is about as much to draw as in the usual one of the kind."""
    width, height = KINDS[kind]["width"], KINDS[kind]["height"]
    long, short = (round(side * part / 64) * 64 for side, part in ((width, 1.25), (height, 0.8125)))
    return {"landscape": (long, short), "portrait": (short, long)}.get(shape, (width, height))


def _error(code: str, text: str) -> Event:
    return {"type": "error", "code": code, "text": text}


async def _lines(command: list[str], folder: str) -> AsyncGenerator[str]:
    """What the program says. It is ended if nobody listens any more, or if it is silent for long."""
    process = await asyncio.create_subprocess_exec(
        *command, cwd=folder, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT)
    try:
        assert process.stdout  # noqa: S101 - for mypy
        rest = ""
        while part := await asyncio.wait_for(process.stdout.read(4096), _SILENT):
            *lines, rest = _LINE_END.split(rest + part.decode(errors="replace"))
            rest = rest[-_LONGEST_LINE:]
            for line in lines:
                yield line
        yield rest
        if await process.wait():
            log.warning("stable-diffusion.cpp ended with code %s", process.returncode)
            raise _Failed
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()


def _command(program: str, note: picture_models.Note, options: DrawIn, steps: int) -> list[str]:
    """To be run in a folder with the description in words.txt: other users can see the arguments."""
    width, height = size(note["kind"], options.shape)
    chosen = {**picture_models.paths(note), **usual(note["kind"], note["name"])[1], "-W": width, "-H": height,
              "--steps": steps, "-b": options.count, "-s": options.seed,
              "--prompt-file": "words.txt", "-o": "made-%d.png"}
    return [program, *(str(part) for pair in chosen.items() for part in pair), "--disable-image-metadata"]


async def _progress(command: list[str], folder: str, steps: int, count: int) -> AsyncIterator[Event]:
    """A `status` event for each step. What is not understood is ignored."""
    picture, before, failure = 0, steps, ""
    try:
        async with aclosing(_lines(command, folder)) as lines:
            async for line in lines:
                if found := _FAILURE.match(line):
                    failure = found[1]
                if not (found := _STEP.search(line)) or int(found[2]) != steps:
                    continue
                step = int(found[1])
                if step <= before:
                    picture += 1
                before = step
                which = f"Picture {min(picture, count)} of {count}, step" if count > 1 else "Step"
                yield {"type": "status", "text": f"{which} {step} of {steps}"}
    except _Failed:
        raise _Failed(failure) from None


def _write(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="") as file:
        file.write(text)


def _keep(folder: str, count: int) -> list[str]:
    """Move the pictures to the uploads, and give their new names."""
    made = [os.path.join(folder, f"made-{i}.png") for i in range(count)]
    if not all(map(os.path.isfile, made)):
        raise _Failed
    names = [f"{uuid.uuid4().hex}.png" for _ in made]
    for path, name in zip(made, names, strict=True):
        shutil.copyfile(path, os.path.join(config.UPLOAD_DIR, name))
    return names


async def make(body: RunIn) -> AsyncIterator[Event]:
    """A `made` event for each picture, once all of them are complete."""
    options = body.draw or DrawIn()
    note = await run_in_threadpool(picture_models.get, body.model)
    if not note or KINDS[note["kind"]]["makes"] != "pictures" or not picture_models.about(note)["installed"]:
        yield _error("model_error", f"{body.model} is not one of your models that make pictures.")
        return
    program = programs.path(picture_models.PROGRAM)
    if not program:
        yield _error("no_program", f"Making pictures needs the program {picture_models.PROGRAM}. "
                                   "Get it in Settings → Models.")
        return
    begin = time.perf_counter()
    steps = options.steps or usual(note["kind"], note["name"])[0]
    yield {"type": "status", "text": "Loading the model…"}
    try:
        # An empty folder: a description can name files that the program then looks for where it is.
        with tempfile.TemporaryDirectory(prefix="asthra-") as folder:
            _write(os.path.join(folder, "words.txt"), body.text)
            command = _command(program, note, options, steps)
            async for event in _progress(command, folder, steps, options.count):
                yield event
            names = await run_in_threadpool(_keep, folder, options.count)
    except TimeoutError:
        yield _error("timeout", "The program said nothing for a long time, so it was ended.")
        return
    except _Failed as e:
        why = f": {e.args[0][:300]}" if e.args and e.args[0] else "."
        yield _error("model_error", f"{picture_models.PROGRAM} could not make this{why}")
        return
    except OSError as e:
        log.warning("Could not make a picture (%s)", e.strerror)
        yield _error("model_error", f"The picture could not be made ({e.strerror}).")
        return
    for name in names:
        yield {"type": "made", "file": name}
    yield {"type": "done", "reason": "stop",
           "stats": {"duration_s": round(time.perf_counter() - begin, 2), "steps": steps}}
