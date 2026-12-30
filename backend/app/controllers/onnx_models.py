"""Controller: the ONNX models, which Asthra keeps and runs itself. They need no Ollama."""
import os
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request

from .. import model_names
from ..logging_setup import log
from ..onnx import Unusable, isolated, store
from ..schemas import OnnxDescription
from . import incoming

router = APIRouter()
_LARGEST = 2 ** 31 - 1  # bytes. The format has no larger files


def _gone() -> HTTPException:
    return HTTPException(404, "This model is not there any more.")


def _check_free(name: str) -> None:
    if store.get(name):
        raise HTTPException(409, f"There is already a model called {name}. "
                                 "Choose another name, or remove it first.")


@router.get("/api/models/onnx")
def list_models() -> list[store.OnnxModel]:
    return store.listed()


@router.post("/api/models/onnx")
async def add_model(request: Request, name: Annotated[str, Query(max_length=200)]) -> store.OnnxModel:
    """The file is the body of the request. The answer has a guess of what the model does."""
    try:
        name = model_names.plain(name)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    size = incoming.size_of(request)
    _check_free(name)
    if size > _LARGEST:
        raise HTTPException(413, "ONNX models of 2 GB or more are in several files, which Asthra cannot use.")
    incoming.check_space(size)
    path = store.new_file()
    try:
        with open(path, "wb") as file:
            await incoming.receive(request, file)
        about = await isolated.about(path)
        _check_free(name)  # again: another file could have come in the meantime
        model = store.add(name, path, about)
    except Unusable as e:
        raise HTTPException(415, f"This file {e}") from None
    finally:
        if os.path.exists(path):  # also when the browser goes away
            os.remove(path)
    log.info("The ONNX model %s was added", name)
    return model


@router.put("/api/models/onnx")
def describe_model(name: str, body: OnnxDescription) -> dict[str, bool]:
    if not store.describe(name, body.does, body.names):
        raise _gone()
    return {"ok": True}


@router.delete("/api/models/onnx")
def remove_model(name: str) -> dict[str, bool]:
    if not store.remove(name):
        raise _gone()
    log.info("The ONNX model %s was removed", name)
    return {"ok": True}
