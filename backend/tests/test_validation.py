import pytest

from conftest import new_chat


@pytest.mark.parametrize("path,body", [
    ("/api/conversations", {"title": {"a": 1}, "model": "m1"}),
    ("/api/conversations", {"title": "t", "model": "m1", "settings": "not-an-object"}),
    ("/api/projects", {"name": ["x"]}),
    ("/api/chat", {"model": "m1", "messages": [{"role": "system", "content": "x"}]}),
    ("/api/chat", {"model": "m1", "messages": []}),
])
def test_bad_input_is_422(client, path, body):
    assert client.post(path, json=body).status_code == 422


def test_bad_message_role_is_422(client):
    conv = new_chat(client)
    reply = client.post(f"/api/conversations/{conv}/messages", json={"role": "wizard", "content": "x"})
    assert reply.status_code == 422


def test_unknown_ids_are_404(client):
    assert client.post("/api/conversations",
                       json={"title": "t", "model": "m1", "project_id": "nope"}).status_code == 404
    assert client.post("/api/chat", json={"model": "m1", "conversation_id": "nope",
                       "messages": [{"role": "user", "content": "x"}]}).status_code == 404


def test_patch_still_works(client):
    pid = client.post("/api/projects", json={"name": "p"}).json()["id"]
    conv = new_chat(client, project_id=pid)
    url = f"/api/conversations/{conv}"
    assert client.patch(url, json={"title": "Renamed"}).json()["title"] == "Renamed"
    assert client.patch(url, json={"project_id": None}).json()["project_id"] is None
    assert client.patch(url, json={"title": None}).json()["title"] == "Renamed"
