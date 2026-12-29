"""Editing a question replaces it and what followed it, and nothing else."""
import pytest
from conftest import add_history, new_chat, post_turn, saved, send

ALL = ["one", "two", "three", "four"]


def _chat_of_four(client):
    chat = new_chat(client)
    return chat, add_history(chat, *ALL)


def _contents(client, chat):
    return [m["content"] for m in client.get(f"/api/conversations/{chat}").json()["messages"]]


def test_deleting_from_the_third_message_leaves_the_first_two(client):
    chat, ids = _chat_of_four(client)
    other, _ = _chat_of_four(client)
    assert client.delete(f"/api/conversations/{chat}/messages/{ids[2]}").status_code == 200
    assert _contents(client, chat) == ["one", "two"]
    assert _contents(client, other) == ALL


def test_a_message_of_another_chat_is_not_found_and_nothing_changes(client):
    chat, ids = _chat_of_four(client)
    other, _ = _chat_of_four(client)
    reply = client.delete(f"/api/conversations/{other}/messages/{ids[0]}")
    assert reply.status_code == 404
    assert reply.json()["detail"] == "Message not found"
    assert _contents(client, chat) == _contents(client, other) == ALL


@pytest.mark.parametrize("path", ["{chat}/messages/nope", "nope/messages/{message}"])
def test_unknown_ids_are_not_found(client, path):
    chat, ids = _chat_of_four(client)
    reply = client.delete("/api/conversations/" + path.format(chat=chat, message=ids[0]))
    assert reply.status_code == 404
    assert _contents(client, chat) == ALL


def test_attached_files_stay_so_that_they_can_be_sent_again(client, dirs):
    chat = new_chat(client)
    attachment = client.post("/api/upload", files={"file": ("a.txt", b"data", "text/plain")}).json()
    message = client.post(f"/api/conversations/{chat}/messages",
                          json={"role": "user", "content": "q", "attachments": [attachment]}).json()
    assert client.delete(f"/api/conversations/{chat}/messages/{message['id']}").status_code == 200
    assert (dirs["data"] / "uploads" / attachment["id"]).is_file()


def test_an_edited_question_takes_the_place_of_the_old_one(client, ollama):
    chat, ids = _chat_of_four(client)
    send(client, chat, "three, better", replaces=ids[2])
    assert saved(client, chat) == [("user", "one"), ("assistant", "two"), ("user", "three, better"),
                                   ("assistant", "hello")]
    assert [m["content"] for m in ollama.requests[-1]["messages"]] == ["one", "two", "three, better"]


def test_a_question_that_cannot_be_replaced_is_not_sent(client, ollama):
    chat, _ = _chat_of_four(client)
    _, others = _chat_of_four(client)
    assert post_turn(client, chat, "x", replaces=others[2]).status_code == 404
    assert _contents(client, chat) == ALL and ollama.requests == []
    assert send(client, chat)[-1]["type"] == "done"  # and the chat is free for the next message
