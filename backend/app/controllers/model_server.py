"""Controller: the address of the model server."""
import asyncio

from fastapi import APIRouter, HTTPException

from .. import config, model_server
from ..logging_setup import log
from ..models import app_settings
from ..providers import Ollama
from ..providers.base import Unavailable
from ..schemas import ModelServer

router = APIRouter()


def _address(body: ModelServer) -> str:
    try:
        return model_server.cleaned(body.url)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None


@router.get("/api/model-server")
def get_model_server() -> dict:
    address = model_server.url()
    return {
        "url": model_server.shown(address),
        "default_url": model_server.shown(config.OLLAMA_URL),
        "saved": model_server.saved() is not None,
        "this_computer": model_server.on_this_computer(address),
    }


@router.put("/api/model-server")
def set_model_server(body: ModelServer) -> dict:
    address = _address(body)
    app_settings.put(model_server.SETTING, address)
    log.info("The model server is now %s", address)
    return get_model_server()


@router.delete("/api/model-server")
def forget_model_server() -> dict:
    app_settings.delete(model_server.SETTING)
    log.info("The model server is now the default, %s", model_server.shown(config.OLLAMA_URL))
    return get_model_server()


@router.post("/api/model-server/test")
async def test_model_server(body: ModelServer) -> dict:
    """Whether Ollama answers at an address, without saving it."""
    server = Ollama(_address(body))
    try:
        async with asyncio.timeout(5):  # for both questions
            version, models = await server.version(timeout=5), await server.list_models(timeout=5)
    except TimeoutError:
        return {"ok": False, "error": "It did not answer in time."}
    except Unavailable as e:
        return {"ok": False, "error": str(e)}
    return {"ok": True, "version": version, "models": len(models)}
