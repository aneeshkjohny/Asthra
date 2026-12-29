"""The reader is told what is happening before the first word arrives."""
import json

from conftest import new_chat, saved, send, texts

READING, WAITING = "Reading attachments…", "Waiting for the model…"


def _upload(client):
    reply = client.post("/api/upload", files={"file": ("notes.txt", b"some notes", "text/plain")})
    assert reply.status_code == 200
    return reply.json()


def _endings(events):
    return [e["type"] for e in events if e["type"] in ("done", "error")]


def test_attachments_are_announced_first(client, ollama):
    events = send(client, attachments=[_upload(client)])
    assert [e["text"] for e in events[:2]] == texts(events, "status") == [READING, WAITING]
    assert "some notes" in ollama.requests[-1]["messages"][-1]["content"]
    assert _endings(events) == ["done"]


def test_no_reading_status_without_attachments(client):
    events = send(client)
    assert texts(events, "status") == [WAITING] and events[0]["type"] == "status"
    assert _endings(events) == ["done"]


def test_a_failure_while_reading_ends_in_one_error_and_keeps_the_question(client, monkeypatch):
    from app.services import extraction

    async def broken(*args, **kwargs):
        raise OSError("disk gone")

    monkeypatch.setattr(extraction, "read", broken)
    chat = new_chat(client)
    events = send(client, chat, attachments=[_upload(client)])
    assert texts(events[:1], "status") == [READING]  # sent before the files were read
    assert _endings(events) == ["error"] and events[-1]["type"] == "error"
    assert "disk gone" not in json.dumps(events)  # details stay in the server log
    assert saved(client, chat) == [("user", "hi")]
