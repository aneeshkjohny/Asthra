"""Controller (Phase 4): Projects — workspaces grouping chats, files & default skills."""
import os
import uuid

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from .. import extractors
from ..limits import save_upload
from ..models import project
from ..models.attachment import detect_kind
from ..schemas import ProjectCreate, ProjectPatch
from ..services import extraction

router = APIRouter()


def _get_or_404(project_id: str) -> dict:
    p = project.get(project_id)
    if not p:
        raise HTTPException(404, "Project not found")
    return p


@router.get("/api/projects")
def list_projects() -> list:
    return project.list_all()


@router.post("/api/projects")
def create_project(body: ProjectCreate) -> dict:
    return project.create(**body.model_dump())


@router.get("/api/projects/{project_id}")
def get_project(project_id: str) -> dict:
    p = _get_or_404(project_id)
    p["files"] = project.list_files(project_id)
    return p


@router.patch("/api/projects/{project_id}")
def update_project(project_id: str, body: ProjectPatch) -> dict:
    _get_or_404(project_id)
    updated = project.update(project_id, body.model_dump(exclude_unset=True, exclude_none=True))
    if not updated:
        raise HTTPException(404, "Project not found")
    return updated


@router.delete("/api/projects/{project_id}")
def delete_project(project_id: str) -> dict:
    _get_or_404(project_id)
    project.delete(project_id)
    return {"deleted": project_id}


# --- project files ---------------------------------------------------------

@router.get("/api/projects/{project_id}/files")
def list_files(project_id: str) -> list:
    _get_or_404(project_id)
    return project.list_files(project_id)


@router.post("/api/projects/{project_id}/files")
async def add_file(project_id: str, background: BackgroundTasks, file: UploadFile = File(...)) -> dict:
    _get_or_404(project_id)
    reason = extractors.unsupported_reason(file.filename or "")
    if reason:
        raise HTTPException(415, reason)
    stored = uuid.uuid4().hex + os.path.splitext(file.filename or "")[1]
    path = os.path.join(project.file_dir(project_id), stored)
    size = await save_upload(file, path)
    mime = file.content_type or "application/octet-stream"
    kind = detect_kind(file.filename, mime)
    background.add_task(extraction.prepare, path, stored, kind)
    return project.add_file(project_id, {
        "filename": stored,
        "name": file.filename or stored,
        "kind": kind,
        "mime": mime,
        "size": size,
    })


@router.delete("/api/projects/{project_id}/files/{file_id}")
def delete_file(project_id: str, file_id: str) -> dict:
    _get_or_404(project_id)
    if not project.delete_file(project_id, file_id):
        raise HTTPException(404, "File not found")
    return {"deleted": file_id}


@router.get("/api/projects/{project_id}/files/{file_id}/download")
def download_file(project_id: str, file_id: str) -> FileResponse:
    _get_or_404(project_id)
    row = project.get_file_row(project_id, file_id)
    if not row:
        raise HTTPException(404, "File not found")
    path = os.path.join(project.file_dir(project_id), row["filename"])
    if not os.path.isfile(path):
        raise HTTPException(404, "File not found on disk")
    return FileResponse(path, filename=row["name"], media_type="application/octet-stream",
                        headers={"X-Content-Type-Options": "nosniff", "Content-Security-Policy": "sandbox"})
