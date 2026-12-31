"""Models on their way to the model server: downloads, and files of one's own. Programs come the same way.

Each goes on by itself when the window is closed. What Ollama has of a download that was cancelled, or
that ended with Asthra, it keeps: the next one goes on from there.
"""
import asyncio
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, BinaryIO

from .. import programs
from ..logging_setup import log
from ..model_files import Note, Shelf
from ..providers.base import Provider, Report, Unavailable

_SURE_AFTER = 3  # seconds: before that, the speed says little


@dataclass
class Job:
    name: str
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    state: str = "running"  # or "done", "failed"
    done: int = 0  # bytes
    total: int = 0
    error: str = ""
    task: asyncio.Task[None] | None = None
    began: tuple[float, int] | None = None  # when the first bytes came, and how many there were already

    def report(self, done: int, total: int) -> None:
        self.done, self.total = done, total
        self.began = self.began or (time.monotonic(), done)

    def shown(self) -> dict[str, Any]:
        return {"id": self.id, "name": self.name, "state": self.state, "done": self.done, "total": self.total,
                "left": self._seconds_left(), "error": self.error}

    def _seconds_left(self) -> int | None:
        if not self.began or self.state != "running":
            return None
        took, came = time.monotonic() - self.began[0], self.done - self.began[1]
        return round((self.total - self.done) * took / came) if took > _SURE_AFTER and came > 0 else None


_jobs: dict[str, Job] = {}


async def _run(job: Job, work: Callable[[Report], Awaitable[None]]) -> None:
    try:
        await work(job.report)
        job.state = "done"
        log.info("%s is there", job.name)
    except Unavailable as e:
        job.state, job.error = "failed", str(e)
        log.warning("%s did not arrive: %s", job.name, e)
    except Exception:
        job.state, job.error = "failed", "Something went wrong. The log of the server says more."
        log.exception("%s did not arrive", job.name)


def _start(name: str, work: Callable[[Report], Awaitable[None]]) -> Job:
    for old in [j for j in _jobs.values() if j.name == name]:
        del _jobs[old.id]
    job = Job(name)
    _jobs[job.id] = job
    job.task = asyncio.create_task(_run(job, work))
    return job


def _once(name: str, work: Callable[[Report], Awaitable[None]]) -> dict[str, Any]:
    for job in _jobs.values():
        if job.name == name and job.state == "running":
            return job.shown()
    return _start(name, work).shown()


def download(server: Provider, name: str) -> dict[str, Any]:
    return _once(name, lambda report: server.pull(name, report))


def is_running(name: str) -> bool:
    return any(job.name == name and job.state == "running" for job in _jobs.values())


def files(shelf: Shelf, note: Note) -> dict[str, Any]:
    """A model that Asthra keeps itself."""
    return _once(note["name"], lambda report: shelf.install(note, report))


def program(name: str) -> dict[str, Any]:
    return _once(name, lambda report: programs.install(name, report))


def add_file(server: Provider, name: str, file: BinaryIO, size: int, sha256: str) -> dict[str, Any]:
    """Closes the file at the end."""
    async def work(report: Report) -> None:
        with file:
            await server.add_file(name, file, size, sha256, report)
    return _start(name, work).shown()


def shown() -> list[dict[str, Any]]:
    return [job.shown() for job in _jobs.values()]


async def drop(job_id: str) -> bool:
    """Cancel a job, or forget one that has ended."""
    job = _jobs.pop(job_id, None)
    if job and job.task:
        job.task.cancel()
        await asyncio.gather(job.task, return_exceptions=True)
    return job is not None


async def stop_all() -> None:
    for job_id in list(_jobs):
        await drop(job_id)
