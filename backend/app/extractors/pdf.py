"""PDF: the text of each page, and a picture of the pages that have none, for the OCR model."""
import base64
import io

from .base import Clock, Contents, Limits

_THIN_TEXT_CHARS = 40


def is_thin(text: str) -> bool:
    """True when a page has so little text that it is probably a picture."""
    return len("".join(text.split())) < _THIN_TEXT_CHARS


class Pdf:
    def supports(self, name: str, head: bytes) -> bool:
        return name.endswith(".pdf") or head.startswith(b"%PDF-")

    def extract(self, path: str, limits: Limits) -> Contents:
        from pypdf import PdfReader

        contents, clock = Contents(), Clock(limits.seconds)
        size = 0
        pages = PdfReader(path).pages
        for i, page in enumerate(pages):
            if i == limits.pages:
                contents.notes.append(f"only the first {limits.pages} pages were read.")
                break
            if size > limits.chars or clock.is_up(contents):
                break
            try:
                text = page.extract_text() or ""
            except Exception:  # one bad page does not spoil the others
                text = ""
            contents.pages.append(text)
            size += len(text)
        thin = [i for i, text in enumerate(contents.pages) if is_thin(text)]
        scanned = thin[:limits.scans]
        if len(thin) > len(scanned):
            contents.notes.append(f"only the first {len(scanned)} scanned pages were read "
                                  f"({len(thin)} pages are scans).")
        if scanned:
            contents.scans = _pictures(path, scanned)
        return contents


def _pictures(path: str, pages: list[int], jpg_quality: int = 82, max_side: int = 1400) -> dict[int, str]:
    """The given pages (counted from 0) as JPEG, in base64."""
    import pypdfium2 as pdfium

    out: dict[int, str] = {}
    doc = pdfium.PdfDocument(path)
    for i in pages:
        page = doc[i]
        width, height = page.get_size()
        scale = min(max(max_side / max(width, height, 1), 1.0), 2.6)
        image = page.render(scale=scale).to_pil().convert("RGB")
        buf = io.BytesIO()
        image.save(buf, "JPEG", quality=jpg_quality)
        out[i] = base64.b64encode(buf.getvalue()).decode()
        page.close()
    doc.close()
    return out
