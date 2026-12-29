from conftest import send


def test_error_line_from_ollama_is_reported(client, ollama):
    ollama.chat_lines = [{"message": {"content": "par"}}, {"error": "out of memory"}]
    events = send(client)
    assert events[-1] == {"type": "error", "text": "out of memory", "code": "model_error"}
    assert "done" not in [e["type"] for e in events]


def test_truncated_stream_is_not_success(client, ollama):
    ollama.chat_lines = [{"message": {"content": "par"}}]  # no final "done" line
    events = send(client)
    assert events[-1]["code"] == "interrupted"


def test_ollama_down_gives_an_error_event(client, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "OLLAMA_URL", "http://127.0.0.1:9")
    assert send(client)[-1]["code"] == "runtime_unavailable"


def test_done_says_why_the_reply_ended(client, ollama):
    ollama.chat_lines = [{"message": {"content": "a"}}, {"done": True, "done_reason": "length"}]
    assert send(client)[-1]["reason"] == "length"


def test_endless_tool_requests_are_reported(client, ollama):
    call = {"function": {"name": "now", "arguments": {}}}
    ollama.chat_lines = [{"message": {"tool_calls": [call]}}, {"done": True}]
    assert send(client, tools=True)[-1]["reason"] == "tool_limit"


def test_a_model_that_cannot_see_says_so_in_plain_words(client, ollama):
    said = "Multimodal data provided, but model does not support multimodal requests."
    ollama.chat_status, ollama.chat_lines = 400, [{"error": said}]
    last = send(client)[-1]
    assert last["text"].startswith("This model cannot see pictures")
    assert (last["code"], last["status"]) == ("model_error", 400)
