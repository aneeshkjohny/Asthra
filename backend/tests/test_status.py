"""The reader is told what is happening before the first word arrives."""
import json

from conftest import new_chat, sse_events

READING = {"progress": "Reading attachments…"}
WAITING = {"progress": "Waiting for the model…"}


def _send(client, chat, attachments=None):
    message = {"role": "user", "content": "hi"}
    if attachments:
        message["attachments"] = attachments
    reply = client.post("/api/chat", json={"model": "m1", "conversation_id": chat, "messages": [message]})
    assert reply.status_code == 200
    return sse_events(reply.text)


def _upload(client):
    reply = client.post("/api/upload", files={"file": ("notes.txt", b"some notes", "text/plain")})
    assert reply.status_code == 200
    return reply.json()


def _endings(events):
    return [e for e in events if e.get("done") or "error" in e]


def test_attachments_are_announced_first(client, ollama):
    events = _send(client, new_chat(client), [_upload(client)])
    assert events[:2] == [READING, WAITING]
    assert "some notes" in ollama.requests[-1]["messages"][-1]["content"]
    assert [e.get("done") for e in _endings(events)] == [True]


def test_no_reading_status_without_attachments(client):
    events = _send(client, new_chat(client))
    assert events[0] == WAITING
    assert READING not in events
    assert [e.get("done") for e in _endings(events)] == [True]


def test_a_failure_while_reading_ends_in_one_error_and_keeps_the_question(client, monkeypatch):
    from app.services import extraction

    async def broken(*args, **kwargs):
        raise OSError("disk gone")

    monkeypatch.setattr(extraction, "read", broken)
    chat = new_chat(client)
    events = _send(client, chat, [_upload(client)])
    assert events[0] == READING  # sent before the files were read
    assert len(_endings(events)) == 1 and "error" in events[-1]
    assert "disk gone" not in json.dumps(events)  # details stay in the server log
    saved = client.get(f"/api/conversations/{chat}").json()["messages"]
    assert [(m["role"], m["content"]) for m in saved] == [("user", "hi")]
