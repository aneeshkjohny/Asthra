from conftest import sse_events


def _send(client, tools=False):
    reply = client.post("/api/chat", json={
        "model": "m1", "tools": tools, "messages": [{"role": "user", "content": "hi"}]})
    return sse_events(reply.text)


def test_error_line_from_ollama_is_reported(client, ollama):
    ollama.chat_lines = [{"message": {"content": "par"}}, {"error": "out of memory"}]
    events = _send(client)
    assert events[-1] == {"error": "out of memory", "code": "model_error"}
    assert not any(e.get("done") for e in events)


def test_truncated_stream_is_not_success(client, ollama):
    ollama.chat_lines = [{"message": {"content": "par"}}]  # no final "done" line
    events = _send(client)
    assert events[-1]["code"] == "interrupted"


def test_ollama_down_gives_an_error_event(client, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "OLLAMA_URL", "http://127.0.0.1:9")
    assert _send(client)[-1]["code"] == "runtime_unavailable"


def test_done_says_why_the_reply_ended(client, ollama):
    ollama.chat_lines = [{"message": {"content": "a"}}, {"done": True, "done_reason": "length"}]
    assert _send(client)[-1]["finish_reason"] == "length"


def test_endless_tool_requests_are_reported(client, ollama):
    call = {"function": {"name": "now", "arguments": {}}}
    ollama.chat_lines = [{"message": {"tool_calls": [call]}}, {"done": True}]
    assert _send(client, tools=True)[-1]["finish_reason"] == "tool_limit"
