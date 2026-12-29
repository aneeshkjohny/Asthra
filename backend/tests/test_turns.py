"""The server saves both sides of a chat, however the reply ends."""
import asyncio
import base64
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from conftest import add_history, new_chat, post_turn, running_app, saved, send, texts

INTERRUPTED = "*(Reply interrupted.)*"


@pytest.fixture()
def slow(ollama):
    """The model says "first" and then waits until the test calls `go_on`, or ends."""
    class Slow:
        waiting, on = threading.Event(), threading.Event()
        go_on = on.set

    ollama.chat_lines = [{"message": {"content": "first"}}, Slow.waiting.set, lambda: Slow.on.wait(20),
                         {"message": {"content": " second"}}, {"done": True, "done_reason": "stop"}]
    yield Slow
    Slow.on.set()


@pytest.fixture()
def background():
    with ThreadPoolExecutor() as pool:
        yield pool.submit


def leave_after(client, chat, text):
    """Ask, as a browser that goes away once it has received `text`."""
    body = json.dumps({"content": "question"}).encode()
    scope = {"type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"}, "http_version": "1.1",
             "method": "POST", "scheme": "http", "path": f"/api/conversations/{chat}/turns",
             "query_string": b"",
             "headers": [(b"host", b"localhost:8787"), (b"content-type", b"application/json")]}

    async def visit():
        requests = [{"type": "http.request", "body": body}]
        seen = asyncio.Event()

        async def receive():
            if requests:
                return requests.pop()
            await seen.wait()
            return {"type": "http.disconnect"}

        async def respond(message):
            if text.encode() in message.get("body", b""):
                seen.set()

        await client.app(scope, receive, respond)

    client.portal.call(visit)


def until(condition):
    end = time.monotonic() + 10
    while not condition():
        assert time.monotonic() < end, "it did not happen"
        time.sleep(0.02)


def wait_for_words(chat):
    """Until the app has received the first words of this chat's reply."""
    from app.services import turns

    until(lambda: turns.is_running(chat) and turns._running[chat].content)


@pytest.mark.parametrize("title, then", [
    ("New Chat", "What is due?"),
    ("New chat", "What is due?"),  # as the versions before wrote it
    ("Invoices", "Invoices"),
])
def test_a_chat_without_a_name_is_named_after_its_first_question(client, ollama, title, then):
    chat = new_chat(client, title=title)
    post_turn(client, chat, "What is due?")
    assert client.get(f"/api/conversations/{chat}").json()["title"] == then


def test_a_new_chat_and_a_new_project_have_a_title(client):
    assert client.post("/api/conversations", json={"model": "m1"}).json()["title"] == "New Chat"
    assert client.post("/api/projects", json={"name": " "}).json()["name"] == "Untitled Project"


def test_everything_about_a_reply_is_saved(client, ollama):
    call = {"function": {"name": "calculator", "arguments": {"expression": "6*7"}}}
    ollama.chat_lines = lambda body: (
        [{"message": {"thinking": "Hm.", "content": "It is "}}, {"message": {"content": "42"}},
         {"done": True}]
        if body["messages"][-1]["role"] == "tool" else [{"message": {"tool_calls": [call]}}, {"done": True}])
    chat = new_chat(client)
    send(client, chat, "what is 6*7?", tools=True)
    question, reply = client.get(f"/api/conversations/{chat}").json()["messages"]
    assert question["content"] == "what is 6*7?" and reply["role"] == "assistant"
    assert reply["content"] == "It is 42" and reply["thinking"] == "Hm."
    assert reply["tools"] == [{"name": "calculator", "args": {"expression": "6*7"}, "result": "42"}]


def test_the_server_uses_what_it_has_saved(client, ollama):
    chat = new_chat(client, settings={"system": "Be brief.", "temperature": 0.1, "max_tokens": 77})
    add_history(chat, "one", "two")
    send(client, chat, "three")
    request = ollama.requests[-1]
    assert [m["content"] for m in request["messages"]] == ["Be brief.", "one", "two", "three"]
    assert request["model"] == "m1" and request["options"]["temperature"] == 0.1
    assert request["options"]["num_predict"] == 77


def test_a_reply_is_saved_as_far_as_it_got_when_the_browser_goes_away(client, slow):
    chat = new_chat(client)
    leave_after(client, chat, "first")
    until(lambda: len(saved(client, chat)) == 2)
    assert saved(client, chat) == [("user", "question"), ("assistant", f"first\n\n{INTERRUPTED}")]


def test_a_reply_that_fails_is_marked(client, ollama):
    ollama.chat_lines = [{"message": {"content": "par"}}, {"error": "out of memory"}]
    chat = new_chat(client)
    send(client, chat)
    assert saved(client, chat)[-1] == ("assistant", f"par\n\n{INTERRUPTED}")


def test_an_empty_reply_is_not_saved(client, ollama):
    ollama.chat_lines = [{"done": True}]
    chat = new_chat(client)
    send(client, chat)
    assert saved(client, chat) == [("user", "hi")]


def test_stopping_keeps_what_was_written(client, slow, background):
    chat = new_chat(client)
    reply = background(send, client, chat)
    wait_for_words(chat)
    assert client.post(f"/api/conversations/{chat}/stop").json() == {"stopped": True}
    assert saved(client, chat)[-1] == ("assistant", "first\n\n*(Stopped.)*")  # by the time it answers
    assert reply.result(10)[-1] == {"type": "done", "reason": "stopped"}
    assert client.post(f"/api/conversations/{chat}/stop").json() == {"stopped": False}


def test_stopping_before_the_first_word_keeps_the_old_reply(client, ollama, background):
    waiting, on = threading.Event(), threading.Event()
    ollama.chat_lines = [waiting.set, lambda: on.wait(20), {"done": True}]
    chat = new_chat(client)
    add_history(chat, "question", "old answer")
    reply = background(send, client, chat, "", regenerate=True)
    assert waiting.wait(10)
    client.post(f"/api/conversations/{chat}/stop")
    on.set()
    assert reply.result(10)[-1]["reason"] == "stopped"
    assert saved(client, chat) == [("user", "question"), ("assistant", "old answer")]


def test_one_reply_at_a_time_in_a_chat(client, slow, background):
    chat = new_chat(client)
    first = background(send, client, chat, "one")
    wait_for_words(chat)
    refused = post_turn(client, chat, "two")
    assert refused.status_code == 409 and "still getting a reply" in refused.json()["detail"]
    question = client.get(f"/api/conversations/{chat}").json()["messages"][0]
    assert client.delete(f"/api/conversations/{chat}/messages/{question['id']}").status_code == 409
    slow.go_on()
    first.result(10)
    assert send(client, chat, "two")[-1]["type"] == "done"
    assert saved(client, chat) == [("user", "one"), ("assistant", "first second"),
                                   ("user", "two"), ("assistant", "first second")]


@pytest.mark.parametrize("everything", [False, True])
def test_deleting_a_chat_ends_its_reply(client, slow, background, everything):
    from app import database

    chat = new_chat(client)
    reply = background(send, client, chat)
    wait_for_words(chat)
    path, body = ("/api/data", {"confirm": "DELETE"}) if everything else (f"/api/conversations/{chat}", None)
    assert client.request("DELETE", path, json=body).is_success
    assert reply.result(10)[-1]["type"] == "done"
    assert database.get_all("SELECT * FROM messages") == []


def test_a_reply_is_saved_when_the_server_stops(dirs, slow, background):
    with running_app() as client:
        chat = new_chat(client)
        reply = background(post_turn, client, chat)
        wait_for_words(chat)
    reply.exception(10)  # it may end in an error of the test client, which closed in the middle of it
    with running_app() as client:
        assert saved(client, chat)[-1] == ("assistant", f"first\n\n{INTERRUPTED}")


WAITING = "Waiting for another reply to finish…"


def test_replies_are_written_one_after_the_other(client, ollama, slow, background):
    first = background(send, client, content="one")
    assert slow.waiting.wait(10)
    second = background(send, client, content="two")
    with pytest.raises(TimeoutError):
        second.result(0.3)
    assert len(ollama.requests) == 1  # the model has not been asked yet
    slow.go_on()
    assert WAITING not in texts(first.result(10), "status")
    assert texts(second.result(10), "status") == [WAITING, "Waiting for the model…"]
    assert [r["messages"][-1]["content"] for r in ollama.requests] == ["one", "two"]


@pytest.mark.parametrize("how", ["stopped", "gone"])
def test_a_reply_that_ends_early_makes_room_for_the_next(client, slow, background, how):
    chat = new_chat(client)
    if how == "gone":
        leave_after(client, chat, "first")
    else:
        reply = background(send, client, chat)
        wait_for_words(chat)
        waiting = new_chat(client)
        queued = background(send, client, waiting)
        until(lambda: saved(client, waiting))
        client.post(f"/api/conversations/{waiting}/stop")  # one that waits can be stopped too
        assert queued.result(10)[-1]["reason"] == "stopped" and saved(client, waiting) == [("user", "hi")]
        client.post(f"/api/conversations/{chat}/stop")
        reply.result(10)
    slow.go_on()
    assert send(client)[-1]["type"] == "done"


def test_more_at_once_is_a_setting(monkeypatch, request, slow, background):
    monkeypatch.setenv("ASTHRA_MAX_GENERATIONS", "2")
    client = request.getfixturevalue("client")
    replies = [background(send, client) for _ in range(2)]
    until(lambda: len(request.getfixturevalue("ollama").requests) == 2)
    slow.go_on()
    assert all(WAITING not in texts(r.result(10), "status") for r in replies)


PNG = b"\x89PNG\r\n\x1a\n a picture"


@pytest.mark.parametrize("sees", [True, False])
def test_pictures_stay_in_the_conversation(client, ollama, sees):
    ollama.models[0]["capabilities"] = ["completion", "vision"] if sees else ["completion"]
    picture = client.post("/api/upload", files={"file": ("cat.png", PNG, "image/png")}).json()
    assert "b64" not in picture
    chat = new_chat(client)
    send(client, chat, "what is this?", attachments=[picture])
    [sent] = ollama.requests[-1]["messages"]
    assert sent["images"] == [base64.b64encode(PNG).decode()]  # the model says so itself if it cannot see
    send(client, chat, "and what colour is it?")
    assert [bool(m.get("images")) for m in ollama.requests[-1]["messages"]] == [sees, False, False]
