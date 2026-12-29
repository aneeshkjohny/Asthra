import asyncio

import pytest
from conftest import make_pdf

LONG = "A cover page with plenty of selectable text on it."


@pytest.fixture()
def read_pdf(client, dirs):
    """Read a PDF with these pages. The OCR model answers with ocr(n) for the n-th picture it gets."""
    from app.services import extraction

    def run(pages, ocr):
        path = dirs["data"] / "uploads" / "x.pdf"
        path.write_bytes(make_pdf(*pages))
        asked = []

        class Server:
            async def ocr(self, image):
                asked.append(image)
                return ocr(len(asked))

        return asyncio.run(extraction.read(Server(), str(path), "x.pdf", "pdf")), asked

    return run


def no_ocr_model(number):
    from app.providers.base import Unavailable

    raise Unavailable("model not found")


def test_only_scanned_pages_are_ocrd_and_order_is_kept(read_pdf):
    result, asked = read_pdf([LONG, "", " "], lambda n: f"OCR number {n}")
    assert len(asked) == 2 and asked[0].startswith("/9j/")  # JPEG
    positions = [result.text.index(s) for s in ("cover page", "OCR number 1", "OCR number 2")]
    assert positions == sorted(positions)
    assert result.images == [] and result.notes == []


def test_a_document_with_text_never_depends_on_images(read_pdf):
    """A model without vision rejects images, so a blank page must not break the chat."""
    result, _ = read_pdf([LONG, "", " "], no_ocr_model)
    assert result.images == []
    assert "cover page" in result.text
    assert "2 page(s) could not be read" in result.text


def test_a_scan_that_cannot_be_ocrd_is_still_sent_as_images(read_pdf):
    result, asked = read_pdf(["", "2"], no_ocr_model)  # a page number is not a text layer
    assert result.images == asked and len(asked) == 2
    assert result.text == "2"
