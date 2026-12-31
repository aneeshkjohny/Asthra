"""Controller: the models for pictures and video, and for speech, which Asthra keeps itself. They need no
Ollama."""
from types import ModuleType
from typing import Any, Literal

from fastapi import APIRouter, HTTPException

from .. import model_names, picture_models, speech_models
from ..logging_setup import log
from ..providers.base import Unavailable
from ..services import downloads
from . import incoming

router = APIRouter()
_KEPT: dict[str, ModuleType] = {"pictures": picture_models, "speech": speech_models}
Which = Literal["pictures", "speech"]


@router.get("/api/models/{which}")
def list_models(which: Which) -> dict[str, Any]:
    return _KEPT[which].listed()


@router.post("/api/models/{which}")
async def install(which: Which, name: str) -> dict[str, Any]:
    """One on Hugging Face: hf.co/publisher/model:version. The answer is a job: see /api/models/downloads."""
    models = _KEPT[which]
    if lacking := models.listed()["lacking"]:
        raise HTTPException(409, lacking)
    note = models.shelf.get(name)
    if not note:
        try:
            name = model_names.cleaned(name)
            if not name.startswith(model_names.HUB) or ":" not in name:
                raise ValueError("That is not the name of a file on Hugging Face.")
            note = await models.find(name)
        except ValueError as e:
            raise HTTPException(422, str(e)) from None
        except Unavailable as e:
            raise HTTPException(502, str(e)) from None
    about = models.about(note)
    if about["installed"]:
        raise HTTPException(409, "This model is already there.")
    incoming.check_space(about["missing"])
    return downloads.files(models.shelf, note)


@router.delete("/api/models/{which}")
def remove(which: Which, name: str) -> dict[str, bool]:
    shelf = _KEPT[which].shelf
    note = shelf.get(name)
    if not note:
        raise HTTPException(404, "This model is not there any more.")
    if downloads.is_running(note["name"]):
        raise HTTPException(409, "This model is being downloaded. Cancel that first.")
    shelf.remove(note)
    log.info("The model %s was removed", name)
    return {"ok": True}
