"""Controller: the models. Finding, downloading, adding one's own, and removing them."""
import hashlib
import shutil
import tempfile
from typing import Annotated, Any, BinaryIO

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool

from .. import config, device, hugging_face, manifest, model_names, model_server, ollama_library, providers
from ..logging_setup import log
from ..providers.base import Model, Provider, Unavailable
from ..schemas import ModelDownload
from ..services import downloads

router = APIRouter()
_KEEP_FREE = 1_000_000_000  # bytes, on the disk with the data
_PIECE = 4 * 1024 * 1024


async def _installed(server: Provider) -> list[Model]:
    try:
        return await server.list_models(timeout=10)
    except Unavailable as e:
        raise HTTPException(502, f"Ollama unreachable at {model_server.shown(server.address)}: {e}") from None


@router.get("/api/models")
async def list_models() -> Any:
    return await _installed(providers.current())


@router.delete("/api/models")
async def remove_model(name: str) -> dict[str, bool]:
    try:
        there = await providers.current().remove(name)
    except Unavailable as e:
        raise HTTPException(502, str(e)) from None
    if not there:
        raise HTTPException(404, "This model is not there any more.")
    log.info("The model %s was removed", name)
    return {"ok": True}


@router.get("/api/models/suggested")
def suggested() -> list[dict[str, Any]]:
    """Those that Asthra was tried with."""
    return manifest.suggested()


async def _on_hugging_face(name: str) -> dict[str, Any]:
    """Its versions. Of one that is not public only the name: Ollama may have a key for it."""
    named = {"name": name, "size": 0, "parameter_size": "", "capabilities": [], "tests": ""}
    try:
        repo = await hugging_face.versions(name)
    except hugging_face.NotPublic:
        if ":" not in name:
            raise
        return {"named": named}
    return {"named": named} if repo["restricted"] and ":" in name else {"repo": repo}


@router.get("/api/models/find")
async def find(q: Annotated[str, Query(max_length=500)]) -> dict[str, Any]:
    """What was typed or pasted: words to search for, or the name or link of a model."""
    try:
        name = model_names.cleaned(q)
    except ValueError as e:
        if not q.strip() or model_names.is_link(q):
            raise HTTPException(422, str(e)) from None
        name = ""
    found: dict[str, Any] = {"named": None, "repo": None, "models": []}
    try:
        if name.startswith(model_names.HUB):
            found |= await _on_hugging_face(name)
        elif name and (model_names.is_link(q) or ":" in name):
            found["named"] = await ollama_library.about(name)
        else:
            found["models"] = await hugging_face.search(q.strip())
    except Unavailable as e:
        raise HTTPException(502, str(e)) from None
    return found


@router.get("/api/models/device")
def about_device() -> dict[str, Any]:
    """What the computer has that the models run on, to tell which of them fit."""
    return device.about()


@router.get("/api/models/downloads")
def list_downloads() -> list[dict[str, Any]]:
    return downloads.shown()


@router.post("/api/models/downloads")
async def download(body: ModelDownload) -> dict[str, Any]:
    server = providers.current()
    try:
        name = model_names.cleaned(body.name)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    if not config.ALLOW_CLOUD_MODELS and server.is_cloud_model(name):
        raise HTTPException(400, "This model runs on ollama.com, not on your computer. "
                                 "Such models are switched off.")
    return downloads.download(server, name)


@router.delete("/api/models/downloads/{job_id}")
async def drop_download(job_id: str) -> dict[str, bool]:
    if not await downloads.drop(job_id):
        raise HTTPException(404, "There is no such download.")
    return {"ok": True}


async def _received(request: Request, file: BinaryIO) -> str:
    """Write the body of a request into a file. Returns its SHA-256."""
    checksum = hashlib.sha256()

    def keep(piece: bytes) -> None:
        checksum.update(piece)
        file.write(piece)

    waiting, checked = bytearray(), False
    async for chunk in request.stream():
        waiting += chunk
        if not checked and len(waiting) >= 4:
            checked = waiting.startswith(b"GGUF")
            if not checked:
                break
        if len(waiting) >= _PIECE:
            await run_in_threadpool(keep, bytes(waiting))
            waiting.clear()
    if not checked:
        raise HTTPException(415, "This is not a GGUF file. Convert the model to GGUF first.")
    await run_in_threadpool(keep, bytes(waiting))
    return checksum.hexdigest()


@router.post("/api/models/own")
async def add_own(request: Request, name: Annotated[str, Query(max_length=200)]) -> dict[str, Any]:
    """A model as a GGUF file, which is the body of the request."""
    server = providers.current()
    try:
        name = model_names.own(name)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    try:
        size = int(request.headers["content-length"])
    except (KeyError, ValueError):
        raise HTTPException(411, "The size of the file is missing.") from None
    if model_names.full(name) in [model_names.full(m.name) for m in await _installed(server)]:
        raise HTTPException(409, f"There is already a model called {name}. "
                                 "Choose another name, or remove it first.")
    if shutil.disk_usage(config.DATA_DIR).free < size + _KEEP_FREE:
        raise HTTPException(507, "There is not enough space on the disk for this file.")
    # A nameless file next to the data: it can be large, and nothing is left behind.
    file = tempfile.TemporaryFile(dir=config.DATA_DIR)  # noqa: SIM115 - closed below, or by the job
    try:
        sha256 = await _received(request, file)
        file.seek(0)
        return downloads.add_file(server, name, file, size, sha256)
    except BaseException:  # also when the browser goes away
        file.close()
        raise
