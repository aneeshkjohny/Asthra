from conftest import new_chat


def _turn(client, conv, history, **extra):
    client.post("/api/chat", json={"model": "m1", "conversation_id": conv, "messages": history, **extra})


def test_regenerate_replaces_the_reply_without_duplicates(client, ollama):
    conv = new_chat(client)
    history = [{"role": "user", "content": "question"}]
    _turn(client, conv, history)
    client.post("/api/chat/persist", json={"conversation_id": conv, "content": "first"})
    _turn(client, conv, history, regenerate=True)
    client.post("/api/chat/persist",
                json={"conversation_id": conv, "content": "second", "replace_last": True})
    saved = client.get(f"/api/conversations/{conv}").json()["messages"]
    assert [(m["role"], m["content"]) for m in saved] == [("user", "question"), ("assistant", "second")]
    assert [m["role"] for m in ollama.requests[-1]["messages"]] == ["user"]
