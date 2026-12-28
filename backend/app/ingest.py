"""Phase 1 — extract readable text from an attached file on disk so the model can read it.

Dispatches by file extension / attachment kind:
  - PDF      -> pypdf (page text)
  - .docx    -> python-docx (paragraphs + tables)
  - .xlsx    -> openpyxl (sheet rows)
  - text/code/data -> read as UTF-8 or UTF-16 text (best-effort)

Everything is best-effort and bounded: extraction never throws out of this module
and the returned text is capped so one huge file can't blow the model's context.
"""
import os
from typing import List

# Cap extracted text per file (chars). Override with ASTHRA_MAX_EXTRACT_CHARS.
MAX_CHARS = int(os.environ.get("ASTHRA_MAX_EXTRACT_CHARS", "20000"))

# Max pages to render for a scanned PDF (override with ASTHRA_MAX_OCR_PAGES).
MAX_PDF_PAGES = int(os.environ.get("ASTHRA_MAX_OCR_PAGES", "6"))
_THIN_TEXT_CHARS = 40

# Binary formats we cannot read yet. Refused at upload so the model never gets noise.
UNSUPPORTED_EXTS = {".doc", ".xls", ".ppt", ".pptx", ".odt", ".ods", ".parquet"}


def unsupported_reason(filename: str) -> str:
    ext = os.path.splitext(filename or "")[1].lower()
    if ext not in UNSUPPORTED_EXTS:
        return ""
    return f"{ext} files are not supported yet. Save it as PDF, .docx, .xlsx or .csv and attach that."


_TEXT_EXTS = {
    ".txt", ".md", ".markdown", ".log", ".text", ".rst",
    ".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".json",
    ".html", ".htm", ".css", ".scss", ".sh", ".bash", ".yml", ".yaml",
    ".toml", ".ini", ".cfg", ".conf", ".env", ".c", ".h", ".cpp", ".hpp",
    ".cc", ".java", ".go", ".rs", ".rb", ".php", ".swift", ".kt", ".sql",
    ".xml", ".vue", ".svelte", ".r", ".lua", ".dart", ".cs", ".csv", ".tsv",
}


def extract_text(path: str, name: str = "", kind: str = "") -> str:
    """Return best-effort extracted text for a file at `path`, capped to MAX_CHARS."""
    ext = os.path.splitext(name or path)[1].lower()
    text = ""
    try:
        if ext == ".pdf" or kind == "pdf":
            text = _pdf(path)
        elif ext == ".docx":
            text = _docx(path)
        elif ext == ".xlsx":
            text = _xlsx(path)
        else:
            # text / code / data / anything else -> read as text (best-effort)
            text = _read_text(path)
    except Exception as e:  # never let extraction break the request
        return f"[could not extract text from {name or os.path.basename(path)}: {type(e).__name__}: {e}]"

    text = (text or "").strip()
    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS] + f"\n\n[... truncated at {MAX_CHARS} chars ...]"
    return text


def _read_text(path: str) -> str:
    with open(path, "rb") as f:
        # Windows tools often save text as UTF-16, which is full of zero bytes.
        utf16 = f.read(2) in (b"\xff\xfe", b"\xfe\xff")  # byte-order mark
    with open(path, "r", encoding="utf-16" if utf16 else "utf-8", errors="replace") as f:
        text = f.read()
    if "\x00" in text[:8192]:  # real text has no NUL characters
        raise ValueError("this is a binary file")
    return text


def _pdf(path: str) -> str:
    from pypdf import PdfReader
    reader = PdfReader(path)
    parts = []
    for page in reader.pages:
        t = page.extract_text() or ""
        if t.strip():
            parts.append(t)
    return "\n".join(parts)


def _docx(path: str) -> str:
    import docx
    d = docx.Document(path)
    lines = [p.text for p in d.paragraphs if p.text.strip()]
    for table in d.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells]
            if any(cells):
                lines.append(" | ".join(cells))
    return "\n".join(lines)


def _xlsx(path: str) -> str:
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    lines = []
    try:
        for ws in wb.worksheets:
            lines.append(f"# sheet: {ws.title}")
            for row in ws.iter_rows(values_only=True):
                vals = ["" if v is None else str(v) for v in row]
                if any(v.strip() for v in vals):
                    lines.append(" | ".join(vals))
    finally:
        wb.close()
    return "\n".join(lines)


# --- Phase 2: scanned-PDF support -----------------------------------------
# Some PDFs have no selectable text (each page is a picture). We detect those
# and render the pages to images so the vision model can read them directly.

def pdf_text_is_thin(path: str, min_chars: int = _THIN_TEXT_CHARS) -> bool:
    """True if the PDF has little or no selectable text (i.e. scanned/image pages)."""
    from pypdf import PdfReader
    reader = PdfReader(path)
    total = 0
    for page in reader.pages:
        try:
            t = page.extract_text() or ""
        except Exception:
            t = ""
        total += len("".join(t.split()))
        if total >= min_chars:
            return False
    return total < min_chars


def render_pdf_pages_b64(path: str, max_pages: int = MAX_PDF_PAGES,
                         jpg_quality: int = 82, max_side: int = 1400) -> List[str]:
    """Render up to `max_pages` PDF pages to JPEG base64 strings (for the vision model)."""
    import base64
    import io

    import pypdfium2 as pdfium

    out: List[str] = []
    doc = pdfium.PdfDocument(path)  # note: PDFium is not thread-safe
    try:
        for i in range(min(len(doc), max_pages)):
            page = doc[i]
            width, height = page.get_size()
            scale = min(max(max_side / max(width, height, 1), 1.0), 2.6)
            image = page.render(scale=scale).to_pil().convert("RGB")
            buf = io.BytesIO()
            image.save(buf, "JPEG", quality=jpg_quality)
            out.append(base64.b64encode(buf.getvalue()).decode())
            page.close()
    finally:
        doc.close()
    return out
