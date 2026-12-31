"""Making pictures or a video from a description, for the playground. stable-diffusion.cpp does this, without
Ollama.

It is started for each test and ends with it: then its memory is free again, and no other port is open.
"""
import asyncio
import os
import re
import shutil
import signal
import sys
import tempfile
import time
import uuid
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import aclosing, suppress
from typing import Any

from fastapi.concurrency import run_in_threadpool

from .. import config, device, picture_models, programs
from ..logging_setup import log
from ..model_files import Note
from ..picture_kinds import KINDS, usual
from ..schemas import DrawIn, FilmIn, RunIn
from .turns import Event

_SILENT = 30 * 60  # seconds. On a processor alone, one step can take many minutes
_LOOK = 1.0  # seconds, from one look at the temperature to the next
_COOLER = 10  # °C below the limit, until it goes on. With less it would be halted again at once
_LONG_ENOUGH = 60  # seconds. Then it goes on as soon as it is below the limit
_STEP = re.compile(r"\| *(\d+)/(\d+) - +[\d.]+ ?(?:it/s|s/it)")  # while it loads, there is MB/s instead
_FAILURE = re.compile(r"^\[E\] (.*?)(?: --- \S+:\d+)?$")
_LINE_END = re.compile(r"[\r\n]|\x1b\[K")  # the last: after each step, long before the next line begins
_LONGEST_LINE = 10_000


class _Failed(Exception):
    """With what the program said last about it, or nothing."""


def size(kind: str, shape: str) -> tuple[int, int]:
    """Width and height. In every shape there is about as much to draw as in the usual one of the kind."""
    width, height = KINDS[kind]["width"], KINDS[kind]["height"]
    if KINDS[kind]["makes"] == "video":  # the usual one is in landscape
        side = round((width * height) ** 0.5 / 16) * 16
        return {"portrait": (height, width), "square": (side, side)}.get(shape, (width, height))
    long, short = (round(side * part / 64) * 64 for side, part in ((width, 1.25), (height, 0.8125)))
    return {"landscape": (long, short), "portrait": (short, long)}.get(shape, (width, height))


def _error(code: str, text: str) -> Event:
    return {"type": "error", "code": code, "text": text}


async def _read(output: asyncio.StreamReader, said: asyncio.Queue[str | int | None]) -> None:
    rest = ""
    while part := await output.read(4096):
        *lines, rest = _LINE_END.split(rest + part.decode(errors="replace"))
        rest = rest[-_LONGEST_LINE:]
        for line in lines:
            said.put_nowait(line)
    said.put_nowait(rest)
    said.put_nowait(None)


async def _keep_cool(process: asyncio.subprocess.Process, said: asyncio.Queue[str | int | None]) -> None:
    """Halt the program at the limit, and let it go on when the graphics card is cooler. Says how hot it is
    while it is halted, and then 0."""
    limit, halted, since = config.MAX_GPU_TEMPERATURE, False, 0.0
    if sys.platform == "win32" or not limit:  # Windows has no signal for this
        return
    degrees = await run_in_threadpool(device.temperature)
    while degrees is not None:
        # A halted program keeps the card awake: in a warm place it does not get much cooler.
        enough = 1 if time.monotonic() - since > _LONG_ENOUGH else _COOLER
        if halted and degrees <= limit - enough:
            process.send_signal(signal.SIGCONT)
            halted = False
            said.put_nowait(0)
        elif not halted and degrees >= limit:
            process.send_signal(signal.SIGSTOP)
            halted, since = True, time.monotonic()
        if halted:
            said.put_nowait(degrees)
        await asyncio.sleep(_LOOK)
        now = await run_in_threadpool(device.temperature)
        degrees = degrees if now is None else now  # not readable for a moment


async def _lines(command: list[str], folder: str) -> AsyncGenerator[str | int]:
    """What the program says, and the numbers of _keep_cool. It is ended if nobody listens any more, or if it
    is silent for long."""
    process = await asyncio.create_subprocess_exec(
        *command, cwd=folder, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT)
    assert process.stdout  # noqa: S101 - for mypy
    said: asyncio.Queue[str | int | None] = asyncio.Queue()
    tasks = [asyncio.create_task(_read(process.stdout, said)), asyncio.create_task(_keep_cool(process, said))]
    try:
        while (line := await asyncio.wait_for(said.get(), _SILENT)) is not None:
            yield line
        if await process.wait():
            log.warning("stable-diffusion.cpp ended with code %s", process.returncode)
            raise _Failed
    finally:
        for task in tasks:
            task.cancel()
        if process.returncode is None:
            with suppress(ProcessLookupError):
                process.kill()
            await process.wait()
        await asyncio.gather(*tasks, return_exceptions=True)


def _command(program: str, note: Note, options: DrawIn | FilmIn, steps: int) -> list[str]:
    """To be run in a folder with the description in words.txt: other users can see the arguments."""
    kind = KINDS[note["kind"]]
    width, height = size(note["kind"], options.shape)
    chosen: dict[str, Any] = {
        **picture_models.shelf.paths(note), **usual(note["kind"], note["name"])[1], "-W": width, "-H": height,
        "--steps": steps, "-s": options.seed, "--prompt-file": "words.txt"}
    flags = ["--disable-image-metadata"]
    if isinstance(options, FilmIn):
        # One frame more than fits: these models make the first one, and then four at a time.
        chosen |= {"-M": "vid_gen", "--video-frames": options.seconds * kind["fps"] + 1, "--fps": kind["fps"],
                   "-o": _names(options)[0]}
        flags.append("--vae-tiling")  # without it, the end needs twice as much memory as all before
    else:
        chosen |= {"-b": options.count, "-o": "made-%d.png"}
    return [program, *(str(part) for pair in chosen.items() for part in pair), *flags]


def _names(options: DrawIn | FilmIn) -> list[str]:
    """The files that the program makes."""
    return ["made.webm"] if isinstance(options, FilmIn) else [f"made-{i}.png" for i in range(options.count)]


async def _progress(command: list[str], folder: str, options: DrawIn | FilmIn,
                    stats: dict[str, Any]) -> AsyncIterator[Event]:
    """A `status` event for each step, and while the graphics card cools down. How long that took is added to
    `stats`. What is not understood is ignored."""
    steps, count, makes_video = stats["steps"], len(_names(options)), isinstance(options, FilmIn)
    picture, before, failure = 0, steps, ""
    doing, hot, halted = "Loading the model…", 0, 0.0
    try:
        async with aclosing(_lines(command, folder)) as lines:
            async for line in lines:
                if isinstance(line, int):
                    if line:
                        halted = halted or time.perf_counter()
                        if line != hot:
                            yield {"type": "status",
                                   "text": f"The graphics card is at {line} °C. Waiting until it is cooler…"}
                    else:
                        cooled = time.perf_counter() - halted
                        stats["cooling_s"] = round(stats.get("cooling_s", 0) + cooled, 2)
                        halted = 0.0
                        yield {"type": "status", "text": doing}
                    hot = line
                    continue
                if found := _FAILURE.match(line):
                    failure = found[1]
                if makes_video and "sample completed" in line:  # the rest has no steps
                    doing = "Putting the frames together…"
                    yield {"type": "status", "text": doing}
                if not (found := _STEP.search(line)) or int(found[2]) != steps:
                    continue
                step = int(found[1])
                if step <= before:
                    picture += 1
                before = step
                which = f"Picture {min(picture, count)} of {count}, step" if count > 1 else "Step"
                doing = f"{which} {step} of {steps}"
                yield {"type": "status", "text": doing}
    except _Failed:
        raise _Failed(failure) from None


def _write(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="") as file:
        file.write(text)


def _keep(folder: str, files: list[str]) -> list[str]:
    """Copy them to the uploads, and give their new names."""
    made = [os.path.join(folder, file) for file in files]
    if not all(map(os.path.isfile, made)):
        raise _Failed
    names = [uuid.uuid4().hex + os.path.splitext(file)[1] for file in files]
    for path, name in zip(made, names, strict=True):
        shutil.copyfile(path, os.path.join(config.UPLOAD_DIR, name))
    return names


async def make(body: RunIn) -> AsyncIterator[Event]:
    """A `made` event for each picture or the video, once all of it is complete."""
    options = body.film or body.draw or DrawIn()
    makes = "video" if body.film else "pictures"
    note = await run_in_threadpool(picture_models.shelf.get, body.model)
    if not note or KINDS[note["kind"]]["makes"] != makes or not picture_models.about(note)["installed"]:
        yield _error("model_error", f"{body.model} is not one of your models that make {makes}.")
        return
    program = programs.path(picture_models.PROGRAM)
    if not program:
        yield _error("no_program", f"Making {makes} needs the program {picture_models.PROGRAM}. "
                                   "Get it in Settings → Models.")
        return
    begin = time.perf_counter()
    stats: dict[str, Any] = {"steps": options.steps or usual(note["kind"], note["name"])[0]}
    yield {"type": "status", "text": "Loading the model…"}
    try:
        # An empty folder: a description can name files that the program then looks for where it is.
        with tempfile.TemporaryDirectory(prefix="asthra-") as folder:
            _write(os.path.join(folder, "words.txt"), body.text)
            command = _command(program, note, options, stats["steps"])
            async for event in _progress(command, folder, options, stats):
                yield event
            names = await run_in_threadpool(_keep, folder, _names(options))
    except TimeoutError:
        yield _error("timeout", "The program said nothing for a long time, so it was ended.")
        return
    except _Failed as e:
        why = f": {e.args[0][:300]}" if e.args and e.args[0] else "."
        yield _error("model_error", f"{picture_models.PROGRAM} could not make this{why}")
        return
    except OSError as e:
        log.warning("Could not make %s (%s)", makes, e.strerror)
        yield _error("model_error", f"The {makes} could not be made ({e.strerror}).")
        return
    for name in names:
        yield {"type": "made", "file": name}
    yield {"type": "done", "reason": "stop",
           "stats": {"duration_s": round(time.perf_counter() - begin, 2), **stats}}
