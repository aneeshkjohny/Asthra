"""What the browser receives, to the byte, for each way a reply can go. docs/reply-stream.md describes it."""
import json
import pathlib
import re
import time

import pytest
from conftest import post_turn

START = 'data: {"type": "status", "text": "Waiting for the model\\u2026", "protocol": 1}\n\n'
STATS = '"stats": {"duration_s": 2.0, "eval_count": 3, "eval_duration_s": 1.0, "prompt_eval_count": 7}'
NO_STATS = '"stats": {"duration_s": 0.0, "eval_count": 0, "eval_duration_s": 0, "prompt_eval_count": 0}'
DONE = {"done": True, "done_reason": "stop", "total_duration": 2_000_000_000, "eval_count": 3,
        "eval_duration": 1_000_000_000, "prompt_eval_count": 7}


def send(client, **options):
    return post_turn(client, **options).text


def test_a_plain_reply(client, ollama):
    ollama.chat_lines = [{"message": {"content": "Hel"}}, {"message": {"content": "lo"}}, DONE]
    assert send(client) == START + (
        'data: {"type": "delta", "text": "Hel"}\n\ndata: {"type": "delta", "text": "lo"}\n\n'
        f'data: {{"type": "done", "reason": "stop", {STATS}}}\n\n')


def test_a_reply_with_thinking(client, ollama):
    ollama.chat_lines = [{"message": {"thinking": "Hm."}},
                         {"message": {"content": "Hi", "thinking": "!"}}, DONE]
    assert send(client, think=True) == START + (
        'data: {"type": "thinking", "text": "Hm."}\n\n'
        'data: {"type": "thinking", "text": "!"}\n\ndata: {"type": "delta", "text": "Hi"}\n\n'
        f'data: {{"type": "done", "reason": "stop", {STATS}}}\n\n')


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
        'data: {"type": "tool", "name": "calculator", "args": {"expression": "6*7"}, "result": "42"}\n\n'
        'data: {"type": "delta", "text": "42"}\n\n'
        f'data: {{"type": "done", "reason": "stop", {STATS}}}\n\n')


def test_an_error_from_the_model(client, ollama):
    ollama.chat_status, ollama.chat_lines = 404, [{"error": "model 'm1' not found"}]
    event = {"type": "error", "text": '{"error": "model \'m1\' not found"}\n', "code": "model_error",
             "status": 404}
    assert send(client) == START + f"data: {json.dumps(event)}\n\n"


@pytest.mark.parametrize("lines, event", [
    ([{"message": {"content": "par"}}, {"error": "out of memory"}],
     '{"type": "error", "text": "out of memory", "code": "model_error"}'),
    ([{"message": {"content": "par"}}],
     '{"type": "error", "text": "The model stopped before finishing its reply.", "code": "interrupted"}')])
def test_a_reply_that_breaks_off(client, ollama, lines, event):
    ollama.chat_lines = lines
    assert send(client) == START + f'data: {{"type": "delta", "text": "par"}}\n\ndata: {event}\n\n'


def test_no_server(client, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "OLLAMA_URL", "http://127.0.0.1:9")
    assert send(client) == START + (
        'data: {"type": "error", '
        '"text": "Lost the connection to Ollama at http://127.0.0.1:9. Is it running?", '
        '"code": "runtime_unavailable"}\n\n')


def test_an_empty_reply(client, ollama):
    ollama.chat_lines = [{"done": True}]
    assert send(client) == START + f'data: {{"type": "done", "reason": "stop", {NO_STATS}}}\n\n'


def test_a_long_wait_is_not_silent(client, ollama, monkeypatch):
    from app.services import turns

    monkeypatch.setattr(turns, "HEARTBEAT_SECONDS", 0.05)
    ollama.chat_lines = [lambda: time.sleep(0.4), {"message": {"content": "Hi"}}, DONE]
    before, after = send(client).split(START)[1].split('data: {"type": "delta"', 1)
    assert before.startswith(": waiting\n\n: waiting\n\n") and not before.replace(": waiting\n\n", "")
    assert after.count("data:") == 1  # and nothing is lost


def test_the_document_lists_every_event(client):
    """The names in docs/reply-stream.md are the ones the code uses."""
    root = pathlib.Path(__file__).resolve().parents[2]
    listed = set(re.findall(r"^\| `(\w+)` \|", (root / "docs" / "reply-stream.md").read_text(), re.M))
    services = ("turns", "chat", "playground", "detection", "drawing", "transcription")
    code = "".join((root / "backend" / "app" / "services" / f"{name}.py").read_text() for name in services)
    assert listed == set(re.findall(r'"type": "(\w+)"', code))
