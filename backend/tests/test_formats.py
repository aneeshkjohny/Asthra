import pytest


@pytest.mark.parametrize("name", ["a.pptx", "a.doc", "a.xls", "a.odt", "a.PARQUET"])
def test_unsupported_formats_are_refused(client, name):
    reply = client.post("/api/upload", files={"file": (name, b"PK\x03\x04", "application/octet-stream")})
    assert reply.status_code == 415
    assert "not supported" in reply.json()["detail"]


def test_unknown_binary_is_not_read_as_text(client, dirs):
    from app import ingest
    path = dirs["root"] / "blob.bin"
    path.write_bytes(b"ab\x00\x01cd")
    assert ingest.extract_text(str(path), "blob.bin").startswith("[could not extract")


def test_the_model_is_not_told_where_a_file_is(client, dirs):
    from app import ingest

    for name in ("gone.txt", "gone.docx", "gone.xlsx", "gone.pdf"):
        told = ingest.extract_text(str(dirs["root"] / name), name)
        assert told.startswith("[could not extract") and str(dirs["root"]) not in told


@pytest.mark.parametrize("bom, codec", [(b"\xff\xfe", "utf-16-le"), (b"\xfe\xff", "utf-16-be")])
def test_utf16_text_is_still_read(client, dirs, bom, codec):
    from app import ingest
    path = dirs["root"] / "notes.txt"  # Windows tools often save text like this
    path.write_bytes(bom + "héllo\nworld".encode(codec))
    assert ingest.extract_text(str(path), "notes.txt") == "héllo\nworld"


def test_project_upload_refuses_them_too(client):
    pid = client.post("/api/projects", json={"name": "p"}).json()["id"]
    reply = client.post(f"/api/projects/{pid}/files", files={"file": ("a.pptx", b"x", "x/y")})
    assert reply.status_code == 415
