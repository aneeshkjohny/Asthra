def test_cloud_models_are_hidden(client, ollama):
    ollama.models = [
        {"name": "local:7b"}, {"name": "big:cloud"}, {"name": "gpt:120b-cloud"},
        {"name": "alias:latest", "remote_host": "https://ollama.com"},
    ]
    assert [m["name"] for m in client.get("/api/models").json()] == ["local:7b"]


def test_cloud_model_cannot_be_called_directly(client, ollama):
    reply = client.post("/api/chat", json={
        "model": "big:cloud", "messages": [{"role": "user", "content": "hi"}]})
    assert reply.status_code == 400
    assert ollama.requests == []
