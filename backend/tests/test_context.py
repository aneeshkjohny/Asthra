"""A request fits into the model's context window, and what is left out is said."""
import pytest
from conftest import new_chat
from conftest import send as send_turn

MODEL = "llama3.2:3b"


@pytest.fixture()
def small(client, monkeypatch):
    """A window of 2,048 tokens: 1,792 for the prompt, or about 5,300 letters."""
    from app import config

    monkeypatch.setattr(config, "CONTEXT_WINDOW", 2048)


def send(client, messages, system="", **fields):
    """Send the last message in a new chat that has the others already."""
    from app.models import message

    chat = new_chat(client, model=MODEL, settings={"system": system}, **fields)
    *history, latest = messages
    for m in history:
        message.add(chat, m["role"], m["content"], m.get("attachments"))
    events = send_turn(client, chat, latest["content"], attachments=latest.get("attachments", []))
    assert events[-1].get("done"), events
    return [e["warning"] for e in events if "warning" in e]


def turns(*texts):
    return [{"role": ("user", "assistant")[i % 2], "content": text} for i, text in enumerate(texts)]


def sent(ollama):
    return ollama.requests[-1]["messages"]


def attach(client, name, size):
    return client.post("/api/upload", files={"file": (name, b"x" * size, "text/plain")}).json()


def test_the_window_is_sent_with_every_request(client, ollama, monkeypatch):
    from app import config, manifest

    assert send(client, turns("hi")) == []
    assert ollama.requests[-1]["options"]["num_ctx"] == manifest.context(MODEL)
    monkeypatch.setattr(config, "CONTEXT_WINDOW", 5000)
    send(client, turns("hi"))
    assert ollama.requests[-1]["options"]["num_ctx"] == 5000


def test_never_more_than_the_model_was_made_for(client, ollama):
    ollama.context_length = 2048
    send(client, turns("hi"))
    assert ollama.requests[-1]["options"]["num_ctx"] == 2048


def test_the_oldest_messages_go_first(client, ollama, small):
    history = turns(*[f"{i} " + "x" * 1500 for i in range(6)], "the question")
    [warning] = send(client, history, system="Be brief.")
    kept = sent(ollama)
    assert kept[0] == {"role": "system", "content": "Be brief."}
    assert [m["content"].split()[0] for m in kept[1:]] == ["4", "5", "the"]  # starts with a question
    assert "first 4 messages" in warning


def test_everything_is_sent_when_it_fits(client, ollama, small):
    history = turns("a", "b", "c")
    assert send(client, history) == [] and sent(ollama) == history


def test_a_long_file_is_cut_but_the_question_is_not(client, ollama, small):
    file = attach(client, "long.txt", 15_000)
    question = {"role": "user", "content": "What is this?", "attachments": [file]}
    [warning] = send(client, [question])
    [message] = sent(ollama)
    assert message["content"].startswith("What is this?\n\nAttached file contents:")
    assert 4000 < len(message["content"]) < 5400 and "long.txt" in warning


def test_a_file_from_earlier_in_the_chat_is_cut_rather_than_dropped(client, ollama, small):
    first = {"role": "user", "content": "Read this.", "attachments": [attach(client, "long.txt", 15_000)]}
    [warning] = send(client, [first, *turns("x", "ok", "And the end?")[1:]])
    assert [m["role"] for m in sent(ollama)] == ["user", "assistant", "user"]
    assert "long.txt" in warning


def test_a_question_that_is_too_long_is_sent_whole_with_a_warning(client, ollama, small):
    [warning] = send(client, turns("a", "b", "y" * 9000))
    assert [m["content"] for m in sent(ollama)] == ["y" * 9000] and "longer than" in warning


def test_project_documents_get_what_is_left(client, ollama, small):
    project = client.post("/api/projects", json={"name": "p"}).json()["id"]
    client.post(f"/api/projects/{project}/files", files={"file": ("doc.txt", b"d" * 9000, "text/plain")})
    [warning] = send(client, turns("q" * 1500, "a" * 1500, "now"), project_id=project)
    documents = sent(ollama)[-2]["content"]
    assert [m["role"] for m in sent(ollama)] == ["user", "assistant", "user", "user"]
    assert 1000 < documents.count("d") < 2400 and "doc.txt was cut short" in warning


def test_letters_that_need_more_tokens_count_for_more(client, ollama, small):
    history = turns("語" * 1500, "b", "c")  # 1,500 characters, and about as many tokens
    assert send(client, history) == []
    history = turns("語" * 2000, "b", "c")
    [warning] = send(client, history)
    assert "first 2 messages" in warning
