"""Programs that do not come with Asthra. Each is downloaded only after somebody agreed.

programs.json has one fixed version of each, with the checksums of its files. A new version is a change
there, after it was tried.
"""
import ctypes
import errno
import hashlib
import json
import os
import platform
import shutil
import uuid
import zipfile
from asyncio import create_task, shield, to_thread, wait
from collections.abc import Callable
from typing import Any

import httpx

from . import config
from .providers.base import Report, Unavailable

_FILE = os.path.join(config.BACKEND_DIR, "programs.json")
_UNFINISHED = ".part"

with open(_FILE, encoding="utf-8") as _file:
    _PROGRAMS: dict[str, dict[str, Any]] = json.load(_file)


def _here() -> str:
    return f"{platform.system()} {platform.machine()}"


def _build(name: str) -> dict[str, Any] | None:
    return _PROGRAMS[name]["builds"].get(_here())


def _numbers(version: str) -> list[int]:
    return [int(part) for part in version.split(".") if part.isdecimal()]


def _is_there(library: str) -> bool:
    try:
        ctypes.CDLL(library)
    except OSError:
        return False
    return True


def _lacking(build: dict[str, Any] | None) -> str:
    """Why the program would not start on this computer, or nothing."""
    if not build:
        return f"There is no build of it for this kind of computer ({_here()})."
    oldest = build["oldest"]
    if platform.system() == "Linux":
        library, version = platform.libc_ver()
        if library != "glibc" or _numbers(version) < _numbers(oldest):
            here = f"{library} {version}".strip() or "something else"
            return (f"This Linux is too old for it, or of another kind: it needs glibc {oldest}, "
                    f"which Ubuntu 24.04 and Debian 13 have. Here it is {here}.")
    if platform.system() == "Darwin":
        version = platform.mac_ver()[0]
        # macOS 26 calls itself 16 to programs that were made for an older one. There was no other 16.
        if _numbers(version) < _numbers(oldest) and not version.startswith("16."):
            return f"It needs macOS {oldest} or newer. This is macOS {version}."
    for library, advice in build["libraries"].items():
        if not _is_there(library):
            return f"It needs {library}, which is missing here. {advice}"
    return ""


def _installed(name: str) -> str:
    """The version that is there, or nothing."""
    folder = os.path.join(config.PROGRAMS_DIR, name)
    versions = os.listdir(folder) if os.path.isdir(folder) else []
    return next((v for v in versions if not v.startswith(".")), "")  # a Mac may leave .DS_Store there


def known(name: str) -> bool:
    return name in _PROGRAMS


def about(name: str) -> dict[str, Any]:
    program, build = _PROGRAMS[name], _build(name)
    return {"name": name, **{key: program[key] for key in ("does", "maker", "licence", "page", "version")},
            "size": build["size"] if build else 0, "unpacked": build["unpacked"] if build else 0,
            "installed": _installed(name), "lacking": _lacking(build)}


def listed() -> list[dict[str, Any]]:
    return [about(name) for name in _PROGRAMS]


def _new_folder() -> str:
    folder = os.path.join(config.PROGRAMS_DIR, uuid.uuid4().hex + _UNFINISHED)
    os.makedirs(folder)
    return folder


def forget_unfinished() -> None:
    """Remove what was left when the app was ended in the middle of something."""
    if os.path.isdir(config.PROGRAMS_DIR):
        for name in os.listdir(config.PROGRAMS_DIR):
            if name.endswith(_UNFINISHED):
                shutil.rmtree(os.path.join(config.PROGRAMS_DIR, name), ignore_errors=True)


async def _fetch(build: dict[str, Any], path: str, report: Report) -> None:
    checksum, came = hashlib.sha256(), 0
    try:
        async with (httpx.AsyncClient(timeout=30, follow_redirects=True) as client,
                    client.stream("GET", build["url"]) as response):
            if response.status_code != 200:
                raise Unavailable(f"GitHub answered with an error (status {response.status_code}).")
            with open(path, "wb") as file:
                async for piece in response.aiter_bytes():
                    came += len(piece)
                    if came > build["size"]:
                        break
                    checksum.update(piece)
                    file.write(piece)
                    report(came, build["size"])
    except httpx.HTTPError:
        raise Unavailable("The download broke off. Is this computer connected to the internet?") from None
    if came != build["size"] or checksum.hexdigest() != build["sha256"]:
        raise Unavailable("What came is not the expected file. Nothing was installed.")


def _unpack(path: str, folder: str, build: dict[str, Any]) -> None:
    inside = os.path.join(os.path.realpath(folder), "")
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        outside = [e for e in entries
                   if not os.path.realpath(os.path.join(folder, e.filename)).startswith(inside)]
        if outside or sum(e.file_size for e in entries) != build["unpacked"]:
            raise zipfile.BadZipFile
        archive.extractall(folder)  # noqa: S202 - checked above
    os.chmod(os.path.join(folder, build["starts"]), 0o700)


async def _to_the_end(work: Callable[[], None]) -> None:
    """In a thread. If the download is cancelled, it still ends first, so that all of it can be removed."""
    task = create_task(to_thread(work))
    try:
        await shield(task)
    finally:
        await wait([task])


async def install(name: str, report: Report) -> None:
    """Whatever goes wrong, nothing of it stays, and a version that was there before is still there."""
    build = _build(name)
    if not build:
        raise Unavailable(_lacking(build))
    try:
        folder = _new_folder()
        try:
            archive, files = os.path.join(folder, "archive.zip"), os.path.join(folder, "files")
            await _fetch(build, archive, report)
            await _to_the_end(lambda: _unpack(archive, files, build))
            place = os.path.join(config.PROGRAMS_DIR, name)
            if os.path.isdir(place):
                os.rename(place, os.path.join(folder, "before"))
            os.makedirs(place)
            os.rename(files, os.path.join(place, _PROGRAMS[name]["version"]))
        finally:
            shutil.rmtree(folder, ignore_errors=True)
    except (zipfile.BadZipFile, FileNotFoundError):
        raise Unavailable("There is something else in the file than expected. "
                          "Nothing was installed.") from None
    except OSError as e:
        full = e.errno == errno.ENOSPC
        raise Unavailable("There is not enough space on the disk." if full
                          else f"It could not be saved ({e.strerror}).") from None


def remove(name: str) -> bool:
    if not _installed(name):
        return False
    folder = _new_folder()
    try:  # moved away first: then either all of it is gone, or nothing
        os.rename(os.path.join(config.PROGRAMS_DIR, name), os.path.join(folder, name))
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    return True
