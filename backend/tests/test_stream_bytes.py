"""What the browser receives, to the byte, for each way a reply can go."""
import json

import pytest

START = 'data: {"progress": "Waiting for the model\\u2026"}\n\n'
STATS = '"stats": {"duration_s": 2.0, "eval_count": 3, "eval_duration_s": 1.0, "prompt_eval_count": 7}'
NO_STATS = '"stats": {"duration_s": 0.0, "eval_count": 0, "eval_duration_s": 0, "prompt_eval_count": 0}'
DONE = {"done": True, "done_reason": "stop", "total_duration": 2_000_000_000, "eval_count": 3,
        "eval_duration": 1_000_000_000, "prompt_eval_count": 7}


def send(client, **options):
    body = {"model": "m1", "messages": [{"role": "user", "content": "hi"}], **options}
    return client.post("/api/chat", json=body).text


def test_a_plain_reply(client, ollama):
    ollama.chat_lines = [{"message": {"content": "Hel"}}, {"message": {"content": "lo"}}, DONE]
    assert send(client) == START + (
        'data: {"content": "Hel"}\n\ndata: {"content": "lo"}\n\n'
        f'data: {{"done": true, "finish_reason": "stop", {STATS}}}\n\n')


def test_a_reply_with_thinking(client, ollama):
    ollama.chat_lines = [{"message": {"thinking": "Hm."}},
                         {"message": {"content": "Hi", "thinking": "!"}}, DONE]
    assert send(client, think=True) == START + (
        'data: {"thinking": "Hm."}\n\ndata: {"content": "Hi", "thinking": "!"}\n\n'
        f'data: {{"done": true, "finish_reason": "stop", {STATS}}}\n\n')


def test_a_reply_that_uses_a_tool(client, ollama):
    def lines(body):
        if body["messages"][-1]["role"] == "tool":
            assert body["messages"][-1] == {"role": "tool", "name": "calculator", "content": "42"}
            return [{"message": {"content": "42"}}, {"done": True, "done_reason": "stop"}]
        start = {"function": {"index": 0, "name": "calculator", "arguments": '{"expression": '}}
        return [{"message": {"tool_calls": [start]}},
                {"message": {"tool_calls": [{"function": {"index": 0, "arguments": '"6*7"}'}}]}}, DONE]

    ollama.chat_lines = lines
    assert send(client, tools=True) == START + (
        'data: {"tool": {"name": "calculator", "args": {"expression": "6*7"}, "result": "42"}}\n\n'
        'data: {"content": "42"}\n\n'
        f'data: {{"done": true, "finish_reason": "stop", {STATS}}}\n\n')


def test_an_error_from_the_model(client, ollama):
    ollama.chat_status, ollama.chat_lines = 404, [{"error": "model 'm1' not found"}]
    event = {"error": '{"error": "model \'m1\' not found"}\n', "status": 404, "code": "model_error"}
    assert send(client) == START + f"data: {json.dumps(event)}\n\n"


@pytest.mark.parametrize("lines, event", [
    ([{"message": {"content": "par"}}, {"error": "out of memory"}],
     '{"error": "out of memory", "code": "model_error"}'),
    ([{"message": {"content": "par"}}],
     '{"error": "The model stopped before finishing its reply.", "code": "interrupted"}')])
def test_a_reply_that_breaks_off(client, ollama, lines, event):
    ollama.chat_lines = lines
    assert send(client) == START + f'data: {{"content": "par"}}\n\ndata: {event}\n\n'


def test_no_server(client, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "OLLAMA_URL", "http://127.0.0.1:9")
    assert send(client) == START + (
        'data: {"error": "Lost the connection to Ollama at http://127.0.0.1:9. Is it running?", '
        '"code": "runtime_unavailable"}\n\n')


def test_an_empty_reply(client, ollama):
    ollama.chat_lines = [{"done": True}]
    assert send(client) == START + f'data: {{"done": true, "finish_reason": "stop", {NO_STATS}}}\n\n'
