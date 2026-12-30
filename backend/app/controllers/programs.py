"""Controller: programs that do not come with Asthra. Nothing is downloaded before somebody asks for it."""
from typing import Any

from fastapi import APIRouter, HTTPException

from .. import programs
from ..logging_setup import log
from ..services import downloads
from . import incoming

router = APIRouter()


def _about(name: str) -> dict[str, Any]:
    if not programs.known(name):
        raise HTTPException(404, "Asthra does not know this program.")
    return programs.about(name)


@router.get("/api/programs")
def list_programs() -> list[dict[str, Any]]:
    return programs.listed()


@router.post("/api/programs/{name}")
async def install(name: str) -> dict[str, Any]:
    """The answer is a job, like those of models: see /api/models/downloads."""
    about = _about(name)
    if about["lacking"]:
        raise HTTPException(409, about["lacking"])
    if about["own"]:
        raise HTTPException(409, f"Asthra uses your own build, {about['own']}.")
    if about["installed"] == about["version"]:
        raise HTTPException(409, "This program is already there.")
    incoming.check_space(about["size"] + about["unpacked"])
    return downloads.program(name)


@router.delete("/api/programs/{name}")
def remove(name: str) -> dict[str, bool]:
    _about(name)
    if not programs.remove(name):
        raise HTTPException(404, "This program is not there any more.")
    log.info("The program %s was removed", name)
    return {"ok": True}
