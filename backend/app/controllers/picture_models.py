"""Controller: the models for pictures and video, which Asthra keeps itself. They need no Ollama."""
from typing import Any

from fastapi import APIRouter, HTTPException

from .. import picture_models
from ..logging_setup import log
from ..services import downloads
from . import incoming

router = APIRouter()


def _about(name: str) -> dict[str, Any]:
    if not picture_models.known(name):
        raise HTTPException(404, "Asthra does not know this model.")
    return picture_models.about(name)


@router.get("/api/models/pictures")
def list_models() -> dict[str, Any]:
    return picture_models.listed()


@router.post("/api/models/pictures")
async def install(name: str) -> dict[str, Any]:
    """The answer is a job: see /api/models/downloads."""
    about = _about(name)
    if lacking := picture_models.listed()["lacking"]:
        raise HTTPException(409, lacking)
    if about["installed"]:
        raise HTTPException(409, "This model is already there.")
    incoming.check_space(about["missing"])
    return downloads.picture_model(name)


@router.delete("/api/models/pictures")
def remove(name: str) -> dict[str, bool]:
    _about(name)
    if downloads.is_running(name):
        raise HTTPException(409, "This model is being downloaded. Cancel that first.")
    if not picture_models.remove(name):
        raise HTTPException(404, "This model is not there any more.")
    log.info("The model %s was removed", name)
    return {"ok": True}
