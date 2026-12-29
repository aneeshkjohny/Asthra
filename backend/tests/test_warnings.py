"""Nothing the model should read is dropped without the user being told."""
import os

import pytest
from conftest import make_pdf, new_chat, send, texts

PAGE = "A cover page with plenty of selectable text on it."


def _upload(client, name, data=b"short and sweet"):
    reply = client.post("/api/upload", files={"file": (name, data, "application/octet-stream")})
    assert reply.status_code == 200
    return reply.json()


def _project_chat(client, *files):
    pid = client.post("/api/projects", json={"name": "p"}).json()["id"]
    for name, data in files:
        reply = client.post(f"/api/projects/{pid}/files",
                            files={"file": (name, data, "application/octet-stream")})
        assert reply.is_success
    return new_chat(client, project_id=pid)


def _warnings(client, chat, attachments=()):
    """Send one message and return its warnings, which must come before the reply."""
    events = send(client, chat, attachments=list(attachments))
    assert events[-1]["type"] == "done", events
    kinds = [event["type"] for event in events]
    assert "warning" not in kinds[kinds.index("delta"):]
    return texts(events, "warning")


def test_small_files_give_no_warnings(client):
    chat = _project_chat(client, ("a.txt", b"small"))
    assert _warnings(client, chat, [_upload(client, "b.txt"), _upload(client, "c.pdf", make_pdf(PAGE))]) == []


def test_text_over_the_limit(client, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "MAX_FILE_CHARS", 10)
    [warning] = _warnings(client, new_chat(client), [_upload(client, "long.txt", b"x" * 50)])
    assert "long.txt" in warning and "first 10 characters" in warning


def test_pdf_text_over_the_limit(client, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "MAX_FILE_CHARS", 10)
    [warning] = _warnings(client, new_chat(client), [_upload(client, "long.pdf", make_pdf(PAGE))])
    assert "long.pdf" in warning and "first 10 characters" in warning


def test_more_scanned_pages_than_are_read(client, ollama, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "MAX_OCR_PAGES", 2)
    ollama.ocr_text = "Words read from a scanned page, enough of them to count as text."
    [warning] = _warnings(client, new_chat(client), [_upload(client, "scan.pdf", make_pdf(*[""] * 5))])
    assert "scan.pdf" in warning and "first 2 scanned pages" in warning and "5 pages are scans" in warning


def test_scanned_pages_that_could_not_be_read(client):  # the OCR model returns nothing
    [warning] = _warnings(client, new_chat(client), [_upload(client, "mixed.pdf", make_pdf(PAGE, "", ""))])
    assert "mixed.pdf" in warning and "2 scanned page(s) could not be read" in warning


@pytest.mark.parametrize("name", ["broken.pdf", "broken.docx"])
def test_a_file_that_cannot_be_read(client, name):
    [warning] = _warnings(client, new_chat(client), [_upload(client, name, b"not what it says")])
    assert name in warning and "could not be read" in warning


def test_a_file_with_no_text(client):
    [warning] = _warnings(client, new_chat(client), [_upload(client, "blank.txt", b"  \n\n")])
    assert "blank.txt" in warning and "no readable text" in warning


def test_a_file_that_is_no_longer_stored(client, dirs):
    attachment = _upload(client, "gone.txt")
    os.remove(dirs["data"] / "uploads" / attachment["id"])
    [warning] = _warnings(client, new_chat(client), [attachment])
    assert "gone.txt" in warning and "missing" in warning


def test_project_documents_over_the_limit_say_what_was_used(client):
    chat = _project_chat(client, ("one.txt", b"The lantern. " * 7000), ("two.txt", b"Nothing else. " * 7000))
    events = send(client, chat, "Where is the lantern?")
    [used] = [e["files"] for e in events if e["type"] == "sources"]
    assert [(f["name"], f["parts"] > 0, f["parts"] < f["of"]) for f in used] == [
        ("one.txt", True, True), ("two.txt", False, True)]


def test_no_room_for_the_files_of_the_chat(client, monkeypatch):
    from app import config

    chat = _project_chat(client, ("long.txt", b"The lantern. " * 7000))
    monkeypatch.setattr(config, "CONTEXT_WINDOW", 512)
    events = send(client, chat, "Where is it? " * 80)
    assert "There was no room for the files that this chat is about." in texts(events, "warning")


def test_a_project_file_over_the_limit(client, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "MAX_FILE_CHARS", 10)
    [warning] = _warnings(client, _project_chat(client, ("long.txt", b"x" * 50)))
    assert "long.txt" in warning and "first 10 characters" in warning


def test_project_images_are_not_sent_and_say_so(client):
    [warning] = _warnings(client, _project_chat(client, ("photo.png", b"not really a picture")))
    assert "photo.png" in warning and "image" in warning


def test_a_project_file_that_cannot_be_read(client):
    [warning] = _warnings(client, _project_chat(client, ("blob.bin", b"ab\x00\x01cd")))
    assert "blob.bin" in warning and "could not be read" in warning
