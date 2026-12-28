import asyncio

import pytest

LONG = "A cover page with plenty of selectable text on it."


@pytest.fixture()
def read_pdf(client, monkeypatch):
    """Run _read_pdf on a made-up document, given the selectable text of each page."""
    from app import ingest
    from app.controllers import chat

    def run(page_texts, ocr):
        rendered = []
        monkeypatch.setattr(ingest, "pdf_page_texts", lambda p: list(page_texts))
        monkeypatch.setattr(ingest, "render_pdf_pages_b64",
                            lambda p, pages: rendered.extend(pages) or [f"img{i}" for i in pages])

        async def fake_ocr(client_, b64):
            return ocr(b64)

        monkeypatch.setattr(chat, "_ocr_page", fake_ocr)
        text, images = asyncio.run(chat._read_pdf("x.pdf", None))
        return text, images, rendered

    return run


def no_ocr_model(b64):
    raise RuntimeError("model not found")


def test_only_scanned_pages_are_ocrd_and_order_is_kept(read_pdf):
    text, images, rendered = read_pdf([LONG, "", "  "], lambda b64: f"OCR of {b64}")
    assert rendered == [1, 2]
    assert text.index("cover page") < text.index("OCR of img1") < text.index("OCR of img2")
    assert images == []


def test_a_document_with_text_never_depends_on_images(read_pdf):
    """A model without vision rejects images, so a blank page must not break the chat."""
    text, images, _ = read_pdf([LONG, "", "  "], no_ocr_model)
    assert images == []
    assert "cover page" in text
    assert "2 page(s) could not be read" in text


def test_a_scan_that_cannot_be_ocrd_is_still_sent_as_images(read_pdf):
    text, images, _ = read_pdf(["", "2"], no_ocr_model)  # a page number is not a text layer
    assert images == ["img0", "img1"]
    assert text == "2"
