"""Message model: data access for chat turns and their attachments."""
import re
import uuid
from typing import Any

from .. import database as db
from .. import timestamps
from ..views.serializers import row_to_message


def list_for(conv_id: str) -> list[dict[str, Any]]:
    rows = db.get_all(
        "SELECT * FROM messages WHERE conversation_id=? ORDER BY created_at, rowid",
        (conv_id,),
    )
    return [row_to_message(r) for r in rows]


_KEEP = ("id", "name", "kind", "mime", "size", "url", "text")


def _slim(a: dict[str, Any]) -> dict[str, Any]:
    # Drop bulky base64 (the file is on disk, served via `url`) to keep the DB lean.
    return {k: a[k] for k in _KEEP if a.get(k) not in (None, "")}


def add(conv_id: str, role: str, content: str,
        attachments: list[dict[str, Any]] | None = None,
        thinking: str | None = None,
        tools: list[dict[str, Any]] | None = None,
        replace_last: bool = False, replaces: str | None = None) -> dict[str, Any]:
    """Save a message. With `replace_last`, it takes the place of the previous reply, and with
    `replaces` that of the message with this ID and all after it. LookupError if there is none.
    """
    attachments = [_slim(a) for a in (attachments or [])]
    image_names = [a.get("name") for a in attachments if a.get("kind") == "image"]
    tools = tools or []
    msg_id = uuid.uuid4().hex
    now = timestamps.now()
    with db.transaction() as t:
        if replace_last:
            _delete_last_assistant(t, conv_id)
        if replaces and not _delete_from(t, conv_id, replaces):
            raise LookupError("Message not found")
        t.execute(
            "INSERT INTO messages"
            " (id, conversation_id, role, content, thinking, images, attachments, tools, created_at)"
            " VALUES (?,?,?,?,?,?,?,?,?)",
            (msg_id, conv_id, role, content, thinking,
             _json(image_names), _json(attachments), _json(tools), now),
        )
        found = t.execute(
            "UPDATE conversations SET updated_at=? WHERE id=?",
            (timestamps.now(), conv_id),
        ).rowcount
        if not found:
            raise LookupError("Conversation not found")
    return {
        "id": msg_id, "conversation_id": conv_id, "role": role, "content": content,
        "thinking": thinking, "attachments": attachments, "images": image_names,
        "tools": tools, "created_at": now,
    }


def delete_from(conv_id: str, message_id: str) -> bool:
    """Delete a message and everything after it. False, deleting nothing, if it is not in the chat.

    Attached files stay on disk: the message is usually sent again with the same ones.
    """
    with db.transaction() as t:
        return _delete_from(t, conv_id, message_id)


def _delete_from(t, conv_id: str, message_id: str) -> bool:
    row = t.execute("SELECT created_at, rowid AS position FROM messages WHERE id=? AND conversation_id=?",
                    (message_id, conv_id)).fetchone()
    if not row:
        return False
    t.execute(  # "after" in the order list_for shows them
        "DELETE FROM messages WHERE conversation_id=? AND (created_at>? OR (created_at=? AND rowid>=?))",
        (conv_id, row["created_at"], row["created_at"], row["position"]),
    )
    return True


def _json(obj: Any) -> str:
    import json
    return json.dumps(obj)


def _delete_last_assistant(t, conv_id: str) -> None:
    """Remove the newest message of a conversation, if the assistant wrote it."""
    row = t.execute(
        "SELECT id, role FROM messages WHERE conversation_id=? ORDER BY created_at DESC, rowid DESC LIMIT 1",
        (conv_id,),
    ).fetchone()
    if row and row["role"] == "assistant":
        t.execute("DELETE FROM messages WHERE id=?", (row["id"],))


def auto_title(conv_id: str, user_text: str) -> None:
    """Derive a conversation title from the first user message (kept short)."""
    from . import conversation
    title = re.sub(r"\s+", " ", user_text or "").strip()[:60]
    if title:
        conversation.set_title_if_default(conv_id, title)


def search(q: str, limit: int = 50) -> list[dict[str, Any]]:
    """Full-text-ish search (LIKE) over message content and conversation titles.

    Returns recent matches, each with a short snippet centered on the first hit.
    """
    q = (q or "").strip()
    if not q:
        return []
    escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    like = f"%{escaped}%"
    rows = db.get_all(
        """
        SELECT m.id AS message_id, m.conversation_id, m.role, m.content,
               m.created_at, c.title AS conversation_title
        FROM messages m
        JOIN conversations c ON c.id = m.conversation_id
        WHERE m.content LIKE ? ESCAPE '\\' OR c.title LIKE ? ESCAPE '\\'
        ORDER BY m.created_at DESC, m.rowid DESC
        LIMIT ?
        """,
        (like, like, limit),
    )
    q_lower = q.lower()
    out: list[dict[str, Any]] = []
    for r in rows:
        content = r["content"] or ""
        idx = content.lower().find(q_lower)
        if idx >= 0:
            start = max(0, idx - 60)
            end = min(len(content), idx + 90)
            snippet = content[start:end].replace("\n", " ")
            if start > 0:
                snippet = "…" + snippet
            if end < len(content):
                snippet = snippet + "…"
        else:
            snippet = re.sub(r"\s+", " ", content[:140])
            if len(content) > 140:
                snippet += "…"
        out.append({
            "conversation_id": r["conversation_id"],
            "conversation_title": r["conversation_title"],
            "message_id": r["message_id"],
            "role": r["role"],
            "snippet": snippet,
            "created_at": timestamps.with_zone(r["created_at"]),
        })
    return out
