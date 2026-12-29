"""A test in the playground: one input for one model, without anything from the chats."""
import threading
import time

import pytest
from conftest import add_history, new_chat, send, sse_events, texts, visit_until

RUNS = "/api/playground/runs"
PAGE = "```html\n<!doctype html><title>Tips</title>\n```"


def post_run(client, **changes):
    return client.post(RUNS, json={"task": "make", "model": "m1", "text": "a tip calculator", **changes})


def run(client, **changes):
    """Run a test and give the events of its result."""
    response = post_run(client, **changes)
    assert response.status_code == 200, response.text
    return sse_events(response.text)


def test_the_model_gets_the_instructions_and_the_input_and_nothing_else(client, ollama):
    add_history(new_chat(client, settings={"system": "Talk like a pirate"}), "old question", "old answer")
    ollama.chat_lines = [{"message": {"content": PAGE}},
                         {"done": True, "done_reason": "stop", "total_duration": 2_000_000_000,
                          "eval_count": 30, "eval_duration": 1_000_000_000}]
    events = run(client)
    assert "".join(texts(events, "delta")) == PAGE
    assert events[0]["protocol"] == 1
    assert [e["type"] for e in events].count("done") == 1 and events[-1]["reason"] == "stop"
    assert (events[-1]["stats"]["duration_s"], events[-1]["stats"]["eval_count"]) == (2.0, 30)

    [asked] = ollama.requests
    instructions, question = asked["messages"]
    assert (instructions["role"], question) == ("system", {"role": "user", "content": "a tip calculator"})
    assert "```html" in instructions["content"] and "pirate" not in instructions["content"]
    assert (asked["model"], asked["options"]["temperature"], asked["truncate"]) == ("m1", 0.2, False)
    assert "tools" not in asked


def test_the_temperature_can_be_set(client, ollama):
    run(client, temperature=1.1)
    assert ollama.requests[0]["options"]["temperature"] == 1.1


@pytest.mark.parametrize("wrong", [
    {"task": "dance"}, {"model": ""}, {"text": " \n"}, {"text": "x" * 200_001}, {"temperature": 3},
    {"attachments": []}])
def test_a_wrong_request_is_refused(client, ollama, wrong):
    assert post_run(client, **wrong).status_code == 422
    assert ollama.requests == []


def test_a_cloud_model_is_refused(client, ollama):
    response = post_run(client, model="big:cloud")
    assert (response.status_code, ollama.requests) == (400, [])


def test_what_goes_wrong_is_one_error_event(client, ollama, monkeypatch):
    from app import config

    ollama.chat_lines = [{"message": {"content": "par"}}, {"error": "out of memory"}]
    assert run(client)[-1] == {"type": "error", "text": "out of memory", "code": "model_error"}
    monkeypatch.setattr(config, "OLLAMA_URL", "http://127.0.0.1:9")
    assert run(client)[-1]["code"] == "runtime_unavailable"


def test_an_input_that_is_too_long_says_so(client, ollama):
    ollama.count = len
    last = run(client, text="word " * 20_000)[-1]
    assert (last["type"], last["code"]) == ("error", "too_long")
    assert "longer than m1 can read at once" in last["text"]


def test_a_failure_of_our_own_is_reported_without_the_input(client, monkeypatch, caplog):
    from app.services import playground

    def broken(*_):
        raise RuntimeError(typed)  # as a library might quote it

    typed = "a tip calculator"

    monkeypatch.setattr(playground.context, "window", broken)
    last = run(client)[-1]
    assert (last["type"], last["code"]) == ("error", "internal") and "request ID" in last["text"]
    assert "tip calculator" not in caplog.text


def test_a_model_that_goes_round_in_circles_is_stopped(client, ollama):
    ollama.chat_lines = [{"message": {"content": "Round and round it goes. "}}] * 2000 + [{"done": True}]
    assert run(client)[-1]["reason"] == "repetition"


def test_a_sign_of_life_is_sent_while_nothing_happens(client, slow, background, monkeypatch):
    from app.services import turns

    monkeypatch.setattr(turns, "HEARTBEAT_SECONDS", 0.05)
    response = background(post_run, client)
    assert slow.waiting.wait(10)
    time.sleep(0.3)
    slow.go_on()
    assert ": waiting" in response.result(10).text


def test_a_test_and_a_chat_wait_for_each_other(client, ollama, slow, background):
    chat = background(send, client, content="a chat")
    assert slow.waiting.wait(10)
    test = background(run, client)
    with pytest.raises(TimeoutError):
        test.result(0.3)
    assert len(ollama.requests) == 1
    slow.go_on()
    assert chat.result(10)[-1]["type"] == "done"
    assert texts(test.result(10), "status")[0] == "Waiting for another reply to finish…"


def test_leaving_ends_the_test_and_makes_room_for_the_next(client, ollama, slow):
    hung_up = threading.Event()
    ollama.chat_lines = [{"message": {"content": "first"}},
                         *([{"message": {"content": ""}}, lambda: hung_up.wait(0.02)] * 500), {"done": True}]
    visit_until(client, RUNS, {"task": "make", "model": "m1", "text": "x"}, "first")
    ollama.chat_lines = [{"message": {"content": "next"}}, {"done": True}]
    assert texts(run(client), "status") == ["Waiting for the model…"]  # and not for the one that was left
