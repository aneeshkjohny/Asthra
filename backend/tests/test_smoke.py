from conftest import new_chat, saved, send


def test_chat_round_trip_uses_temporary_data(client, ollama, dirs):
    conv = new_chat(client)
    events = [e for e in send(client, conv) if e["type"] != "status"]
    assert events[0] == {"type": "delta", "text": "hello"}
    assert events[-1]["type"] == "done"
    assert ollama.requests[0]["model"] == "m1"
    assert saved(client, conv) == [("user", "hi"), ("assistant", "hello")]
    assert (dirs["data"] / "asthra.db").is_file()
