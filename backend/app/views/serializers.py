"""View layer: turn DB rows / raw data into clean API response dicts."""
import json
from typing import Any

from ..timestamps import with_zone


def row_to_conversation(row) -> dict[str, Any]:
    keys = row.keys()
    return {
        "id": row["id"],
        "title": row["title"],
        "model": row["model"],
        "settings": json.loads(row["settings"] or "{}"),
        "skills": json.loads(row["skills"] or "[]") if "skills" in keys else [],
        "project_id": row["project_id"] if "project_id" in keys else None,
        "created_at": with_zone(row["created_at"]),
        "updated_at": with_zone(row["updated_at"]),
    }


def row_to_project(row) -> dict[str, Any]:
    keys = row.keys()
    return {
        "id": row["id"],
        "name": row["name"],
        "description": row["description"] or "",
        "system_prompt": row["system_prompt"] or "",
        "default_skills": json.loads(row["default_skills"] or "[]"),
        "n_conversations": row["n_conversations"] if "n_conversations" in keys else 0,
        "n_files": row["n_files"] if "n_files" in keys else 0,
        "created_at": with_zone(row["created_at"]),
        "updated_at": with_zone(row["updated_at"]),
    }


def to_project_file(row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "project_id": row["project_id"],
        "name": row["name"],
        "kind": row["kind"],
        "mime": row["mime"],
        "size": row["size"],
        "created_at": with_zone(row["created_at"]),
        "url": f"/api/projects/{row['project_id']}/files/{row['id']}/download",
    }


def row_to_message(row) -> dict[str, Any]:
    keys = row.keys()
    attachments = json.loads(row["attachments"] or "[]") if "attachments" in keys else []
    # Back-compat: older rows stored only image names in the `images` column.
    if not attachments:
        legacy = json.loads(row["images"] or "[]")
        attachments = [{"name": n, "kind": "image", "url": f"/api/uploads/{n}"} for n in legacy]
    images = [a.get("name") for a in attachments if a.get("kind") == "image"]
    tools = json.loads(row["tools"] or "[]") if "tools" in keys else []
    return {
        "id": row["id"],
        "conversation_id": row["conversation_id"],
        "role": row["role"],
        "content": row["content"],
        "thinking": row["thinking"],
        "attachments": attachments,
        "images": images,
        "tools": tools,
        "sources": json.loads(row["sources"] or "[]") if "sources" in keys else [],
        "created_at": with_zone(row["created_at"]),
    }


def to_attachment(a: dict[str, Any]) -> dict[str, Any]:
    """Normalize an attachment dict to a stable key set."""
    keep = ("id", "name", "kind", "mime", "size", "url", "data_url", "text")
    return {k: a[k] for k in keep if a.get(k) not in (None, "")}
