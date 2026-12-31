"""Controller: file upload (type-aware) and serving stored uploads."""
import base64
import os
import uuid

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse

from .. import config, extractors, sound
from ..limits import save_upload
from ..models.attachment import detect_kind
from ..services import extraction
from ..views.serializers import to_attachment

router = APIRouter()

# Only these may be displayed by the browser. Everything else is downloaded.
# (SVG is deliberately missing: it can carry script.)
_INLINE_TYPES = {
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".gif": "image/gif", ".webp": "image/webp", ".bmp": "image/bmp", ".webm": "video/webm",
    ".wav": "audio/wav",
}
_SAFE_HEADERS = {"X-Content-Type-Options": "nosniff", "Content-Security-Policy": "sandbox"}


@router.post("/api/upload")
async def upload(background: BackgroundTasks, file: UploadFile = File(...)) -> dict:
    reason = extractors.unsupported_reason(file.filename or "")
    if reason:
        raise HTTPException(415, reason)
    stored = uuid.uuid4().hex + os.path.splitext(file.filename or "")[1]
    path = os.path.join(config.UPLOAD_DIR, stored)
    size = await save_upload(file, path)

    mime = file.content_type or "application/octet-stream"
    kind = detect_kind(file.filename, mime)
    background.add_task(extraction.prepare, path, stored, kind)

    data_url = ""
    if kind == "image":  # for the preview: not every kind of image is shown from its address
        with open(path, "rb") as f:
            data_url = f"data:{mime};base64,{base64.b64encode(f.read()).decode()}"

    return to_attachment({
        "id": stored,
        "name": file.filename or stored,
        "kind": kind,
        "mime": mime,
        "size": size,
        "url": f"/api/uploads/{stored}",
        "data_url": data_url,
        "text": "",
    })


@router.post("/api/upload/sound")
async def upload_sound(file: UploadFile = File(...)) -> dict:
    """For the playground. The browser has converted it."""
    stored = uuid.uuid4().hex + ".wav"
    path = os.path.join(config.UPLOAD_DIR, stored)
    await save_upload(file, path)
    try:
        seconds = await run_in_threadpool(sound.seconds, path)
    except sound.NotThis:
        os.remove(path)
        raise HTTPException(415, "This is not a WAV file with one channel, 16,000 values a second and"
                                 " 16 bits.") from None
    if seconds > sound.LONGEST:
        os.remove(path)
        raise HTTPException(413, f"This is longer than {sound.LONGEST // 60} minutes.")
    return {"id": stored, "seconds": seconds}


@router.get("/api/uploads/{filename}")
def get_upload(filename: str) -> FileResponse:
    safe = os.path.basename(filename)
    path = os.path.join(config.UPLOAD_DIR, safe)
    if not os.path.isfile(path):
        raise HTTPException(404, "Not found")
    inline_type = _INLINE_TYPES.get(os.path.splitext(safe)[1].lower())
    if inline_type:
        return FileResponse(path, media_type=inline_type, headers=_SAFE_HEADERS)
    # `filename=` makes this a download (Content-Disposition: attachment).
    return FileResponse(path, media_type="application/octet-stream", filename=safe,
                        headers=_SAFE_HEADERS)
