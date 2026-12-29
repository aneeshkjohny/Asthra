import pytest
from conftest import new_chat, post_turn


@pytest.mark.parametrize("path,body", [
    ("/api/conversations", {"title": {"a": 1}, "model": "m1"}),
    ("/api/conversations", {"title": "t", "model": "m1", "settings": "not-an-object"}),
    ("/api/projects", {"name": ["x"]}),
])
def test_bad_input_is_422(client, path, body):
    assert client.post(path, json=body).status_code == 422


@pytest.mark.parametrize("role", ["wizard", "assistant"])  # only the app writes replies
def test_bad_message_role_is_422(client, role):
    conv = new_chat(client)
    reply = client.post(f"/api/conversations/{conv}/messages", json={"role": role, "content": "x"})
    assert reply.status_code == 422


@pytest.mark.parametrize("body", [{}, {"content": " "}, {"content": "x", "messages": []}])
def test_a_turn_without_a_message_is_422(client, body):
    conv = new_chat(client)
    assert client.post(f"/api/conversations/{conv}/turns", json=body).status_code == 422
    assert client.get(f"/api/conversations/{conv}").json()["messages"] == []


def test_unknown_ids_are_404(client):
    assert client.post("/api/conversations",
                       json={"title": "t", "model": "m1", "project_id": "nope"}).status_code == 404
    assert post_turn(client, "nope").status_code == 404


def test_patch_still_works(client):
    pid = client.post("/api/projects", json={"name": "p"}).json()["id"]
    conv = new_chat(client, project_id=pid)
    url = f"/api/conversations/{conv}"
    assert client.patch(url, json={"title": "Renamed"}).json()["title"] == "Renamed"
    assert client.patch(url, json={"project_id": None}).json()["project_id"] is None
    assert client.patch(url, json={"title": None}).json()["title"] == "Renamed"
