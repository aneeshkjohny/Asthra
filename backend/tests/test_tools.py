from conftest import new_chat, sse_events


def _asks_for_python(marker):
    code = f"open({str(marker)!r}, 'w').write('ran')"

    def lines(body):
        if any(m["role"] == "tool" for m in body["messages"]):
            return [{"message": {"content": "ok"}}, {"done": True}]
        call = {"function": {"name": "python", "arguments": {"code": code}}}
        return [{"message": {"content": "", "tool_calls": [call]}}, {"done": True}]

    return lines


def _send(client, tools):
    return client.post("/api/chat", json={
        "model": "m1", "tools": tools, "conversation_id": new_chat(client),
        "messages": [{"role": "user", "content": "go"}]})


def test_python_is_not_offered_and_not_run_by_default(client, ollama, dirs):
    marker = dirs["root"] / "marker"
    ollama.chat_lines = _asks_for_python(marker)
    _send(client, tools=True)
    offered = [t["function"]["name"] for t in ollama.requests[0]["tools"]]
    assert "python" not in offered
    assert not marker.exists()


def test_no_tool_runs_when_the_request_did_not_ask_for_tools(client, ollama, dirs):
    marker = dirs["root"] / "marker"
    ollama.chat_lines = _asks_for_python(marker)
    events = sse_events(_send(client, tools=False).text)
    assert not any("tool" in e for e in events)
    assert not marker.exists()


def test_python_runs_only_with_explicit_opt_in(client, ollama, dirs, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "ENABLE_PYTHON_TOOL", True)
    marker = dirs["root"] / "marker"
    ollama.chat_lines = _asks_for_python(marker)
    _send(client, tools=True)
    assert marker.read_text() == "ran"
