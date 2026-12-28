from conftest import new_chat


def _attach(client, conv, att):
    client.post(f"/api/conversations/{conv}/messages",
                json={"role": "user", "content": "x", "attachments": [att]})


def test_deleting_a_chat_removes_its_files_but_not_shared_ones(client, dirs):
    def upload(name):
        return client.post("/api/upload", files={"file": (name, b"data", "text/plain")}).json()

    own, shared = upload("own.txt"), upload("shared.txt")
    first, second = new_chat(client), new_chat(client)
    _attach(client, first, own)
    _attach(client, first, shared)
    _attach(client, second, shared)
    client.delete(f"/api/conversations/{first}")
    assert client.get(own["url"]).status_code == 404
    assert client.get(shared["url"]).status_code == 200
