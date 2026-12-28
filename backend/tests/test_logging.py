"""The server says what happened and never what was said."""
import json
import logging
import re

from conftest import new_chat, sse_events

CANARY = "SECRET-CANARY"


def logged(caplog):
    """Everything the server logged, formatted as it would be written out."""
    formatter = logging.Formatter("%(name)s %(message)s")
    return "\n".join(
        formatter.format(record) for record in caplog.records
        # the test client's own request lines are not the server's
        if not (record.name == "httpx" and "localhost:8787" in record.getMessage()))


def attach(client, name, content):
    return client.post("/api/upload", files={"file": (name, content, "text/plain")}).json()


def test_a_chat_leaves_no_trace_of_what_was_said(client, ollama, caplog):
    caplog.set_level(logging.DEBUG)
    file = attach(client, f"{CANARY}.txt", f"{CANARY} in the file".encode())
    chat = new_chat(client, title=f"{CANARY} title")
    question = {"role": "user", "content": f"{CANARY} in the question", "attachments": [file]}
    events = sse_events(client.post("/api/chat", json={
        "model": "m1", "system": f"{CANARY} system prompt", "conversation_id": chat,
        "messages": [question],
    }).text)
    client.post("/api/chat/persist", json={"conversation_id": chat, "content": f"{CANARY} reply"})
    client.get(f"/api/search?q={CANARY}")

    assert events[-1]["done"]
    assert CANARY in json.dumps(ollama.requests[-1])  # it did reach the model
    assert "/api/search" in logged(caplog)
    assert CANARY not in logged(caplog)


def test_a_failing_route_is_logged_by_place_not_by_message(client, monkeypatch, caplog):
    from app.models import conversation

    def boom(*_):
        raise RuntimeError(f"{CANARY} in the error")

    monkeypatch.setattr(conversation, "get", boom)
    caplog.set_level(logging.DEBUG)
    response = client.get("/api/conversations/abc")

    assert response.status_code == 500
    request_id = response.headers["x-request-id"]
    assert request_id in response.json()["detail"]
    assert CANARY not in response.text
    assert response.headers["x-content-type-options"] == "nosniff"
    text = logged(caplog)
    assert "RuntimeError" in text and "in boom" in text  # type and traceback
    assert "GET /api/conversations/{conv_id} -> 500" in text
    assert CANARY not in text


def test_a_failing_reply_is_logged_by_place_not_by_message(client, monkeypatch, caplog):
    from app.controllers import chat

    async def boom(*_):
        try:
            raise KeyError(f"{CANARY} cause")
        except KeyError as e:
            raise ValueError(f"{CANARY} in the error") from e

    monkeypatch.setattr(chat, "_ollama_body", boom)
    caplog.set_level(logging.DEBUG)
    response = client.post("/api/chat", json={"model": "m1", "messages": [{"role": "user", "content": "hi"}]})

    last = sse_events(response.text)[-1]
    assert last["code"] == "internal"
    assert response.headers["x-request-id"] in last["error"]
    text = logged(caplog)
    assert "ValueError" in text and "KeyError" in text and "in boom" in text
    assert "error=internal" in text
    assert CANARY not in text


def test_an_error_from_the_model_is_logged_without_its_text(client, ollama, caplog):
    ollama.chat_status = 404
    ollama.chat_lines = [{"error": f"{CANARY} not found"}]
    caplog.set_level(logging.DEBUG)
    response = client.post("/api/chat", json={"model": "m1", "messages": [{"role": "user", "content": "hi"}]})

    assert CANARY in sse_events(response.text)[-1]["error"]  # the person still sees it
    assert "error=model_error status=404" in logged(caplog)
    assert CANARY not in logged(caplog)


def test_the_chat_log_line(client, ollama, caplog):
    ollama.chat_lines = [{"message": {"content": "ok"}},
                         {"done": True, "done_reason": "stop", "prompt_eval_count": 12, "eval_count": 3}]
    file = attach(client, "notes.txt", b"12345")
    caplog.set_level(logging.INFO)
    client.post("/api/chat", json={"model": "m1", "messages": [
        {"role": "user", "content": "hi", "attachments": [file]}]})

    line = next(r.getMessage() for r in caplog.records if r.getMessage().startswith("chat "))
    assert re.fullmatch(r"chat model='m1' messages=1 attachments=1 attachment_bytes=5 finish=stop "
                        r"prompt_tokens=12 reply_tokens=3 in \d+\.\d\ds", line), line


def test_every_request_has_an_id_and_one_line(client, caplog):
    caplog.set_level(logging.INFO)
    first = client.get("/api/health").headers["x-request-id"]
    second = client.get("/api/health").headers["x-request-id"]
    assert first != second
    lines = [r for r in caplog.records if r.getMessage().startswith("GET /api/health -> 200 in ")]
    assert [r.request_id for r in lines] == [first, second]


def test_refused_requests_are_logged(client, caplog):
    caplog.set_level(logging.INFO)
    response = client.get("/api/health", headers={"host": "elsewhere.example"})
    assert response.status_code == 403 and response.headers["x-request-id"]
    assert "GET (no route) -> 403" in logged(caplog)


def test_the_level_is_a_setting(monkeypatch, request, caplog):
    monkeypatch.setenv("ASTHRA_LOG_LEVEL", "warning")
    client = request.getfixturevalue("client")
    caplog.set_level(logging.DEBUG)
    client.get("/api/health")
    assert "/api/health" not in "\n".join(r.getMessage() for r in caplog.records if r.name == "asthra")


def test_the_server_does_not_write_full_addresses(client, no_real_server):
    from app import main

    main.run()
    assert no_real_server[-1]["access_log"] is False  # its lines would include what was searched for
