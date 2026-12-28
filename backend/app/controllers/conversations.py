"""Controller: conversation CRUD, per-conversation messages, search, and export."""
import re
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from ..models import conversation as conversations
from ..models import message as messages
from ..models import project as projects
from ..schemas import ConversationCreate, ConversationPatch, MessageIn
from ..views import export as views_export

router = APIRouter()


def _get_or_404(conv_id: str) -> dict:
    conv = conversations.get(conv_id)
    if not conv:
        raise HTTPException(404, "Conversation not found")
    return conv


def _check_project(project_id) -> None:
    if project_id and not projects.get(project_id):
        raise HTTPException(404, "Project not found")


@router.get("/api/search")
def search(q: str = Query("", description="Search term (message content or title)")) -> list:
    return messages.search(q)


@router.get("/api/conversations/{conv_id}/export")
def export_conv(conv_id: str, format: str = "md") -> Response:
    """Download the whole conversation as Markdown or standalone HTML."""
    conv = _get_or_404(conv_id)
    msgs = messages.list_for(conv_id)
    if format == "html":
        body, media, ext = views_export.render_html(conv, msgs), "text/html", "html"
    else:
        body, media, ext = views_export.render_md(conv, msgs), "text/markdown", "md"
    title = (conv.get("title") or "conversation")[:60]
    filename = re.sub(r'[\x00-\x1f\x7f"\\/]', "-", title).replace(" ", "_")
    # HTTP headers are Latin-1 only, so send an ASCII fallback plus the real name (RFC 5987).
    ascii_name = filename.encode("ascii", "ignore").decode().strip("_-") or "conversation"
    return Response(
        content=body,
        media_type=media,
        headers={"Content-Disposition":
                 f'attachment; filename="{ascii_name}.{ext}"; '
                 f"filename*=UTF-8''{quote(filename, safe='')}.{ext}"},
    )


@router.post("/api/conversations")
def create_conv(body: ConversationCreate) -> dict:
    _check_project(body.project_id)
    return conversations.create(
        title=body.title,
        model=body.model,
        settings=body.settings.model_dump(exclude_none=True),
        skills=body.skills,
        project_id=body.project_id,
    )


@router.get("/api/conversations")
def list_convs() -> list:
    return conversations.list_all()


@router.get("/api/conversations/{conv_id}")
def get_conv(conv_id: str) -> dict:
    conv = _get_or_404(conv_id)
    conv["messages"] = messages.list_for(conv_id)
    return conv


@router.patch("/api/conversations/{conv_id}")
def update_conv(conv_id: str, body: ConversationPatch) -> dict:
    _get_or_404(conv_id)
    # Only the fields the client sent. null is meaningful for project_id and nothing else.
    changes = {k: v for k, v in body.model_dump(exclude_unset=True).items()
               if v is not None or k == "project_id"}
    if "settings" in changes:
        changes["settings"] = {k: v for k, v in changes["settings"].items() if v is not None}
    _check_project(changes.get("project_id"))
    updated = conversations.update(conv_id, changes)
    if not updated:
        raise HTTPException(404, "Conversation not found")
    return updated


@router.delete("/api/conversations/{conv_id}")
def delete_conv(conv_id: str) -> dict:
    _get_or_404(conv_id)
    conversations.delete(conv_id)
    return {"deleted": conv_id}


@router.post("/api/conversations/{conv_id}/messages")
def add_message(conv_id: str, body: MessageIn) -> dict:
    _get_or_404(conv_id)
    return messages.add(conv_id, body.role, body.content, body.attachments, body.thinking)


@router.delete("/api/conversations/{conv_id}/messages/{message_id}")
def delete_messages_from(conv_id: str, message_id: str) -> dict:
    """Remove a message and what followed it, so that it can be edited and sent again."""
    _get_or_404(conv_id)
    if not messages.delete_from(conv_id, message_id):
        raise HTTPException(404, "Message not found")
    return {"deleted_from": message_id}
