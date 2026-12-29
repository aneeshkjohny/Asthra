"""A request fits into the model's context window, and what is left out is said."""
import pytest
from conftest import new_chat, texts
from conftest import send as send_turn

MODEL = "llama3.2:3b"


@pytest.fixture()
def small(client, monkeypatch):
    """A window of 2,048 tokens: 1,792 for the prompt. An "x " or a "語" is about one."""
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
    assert events[-1]["type"] == "done", events
    return texts(events, "warning")


def turns(*texts):
    return [{"role": ("user", "assistant")[i % 2], "content": text} for i, text in enumerate(texts)]


def sent(ollama):
    return ollama.requests[-1]["messages"]


def attach(client, name, size):
    return client.post("/api/upload", files={"file": (name, b"x " * (size // 2), "text/plain")}).json()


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
    history = turns(*[f"{i} " + "x " * 500 for i in range(6)], "the question")
    [warning] = send(client, history, system="Be brief.")
    kept = sent(ollama)
    assert kept[0] == {"role": "system", "content": "Be brief."}
    assert [m["content"].split()[0] for m in kept[1:]] == ["4", "5", "the"]  # starts with a question
    assert "first 4 messages" in warning


def test_everything_is_sent_when_it_fits(client, ollama, small):
    history = turns("a", "b", "c")
    assert send(client, history) == [] and sent(ollama) == history


def test_a_file_that_is_long_for_this_window_is_given_in_parts(client, ollama, small):
    file = attach(client, "long.txt", 15_000)  # another window would have room for all of it
    assert send(client, [{"role": "user", "content": "What is this?", "attachments": [file]}]) == []
    [question] = sent(ollama)  # nothing in the rest of it matches
    assert question["content"].startswith("What is this?\n\nAttached file contents:\n\n[File: long.txt, only")
    assert 400 < question["content"].count("x ") < 1000


def test_a_file_from_earlier_in_the_chat_is_not_dropped(client, ollama, small):
    first = {"role": "user", "content": "Read this.", "attachments": [attach(client, "long.txt", 15_000)]}
    assert send(client, [first, *turns("x", "ok", "And the end?")[1:]]) == []
    assert [m["role"] for m in sent(ollama)] == ["user", "assistant", "user"]
    assert sent(ollama)[0]["content"].count("x ") > 400


def test_files_that_are_too_long_together_are_cut(client, ollama, small):
    files = [attach(client, name, 1700) for name in ("a.txt", "b.txt", "c.txt")]
    [warning] = send(client, [{"role": "user", "content": "What is this?", "attachments": files}])
    [message] = sent(ollama)
    assert message["content"].startswith("What is this?") and "cut here" in message["content"]
    assert 3000 < len(message["content"]) < 3700 and "a.txt, b.txt, c.txt: cut short" in warning


def test_a_question_that_is_too_long_is_sent_whole_with_a_warning(client, ollama, small):
    [warning] = send(client, turns("a", "b", "y " * 3000))
    assert [m["content"] for m in sent(ollama)] == ["y " * 3000] and "longer than" in warning


def test_project_documents_get_what_is_left(client, ollama, small):
    project = client.post("/api/projects", json={"name": "p"}).json()["id"]
    client.post(f"/api/projects/{project}/files", files={"file": ("doc.txt", b"d " * 4500, "text/plain")})
    assert send(client, turns("q " * 500, "a " * 500, "now"), project_id=project) == []
    assert [m["role"] for m in sent(ollama)] == ["user", "assistant", "user", "user"]
    assert 500 < sent(ollama)[-2]["content"].count("d ") < 800


@pytest.mark.parametrize("sample, real", [  # counted by Ollama for llama3.2:3b
    ("Although the committee had not yet reached a decision, several members expressed concern "
     "about the proposed schedule. " * 5, 96),
    ("def total(items):\n    result = 0\n    for item in items:\n        result += item['price'] * "
     "item.get('n', 1)\n    return result\n" * 4, 144),
    ("尽管委员会尚未作出决定，但几位成员对拟议的时间表表示关切。" * 6, 126),
    ("Хотя комитет ещё не принял решения, несколько членов выразили обеспокоенность. " * 5, 101),
    ("| name | price |\n|---|---|\n| apples | 1.20 |\n| pears | 2.35 |\n" * 5, 135),
], ids=["English", "code", "Chinese", "Russian", "table"])
def test_the_estimate_is_of_the_right_size(client, sample, real):
    from app.services import context

    assert 0.9 * real <= context.tokens(sample) <= 1.5 * real
    assert context.cut(sample, 5) and context.tokens(context.cut(sample, 5)) == 5
    assert context.cut(sample, 0) == "" and context.cut(sample, 9999) == sample


def test_the_real_count_corrects_the_estimate(client, ollama, small):
    """Some text needs far more tokens than estimated. Ollama says how many, and leaves nothing out itself."""
    ollama.count = len  # a token for each letter
    history = turns(*[f"{i} " + "xyz " * 100 for i in range(8)], "the question")
    [warning] = send(client, history)
    assert "first 4 messages" in warning  # not twice, for the attempt that was refused as well
    assert [m["content"].split()[0] for m in sent(ollama)] == ["4", "5", "6", "7", "the"]
    assert 1500 < sum(len(m["content"]) for m in sent(ollama)) <= 2048
    assert 2 <= len(ollama.requests) <= 3


def test_a_prompt_that_never_fits_is_sent_in_the_end(client, ollama, small):
    ollama.count = lambda text: 9999
    [*_, warning] = send(client, turns("a", "b", "c"))
    assert "longer than" in warning and len(ollama.requests) <= 5
    assert ollama.requests[-1]["truncate"] is True and sent(ollama)[-1]["content"] == "c"


def test_tool_results_may_push_out_the_oldest_messages(client, ollama):
    """In the middle of a reply it is too late to choose, and better than to fail."""
    call = {"function": {"name": "calculator", "arguments": {"expression": "6*7"}}}
    ollama.chat_lines = lambda body: (
        [{"message": {"content": "42"}}, {"done": True}] if body["messages"][-1]["role"] == "tool"
        else [{"message": {"tool_calls": [call]}}, {"done": True}])
    send_turn(client, tools=True)
    assert [r["truncate"] for r in ollama.requests] == [False, True]
