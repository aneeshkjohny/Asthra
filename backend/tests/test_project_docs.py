def _documents_for(client, name, data):
    """The shared context of a new project that holds this one file."""
    pid = client.post("/api/projects", json={"name": "p"}).json()["id"]
    reply = client.post(f"/api/projects/{pid}/files",
                        files={"file": (name, data, "application/octet-stream")})
    assert reply.is_success
    from app.controllers.chat import _project_documents
    return _project_documents({"id": pid})


def test_a_file_that_mentions_could_not_extract_is_still_used(client):
    documents = _documents_for(client, "notes.txt", b"Bug: we could not extract the data.")
    assert "Bug: we could not extract" in documents


def test_a_file_that_cannot_be_read_is_still_left_out(client):
    assert _documents_for(client, "blob.bin", b"ab\x00\x01cd") == ""
