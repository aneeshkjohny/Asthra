"""Controller: where your data is, taking all of it out, and removing all of it."""
import tempfile
from datetime import datetime

from fastapi import APIRouter
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from starlette.background import BackgroundTask

from .. import config, model_server
from ..logging_setup import log
from ..models import conversation, data, message, project
from ..models import run as runs
from ..schemas import DeleteEverything
from ..services import playground, turns
from ..views import export as views_export

router = APIRouter()


@router.get("/api/data")
def about_data() -> dict:
    """Where everything is kept, and which settings let any of it leave this computer."""
    address = model_server.url()
    return {
        "database": config.DB_PATH,
        "uploads": config.UPLOAD_DIR,
        "model_host": model_server.host(address),  # never the rest: it can hold a password
        "models_on_this_computer": model_server.on_this_computer(address),
        "cloud_models": config.ALLOW_CLOUD_MODELS,
        "python_tool": config.ENABLE_PYTHON_TOOL,
        "retention_days": config.RETENTION_DAYS,
    }


@router.get("/api/export")
def export_everything() -> StreamingResponse:
    """A zip of every chat (JSON and Markdown), test run (JSON), project and uploaded file."""
    # A nameless file next to the data: the zip can be large, and nothing is left behind.
    archive = tempfile.TemporaryFile(dir=config.DATA_DIR)  # noqa: SIM115 - closed once sent
    views_export.write_zip(
        archive,
        ((c, message.list_for(c["id"])) for c in conversation.list_all()),
        ((p, project.file_paths(p["id"])) for p in project.list_all()),
        data.upload_paths(),
        runs.each(),
    )
    size = archive.tell()
    archive.seek(0)
    name = f"asthra-export-{datetime.now():%Y%m%d-%H%M%S}.zip"
    return StreamingResponse(
        iter(lambda: archive.read(1 << 20), b""), media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{name}"',
                 "Content-Length": str(size), "Cache-Control": "no-store"},
        background=BackgroundTask(archive.close),
    )


@router.delete("/api/data")
async def delete_everything(_: DeleteEverything) -> dict:
    await turns.stop_all()
    await playground.stop_all()
    await run_in_threadpool(data.delete_everything)
    log.warning("All chats, test runs, projects and uploaded files were deleted on request")
    return {"ok": True}
