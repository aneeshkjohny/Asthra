from conftest import add_history, new_chat, post_turn, saved, send


def test_the_new_reply_replaces_the_old_one(client, ollama):
    chat = new_chat(client)
    add_history(chat, "question", "old answer")
    assert send(client, chat, "", regenerate=True)[-1]["type"] == "done"
    assert saved(client, chat) == [("user", "question"), ("assistant", "hello")]
    assert [m["content"] for m in ollama.requests[-1]["messages"]] == ["question"]


def test_a_reply_that_fails_does_not_cost_the_old_one(client, ollama):
    chat = new_chat(client)
    add_history(chat, "question", "old answer")
    ollama.chat_lines = [{"message": {"content": "half of"}}, {"error": "out of memory"}]
    assert send(client, chat, "", regenerate=True)[-1]["type"] == "error"
    assert saved(client, chat) == [("user", "question"), ("assistant", "old answer")]


def test_there_must_be_a_question(client):
    assert post_turn(client, content="", regenerate=True).status_code == 400
