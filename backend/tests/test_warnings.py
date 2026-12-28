"""Nothing the model should read is dropped without the user being told."""
import os

import pytest
from conftest import new_chat, sse_events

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
    message = {"role": "user", "content": "hi", "attachments": list(attachments) or None}
    events = sse_events(client.post("/api/chat", json={
        "model": "m1", "conversation_id": chat, "messages": [message]}).text)
    assert events[-1].get("done"), events
    reply_starts = next(i for i, event in enumerate(events) if "content" in event)
    assert not any("warning" in event for event in events[reply_starts:])
    return [event["warning"] for event in events if "warning" in event]


@pytest.fixture()
def pages(client, monkeypatch):
    """Make every uploaded PDF consist of pages with this selectable text."""
    from app import ingest

    def fake(*texts):
        monkeypatch.setattr(ingest, "pdf_page_texts", lambda path: list(texts))
        monkeypatch.setattr(ingest, "render_pdf_pages_b64", lambda path, numbers: ["aW1n"] * len(numbers))

    return fake


def test_small_files_give_no_warnings(client, pages):
    pages(PAGE)
    chat = _project_chat(client, ("a.txt", b"small"))
    assert _warnings(client, chat, [_upload(client, "b.txt"), _upload(client, "c.pdf")]) == []


def test_text_over_the_limit(client, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "MAX_EXTRACT_CHARS", 10)
    [warning] = _warnings(client, new_chat(client), [_upload(client, "long.txt", b"x" * 50)])
    assert "long.txt" in warning and "first 10 characters" in warning


def test_pdf_text_over_the_limit(client, monkeypatch, pages):
    from app import config

    monkeypatch.setattr(config, "MAX_EXTRACT_CHARS", 10)
    pages(PAGE)
    [warning] = _warnings(client, new_chat(client), [_upload(client, "long.pdf")])
    assert "long.pdf" in warning and "first 10 characters" in warning


def test_more_scanned_pages_than_are_read(client, ollama, monkeypatch, pages):
    from app import config

    monkeypatch.setattr(config, "MAX_OCR_PAGES", 2)
    pages("", "", "", "", "")
    ollama.ocr_text = "Words read from a scanned page, enough of them to count as text."
    [warning] = _warnings(client, new_chat(client), [_upload(client, "scan.pdf")])
    assert "scan.pdf" in warning and "first 2 scanned pages" in warning and "5 pages are scans" in warning


def test_scanned_pages_that_could_not_be_read(client, pages):
    pages(PAGE, "", "")  # the OCR model returns nothing
    [warning] = _warnings(client, new_chat(client), [_upload(client, "mixed.pdf")])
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


def test_project_documents_over_the_limit_name_what_was_left_out(client, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "PROJECT_DOCS_LIMIT", 80)
    chat = _project_chat(client, ("one.txt", b"a" * 20), ("two.txt", b"b" * 40), ("six.txt", b"c" * 20))
    [warning] = _warnings(client, chat)
    assert "two.txt was cut short" in warning and "six.txt was left out" in warning
    assert "one.txt" not in warning


def test_a_project_file_over_the_limit(client, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "MAX_EXTRACT_CHARS", 10)
    [warning] = _warnings(client, _project_chat(client, ("long.txt", b"x" * 50)))
    assert "long.txt" in warning and "first 10 characters" in warning


def test_project_images_are_not_sent_and_say_so(client):
    [warning] = _warnings(client, _project_chat(client, ("photo.png", b"not really a picture")))
    assert "photo.png" in warning and "image" in warning


def test_a_project_file_that_cannot_be_read(client):
    [warning] = _warnings(client, _project_chat(client, ("blob.bin", b"ab\x00\x01cd")))
    assert "blob.bin" in warning and "could not be read" in warning
