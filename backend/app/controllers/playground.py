"""Controller: the playground, where models are tested with one input."""
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from .. import config, providers
from ..schemas import RunIn
from ..services import playground
from ..views import stream

router = APIRouter()


@router.post("/api/playground/runs")
async def run(body: RunIn) -> StreamingResponse:
    """Give an input to a model and stream its result, in the form of docs/reply-stream.md."""
    server = providers.current()
    if not config.ALLOW_CLOUD_MODELS and server.is_cloud_model(body.model):
        raise HTTPException(400, "Cloud models are disabled on this server")
    return stream.answer(playground.start(server, body).listen())
