"""Controller: the playground, where models are tested with one input."""
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse

from .. import config, providers
from ..models import run as runs
from ..providers.base import Provider
from ..schemas import ResultIn, ReviewIn, RunIn
from ..services import playground, review
from ..views import stream

router = APIRouter()


def _server_for(body: RunIn) -> Provider:
    server = providers.current()
    # Some models are not run by this server.
    own = body.pictures is not None or body.sound is not None or playground.goes_on(body)
    if not own and not config.ALLOW_CLOUD_MODELS and server.is_cloud_model(body.model):
        raise HTTPException(400, "Cloud models are disabled on this server")
    return server


@router.post("/api/playground/runs")
async def run(body: RunIn) -> StreamingResponse:
    """Give an input to a model and stream its result, in the form of docs/reply-stream.md."""
    return stream.answer(playground.start(_server_for(body), body).listen())


@router.post("/api/playground/runs/{run_id}/results")
async def add_result(run_id: str, body: ResultIn) -> StreamingResponse:
    """Give the input and settings of a run to another model."""
    same = playground.again(await run_in_threadpool(get_run, run_id), body.model)
    return stream.answer(playground.start(_server_for(same), same, run_id).listen())


@router.get("/api/playground/tests")
def list_tests() -> list[dict[str, Any]]:
    """Those that are running and go on without a window."""
    return playground.going_on()


@router.post("/api/playground/tests/{test_id}/stop")
async def stop_test(test_id: str) -> dict:
    """Answers once it has ended."""
    if not await playground.stop(test_id):
        raise HTTPException(404, "This test is not running")
    return {"ok": True}


@router.post("/api/playground/instructions")
def instructions(body: ReviewIn) -> dict[str, str]:
    """What a model would be told for a review with these settings, and the usual part that can be changed."""
    return {"usual": review.USUAL, "whole": review.instructions(body)}


@router.get("/api/playground/runs")
def list_runs() -> list[dict[str, Any]]:
    return runs.latest()


@router.get("/api/playground/times")
def list_times() -> list[dict[str, Any]]:
    """How long earlier videos took on this computer, to say what the next one will take."""
    return runs.times()


@router.get("/api/playground/runs/{run_id}")
def get_run(run_id: str) -> dict[str, Any]:
    found = runs.get(run_id)
    if not found:
        raise HTTPException(404, "Test run not found")
    return found


@router.delete("/api/playground/runs/{run_id}")
def delete_run(run_id: str) -> dict:
    if not runs.delete(run_id):
        raise HTTPException(404, "Test run not found")
    return {"ok": True}
