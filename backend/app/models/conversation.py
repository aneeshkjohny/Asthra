"""Conversation model: data access (CRUD). Controllers raise HTTP errors;
this layer returns data or None and stays HTTP-agnostic."""
import json
import uuid
from typing import Any

from .. import database as db
from .. import timestamps
from ..views.serializers import row_to_conversation
from . import upload


def create(title: str, model: str, settings: dict[str, Any],
           skills: list[str] | None = None,
           project_id: str | None = None) -> dict[str, Any]:
    skills = skills or []
    conv_id = uuid.uuid4().hex
    now = timestamps.now()
    db.execute(
        "INSERT INTO conversations (id, title, model, settings, skills, project_id, created_at, updated_at)"
        " VALUES (?,?,?,?,?,?,?,?)",
        (conv_id, title, model, json.dumps(settings or {}), json.dumps(skills), project_id, now, now),
    )
    return {
        "id": conv_id, "title": title, "model": model, "settings": settings or {},
        "skills": skills, "project_id": project_id, "created_at": now, "updated_at": now,
    }


def list_all() -> list[dict[str, Any]]:
    rows = db.get_all("SELECT * FROM conversations ORDER BY updated_at DESC")
    return [row_to_conversation(r) for r in rows]


def get(conv_id: str) -> dict[str, Any] | None:
    row = db.get_one("SELECT * FROM conversations WHERE id=?", (conv_id,))
    return row_to_conversation(row) if row else None


def update(conv_id: str, body: dict[str, Any]) -> dict[str, Any] | None:
    fields, values = [], []
    for key in ("title", "model", "settings", "skills", "project_id"):
        if key in body:
            fields.append(f"{key}=?")
            values.append(json.dumps(body[key]) if key in ("settings", "skills") else body[key])
    values.append(conv_id)
    if fields:
        db.execute(f"UPDATE conversations SET {', '.join(fields)} WHERE id=?",  # noqa: S608 - fixed column names
                   values)
    return get(conv_id)


def not_updated_since(time: str) -> list[str]:
    rows = db.get_all("SELECT id FROM conversations WHERE updated_at < ?", (time,))
    return [r["id"] for r in rows]


def delete(conv_id: str) -> None:
    delete_many([conv_id])


def delete_many(conv_ids: list[str]) -> None:
    used: set[str] = set()
    for conv_id in conv_ids:
        used |= upload.of_messages("WHERE conversation_id=?", (conv_id,))
    with db.transaction() as t:
        for conv_id in conv_ids:
            t.execute("DELETE FROM messages WHERE conversation_id=?", (conv_id,))
            t.execute("DELETE FROM conversations WHERE id=?", (conv_id,))
    upload.remove_unused(used)


def set_title_if_default(conv_id: str, title: str) -> None:
    """Auto-title a conversation from its first user message."""
    cur = db.execute(
        "UPDATE conversations SET title=? WHERE id=? AND title IN ('New Chat', 'New chat')",
        (title, conv_id),
    )
    if cur:
        db.execute(
            "UPDATE conversations SET updated_at=? WHERE id=?",
            (timestamps.now(), conv_id),
        )
