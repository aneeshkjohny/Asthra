from conftest import new_chat, sse_events


def test_chat_round_trip_uses_temporary_data(client, ollama, dirs):
    conv = new_chat(client)
    reply = client.post("/api/chat", json={
        "model": "m1", "conversation_id": conv,
        "messages": [{"role": "user", "content": "hi"}],
    })
    events = [e for e in sse_events(reply.text) if "progress" not in e]
    assert events[0] == {"content": "hello"}
    assert events[-1]["done"] is True
    assert ollama.requests[0]["model"] == "m1"
    assert (dirs["data"] / "asthra.db").is_file()
