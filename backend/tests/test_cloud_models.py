from conftest import new_chat, post_turn


def test_cloud_models_are_hidden(client, ollama):
    ollama.models = [
        {"name": "local:7b"}, {"name": "big:cloud"}, {"name": "gpt:120b-cloud"},
        {"name": "alias:latest", "remote_host": "https://ollama.com"},
    ]
    assert [m["name"] for m in client.get("/api/models").json()] == ["local:7b"]


def test_cloud_model_cannot_be_called_directly(client, ollama):
    assert post_turn(client, model="big:cloud").status_code == 400
    assert post_turn(client, new_chat(client, model="big:cloud")).status_code == 400
    assert ollama.requests == []
