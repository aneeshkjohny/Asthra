from conftest import new_chat


def _documents_for(client, ollama, name, data):
    """The shared context of a new project that holds this one file."""
    pid = client.post("/api/projects", json={"name": "p"}).json()["id"]
    reply = client.post(f"/api/projects/{pid}/files",
                        files={"file": (name, data, "application/octet-stream")})
    assert reply.is_success
    client.post("/api/chat", json={"model": "m1", "conversation_id": new_chat(client, project_id=pid),
                                   "messages": [{"role": "user", "content": "q"}]})
    return "".join(m["content"] for m in ollama.requests[-1]["messages"][:-1])


def test_a_file_that_mentions_could_not_extract_is_still_used(client, ollama):
    documents = _documents_for(client, ollama, "notes.txt", b"Bug: we could not extract the data.")
    assert "Bug: we could not extract" in documents


def test_a_file_that_cannot_be_read_is_still_left_out(client, ollama):
    assert _documents_for(client, ollama, "blob.bin", b"ab\x00\x01cd") == ""
