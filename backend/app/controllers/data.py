"""Controller: take all your data out, or remove all of it."""
import tempfile
from datetime import datetime

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from starlette.background import BackgroundTask

from .. import config
from ..logging_setup import log
from ..models import conversation, data, message, project
from ..schemas import DeleteEverything
from ..views import export as views_export

router = APIRouter()


@router.get("/api/export")
def export_everything() -> StreamingResponse:
    """A zip of every chat (JSON and Markdown), project and uploaded file."""
    # A nameless file next to the data: the zip can be large, and nothing is left behind.
    archive = tempfile.TemporaryFile(dir=config.DATA_DIR)  # noqa: SIM115 - closed once sent
    views_export.write_zip(
        archive,
        ((c, message.list_for(c["id"])) for c in conversation.list_all()),
        ((p, project.file_paths(p["id"])) for p in project.list_all()),
        data.upload_paths(),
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
def delete_everything(_: DeleteEverything) -> dict:
    data.delete_everything()
    log.warning("All chats, projects and uploaded files were deleted on request")
    return {"ok": True}
