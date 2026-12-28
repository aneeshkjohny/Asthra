import io

import pytest
from conftest import new_chat, sse_events
from pypdf import PdfWriter


def _pdf(password=None):
    writer = PdfWriter()
    writer.add_blank_page(612, 792)  # no text layer: behaves like a scan
    if password:
        writer.encrypt(password)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _send(client, data):
    att = client.post("/api/upload", files={"file": ("d.pdf", data, "application/pdf")}).json()
    return client.post("/api/chat", json={
        "model": "m1", "conversation_id": new_chat(client),
        "messages": [{"role": "user", "content": "read", "attachments": [att]}]})


def test_scanned_pdf_is_rendered(client, ollama):
    reply = _send(client, _pdf())
    assert reply.status_code == 200
    sent = ollama.requests[-1]["messages"][-1]
    assert len(sent["images"]) == 1  # OCR returned nothing, so the page image is attached


PROTECTED = _pdf(password="x")  # noqa: S106 - a throwaway password for a test file


@pytest.mark.parametrize("data", [b"%PDF-1.4 garbage", PROTECTED], ids=["corrupt", "password"])
def test_unreadable_pdf_does_not_break_the_chat(client, ollama, data):
    reply = _send(client, data)
    assert reply.status_code == 200
    assert sse_events(reply.text)[-1]["done"] is True
    assert "could not read this PDF" in ollama.requests[-1]["messages"][-1]["content"]
