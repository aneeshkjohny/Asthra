"""Controller: the models for pictures and video, which Asthra keeps itself. They need no Ollama."""
from typing import Any

from fastapi import APIRouter, HTTPException

from .. import model_names, picture_models
from ..logging_setup import log
from ..providers.base import Unavailable
from ..services import downloads
from . import incoming

router = APIRouter()


@router.get("/api/models/pictures")
def list_models() -> dict[str, Any]:
    return picture_models.listed()


@router.post("/api/models/pictures")
async def install(name: str) -> dict[str, Any]:
    """A file on Hugging Face: hf.co/publisher/model:file. The answer is a job: see /api/models/downloads."""
    if lacking := picture_models.listed()["lacking"]:
        raise HTTPException(409, lacking)
    note = picture_models.get(name)
    if not note:
        try:
            name = model_names.cleaned(name)
            if not name.startswith(model_names.HUB) or ":" not in name:
                raise ValueError("That is not the name of a file on Hugging Face.")
            note = await picture_models.find(name)
        except ValueError as e:
            raise HTTPException(422, str(e)) from None
        except Unavailable as e:
            raise HTTPException(502, str(e)) from None
    about = picture_models.about(note)
    if about["installed"]:
        raise HTTPException(409, "This model is already there.")
    incoming.check_space(about["missing"])
    return downloads.picture_model(note)


@router.delete("/api/models/pictures")
def remove(name: str) -> dict[str, bool]:
    note = picture_models.get(name)
    if not note:
        raise HTTPException(404, "This model is not there any more.")
    if downloads.is_running(note["name"]):
        raise HTTPException(409, "This model is being downloaded. Cancel that first.")
    picture_models.remove(note)
    log.info("The model %s was removed", name)
    return {"ok": True}
