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
import threading

from .logging_setup import log

# Cap extracted text per file (chars). Override with ASTHRA_MAX_EXTRACT_CHARS.
MAX_CHARS = int(os.environ.get("ASTHRA_MAX_EXTRACT_CHARS", "20000"))

# Max pages to render for a scanned PDF (override with ASTHRA_MAX_OCR_PAGES).
MAX_PDF_PAGES = int(os.environ.get("ASTHRA_MAX_OCR_PAGES", "6"))
_THIN_TEXT_CHARS = 40
_PDFIUM_LOCK = threading.Lock()  # PDFium is not thread-safe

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


def truncation_mark() -> str:
    return f"[... truncated at {MAX_CHARS} chars ...]"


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
        log.warning("Could not extract the text of a file: %s", type(e).__name__)
        return f"[could not extract text from {name or os.path.basename(path)}: {type(e).__name__}: {e}]"

    text = (text or "").strip()
    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS] + "\n\n" + truncation_mark()
    return text


def _read_text(path: str) -> str:
    with open(path, "rb") as f:
        # Windows tools often save text as UTF-16, which is full of zero bytes.
        utf16 = f.read(2) in (b"\xff\xfe", b"\xfe\xff")  # byte-order mark
    with open(path, encoding="utf-16" if utf16 else "utf-8", errors="replace") as f:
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
    """Headers, then paragraphs and tables in the order they appear."""
    import docx
    from docx.table import Table

    d = docx.Document(path)
    lines: list[str] = []
    for section in d.sections:
        for p in section.header.paragraphs:
            if p.text.strip() and p.text not in lines:
                lines.append(p.text)
    for block in d.iter_inner_content():
        if isinstance(block, Table):
            for row in block.rows:
                cells = [c.text.strip() for c in row.cells]
                if any(cells):
                    lines.append(" | ".join(cells))
        elif block.text.strip():
            lines.append(block.text)
    return "\n".join(lines)


def _xlsx(path: str) -> str:
    """Cell values; a formula with no saved result is shown as the formula itself."""
    import openpyxl
    values = openpyxl.load_workbook(path, data_only=True, read_only=True)
    formulas = openpyxl.load_workbook(path, data_only=False, read_only=True)
    lines = []
    try:
        for ws, wf in zip(values.worksheets, formulas.worksheets, strict=False):
            lines.append(f"# sheet: {ws.title}")
            for row, frow in zip(ws.iter_rows(values_only=True), wf.iter_rows(values_only=True),
                                 strict=False):
                vals = []
                for v, f in zip(row, frow, strict=False):
                    if v is None and isinstance(f, str) and f.startswith("="):
                        v = f"{f} (not calculated)"
                    vals.append("" if v is None else str(v))
                if any(v.strip() for v in vals):
                    lines.append(" | ".join(vals))
    finally:
        values.close()
        formulas.close()
    return "\n".join(lines)


# --- Phase 2: scanned-PDF support -----------------------------------------
# Some PDFs have no selectable text (each page is a picture). We detect those
# and render the pages to images so the vision model can read them directly.

def pdf_page_texts(path: str) -> list[str]:
    """Selectable text of every page ("" where a page has none or cannot be parsed)."""
    from pypdf import PdfReader
    out: list[str] = []
    for page in PdfReader(path).pages:
        try:
            out.append(page.extract_text() or "")
        except Exception:
            out.append("")
    return out


def is_thin(text: str) -> bool:
    """True when a page has so little text that it is probably a picture."""
    return len("".join(text.split())) < _THIN_TEXT_CHARS


def render_pdf_pages_b64(path: str, pages: list[int], jpg_quality: int = 82,
                         max_side: int = 1400) -> list[str]:
    """Render the given page numbers (0-based) to JPEG base64 strings (for the vision model)."""
    import base64
    import io

    import pypdfium2 as pdfium

    out: list[str] = []
    with _PDFIUM_LOCK:
        doc = pdfium.PdfDocument(path)
        try:
            for i in pages:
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
