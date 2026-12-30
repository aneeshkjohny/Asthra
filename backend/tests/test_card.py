"""Replies and other programs use the graphics card in turn, and find it free."""
import asyncio
import threading

import pytest
from conftest import send, texts, until

WAITING = "Waiting for another reply or test to finish…"


def loaded(*names):
    return [{"name": name, "size": 10, "size_vram": 10} for name in names]


@pytest.fixture()
def program(client, ollama, background):
    """program() is another program that needs the card, inside the app. It works until `go_on`."""
    from app import providers
    from app.services import card

    class Program:
        def __init__(self, fails=False):
            self.said, self.found = [], None  # the models that were loaded when it began
            self.began, self.on = threading.Event(), threading.Event()
            self.fails = fails
            self.ended = background(client.portal.call, self.work)

        async def work(self):
            self.task = asyncio.current_task()
            async with card.alone(providers.current(), self.said.append):
                self.found = [m["name"] for m in ollama.loaded]
                self.began.set()
                while not self.on.is_set():
                    await asyncio.sleep(0.01)
                if self.fails:
                    raise RuntimeError("It broke")

        def go_on(self):
            self.on.set()
            return self.ended.result(10)

    programs = []

    def start(**options):
        programs.append(Program(**options))
        return programs[-1]

    yield start
    for started in programs:
        started.on.set()


def test_a_program_waits_for_the_reply_and_finds_the_card_free(client, ollama, slow, background, program):
    ollama.loaded = loaded("m1:latest")
    reply = background(send, client)
    assert slow.waiting.wait(10)
    other = program()
    assert not other.began.wait(0.3) and ollama.unloads == [], "the model is still writing"
    slow.go_on()
    assert reply.result(10)[-1]["type"] == "done" and other.began.wait(10)
    assert ollama.unloads == ["m1:latest"] and other.found == [], "it began before the model was gone"
    assert texts(other.said, "status") == [WAITING]


def test_a_reply_waits_for_the_program(client, ollama, background, program):
    other = program()
    assert other.began.wait(10) and other.said == []
    reply = background(send, client)
    with pytest.raises(TimeoutError):
        reply.result(0.3)
    assert ollama.requests == []
    other.go_on()
    assert texts(reply.result(10), "status") == [WAITING, "Waiting for the model…"]


def test_only_what_asthra_used_leaves_the_card(client, ollama, program):
    """Other programs can use the same Ollama."""
    ollama.models.append({"name": "m2:latest", "capabilities": ["completion"]})
    ollama.loaded = loaded("m1:latest", "m2:latest", "somebody-else:7b")
    send(client, model="m2")
    other = program()
    assert other.began.wait(10) and other.found == ["m1:latest", "somebody-else:7b"]
    assert ollama.unloads == ["m2:latest"]


def test_the_model_that_reads_scanned_pages_leaves_too(client, ollama, program):
    from app import config, model_names, providers

    ollama.loaded = loaded(model_names.full(config.OCR_MODEL))
    client.portal.call(providers.current().ocr, "a picture")
    other = program()
    assert other.began.wait(10) and other.found == []


@pytest.mark.parametrize("ollama_is_here", [True, False])
def test_two_programs_take_turns(program, monkeypatch, ollama_is_here):
    from app import model_server

    monkeypatch.setattr(model_server, "on_this_computer", lambda address: ollama_is_here)
    first = program()
    assert first.began.wait(10)
    second = program()
    assert not second.began.wait(0.3)
    first.go_on()
    assert second.began.wait(10) and texts(second.said, "status") == [WAITING]


def test_a_program_waits_for_all_replies(monkeypatch, request, ollama, slow, background):
    monkeypatch.setenv("ASTHRA_MAX_GENERATIONS", "2")
    client, program = request.getfixturevalue("client"), request.getfixturevalue("program")
    replies = [background(send, client, content=text) for text in ("one", "two")]
    until(lambda: len(ollama.requests) == 2)
    other = program()
    assert not other.began.wait(0.3)
    slow.go_on()
    assert all(reply.result(10)[-1]["type"] == "done" for reply in replies) and other.began.wait(10)
    late = [background(send, client) for _ in range(2)]
    with pytest.raises(TimeoutError):
        late[0].result(0.3)
    assert len(ollama.requests) == 2, "it has the card alone"
    other.go_on()
    assert all(reply.result(10)[-1]["type"] == "done" for reply in late)


@pytest.mark.parametrize("how", ["fails", "is stopped", "is stopped while it waits"])
def test_a_program_that_ends_early_gives_the_card_back(monkeypatch, request, ollama, slow, background, how):
    monkeypatch.setenv("ASTHRA_MAX_GENERATIONS", "2")  # so that it can have one place and wait for the other
    client, program = request.getfixturevalue("client"), request.getfixturevalue("program")
    waits = how == "is stopped while it waits"
    reply = background(send, client) if waits else None
    if waits:
        assert slow.waiting.wait(10)
    other = program(fails=how == "fails")
    assert other.began.wait(0.3 if waits else 10) != waits
    if how == "fails":
        with pytest.raises(RuntimeError):
            other.go_on()
    else:
        client.portal.call(lambda: other.task.cancel())
        assert other.ended.exception(10)
    slow.go_on()
    assert reply is None or reply.result(10)[-1]["type"] == "done"
    both = [background(send, client) for _ in range(2)]
    assert all(texts(r.result(10), "status") == ["Waiting for the model…"] for r in both)


def test_ollama_on_another_computer_is_left_alone(client, ollama, slow, background, program, monkeypatch):
    from app import model_server

    ollama.loaded = loaded("m1:latest")
    monkeypatch.setattr(model_server, "on_this_computer", lambda address: False)
    reply = background(send, client)
    assert slow.waiting.wait(10)
    other = program()
    assert other.began.wait(10) and other.said == [] and ollama.unloads == []
    slow.go_on()
    assert reply.result(10)[-1]["type"] == "done"


@pytest.mark.parametrize("trouble", ["no answer", "in use elsewhere"])
def test_it_goes_on_if_the_card_cannot_be_freed(client, ollama, program, monkeypatch, caplog, trouble):
    from app.providers import ollama as provider

    monkeypatch.setattr(provider, "_UNLOAD_SECONDS", 0.3)
    ollama.loaded = loaded("m1:latest")
    send(client)
    if trouble == "no answer":
        ollama.redirect_to = "http://127.0.0.1:1"
    else:
        ollama.in_use = ["m1:latest"]
    other = program()
    assert other.began.wait(10)
    assert "may still be in the graphics memory" in caplog.text


def test_a_program_that_starts_first_does_not_ask_ollama(client, ollama, program, caplog):
    """Nothing was used, so nothing has to leave. Ollama need not even run."""
    ollama.redirect_to = "http://127.0.0.1:1"
    other = program()
    assert other.began.wait(10)
    assert "graphics memory" not in caplog.text
