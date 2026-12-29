"""Read the text of a file, within limits.

  - PDF      -> pypdf (page text), and pictures of the pages that have none, for the OCR model
  - .docx    -> python-docx (headers, paragraphs and tables)
  - .xlsx    -> openpyxl (sheet rows)
  - the rest -> read as UTF-8 or UTF-16 text
"""
import base64
import io
import os
import threading
import time
import zipfile
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field

_THIN_TEXT_CHARS = 40
_PDFIUM_LOCK = threading.Lock()  # PDFium is not thread-safe
_ZIPPED = (".docx", ".xlsx")
MAX_UNPACKED = 200_000_000  # bytes, of a .docx or .xlsx. A long document has a few million.

# Binary formats we cannot read yet. Refused at upload so the model never gets noise.
UNSUPPORTED_EXTS = {".doc", ".xls", ".ppt", ".pptx", ".odt", ".ods", ".parquet"}


def unsupported_reason(filename: str) -> str:
    ext = os.path.splitext(filename or "")[1].lower()
    if ext not in UNSUPPORTED_EXTS:
        return ""
    return f"{ext} files are not supported yet. Save it as PDF, .docx, .xlsx or .csv and attach that."


@dataclass(frozen=True)
class Limits:
    """When to stop. All but the first two are far above what an ordinary document has."""
    chars: int
    scans: int  # pages without text to make pictures of
    pages: int = 500
    cells: int = 1_000_000
    seconds: float = 30


@dataclass
class Contents:
    pages: list[str] = field(default_factory=list)  # only a PDF has more than one
    scans: dict[int, str] = field(default_factory=dict)  # page without text -> its picture (JPEG, base64)
    notes: list[str] = field(default_factory=list)  # what was left out, to be said after the file's name


class Unreadable(Exception):
    """The text says why, to be said after the file's name."""


DAMAGED = "could not be read. It may be damaged or password-protected."


def is_thin(text: str) -> bool:
    """True when a page has so little text that it is probably a picture."""
    return len("".join(text.split())) < _THIN_TEXT_CHARS


def read(path: str, name: str, kind: str, limits: Limits) -> Contents:
    """The text of the file, up to a little over `limits.chars`: enough to see that there is more."""
    ext = os.path.splitext(name or path)[1].lower()
    contents, clock = Contents(), _Clock(limits.seconds)
    try:
        if ext == ".pdf" or kind == "pdf":
            _read_pdf(path, limits, contents, clock)
        elif ext in _ZIPPED:
            check_unpacked(path)
            lines = _docx_lines(path) if ext == ".docx" else _xlsx_lines(path, limits, contents)
            contents.pages.append(_gather(lines, limits, contents, clock))
        else:
            contents.pages.append(_read_text(path, limits))
    except (Unreadable, OSError, MemoryError):
        raise
    except Exception as e:  # the libraries raise many kinds
        raise Unreadable(DAMAGED) from e
    return contents


class _Clock:
    def __init__(self, seconds: float) -> None:
        self.seconds = seconds
        self.end = time.monotonic() + seconds

    def is_up(self, contents: Contents) -> bool:
        if time.monotonic() < self.end:
            return False
        contents.notes.append(f"only a part was read, because it took longer than {self.seconds:g} seconds.")
        return True


def _gather(lines: Iterable[str], limits: Limits, contents: Contents, clock: _Clock) -> str:
    kept, size = [], 0
    for line in lines:
        kept.append(line)
        size += len(line) + 1
        if size > limits.chars + 1 or clock.is_up(contents):
            break
    return "\n".join(kept)


def check_unpacked(path: str) -> None:
    """Refuse a .docx or .xlsx that unpacks to too much. It can state a false size, so this unpacks it."""
    size = 0
    with zipfile.ZipFile(path) as archive:
        for member in archive.infolist():
            with archive.open(member) as f:
                while piece := f.read(65536):
                    size += len(piece)
                    if size > MAX_UNPACKED:
                        raise Unreadable(f"unpacks to more than {MAX_UNPACKED // 1_000_000} MB, "
                                         "so it is not read.")


def _read_text(path: str, limits: Limits) -> str:
    with open(path, "rb") as f:
        # Windows tools often save text as UTF-16, which is full of zero bytes.
        utf16 = f.read(2) in (b"\xff\xfe", b"\xfe\xff")  # byte-order mark
    with open(path, encoding="utf-16" if utf16 else "utf-8", errors="replace") as f:
        text = f.read(max(limits.chars + 1, 8192))
    if "\x00" in text[:8192]:  # real text has no NUL characters
        raise Unreadable("could not be read: it holds no text.")
    return text


def _docx_lines(path: str) -> Iterator[str]:
    """Headers, then paragraphs and tables in the order they appear."""
    import docx
    from docx.table import Table

    d = docx.Document(path)
    headers: list[str] = []
    for section in d.sections:
        for p in section.header.paragraphs:
            if p.text.strip() and p.text not in headers:
                headers.append(p.text)
    yield from headers
    for block in d.iter_inner_content():
        if isinstance(block, Table):
            for row in block.rows:
                cells = [c.text.strip() for c in row.cells]
                if any(cells):
                    yield " | ".join(cells)
        elif block.text.strip():
            yield block.text


def _xlsx_lines(path: str, limits: Limits, contents: Contents) -> Iterator[str]:
    """Cell values; a formula with no saved result is shown as the formula itself."""
    import openpyxl
    from openpyxl.worksheet._read_only import ReadOnlyWorksheet

    # On opening, openpyxl looks up the size of each sheet, and reads a sheet that does not state
    # it to the end. Nothing here needs the size, and a wrong one would hide cells.
    ReadOnlyWorksheet._get_size = lambda self: None
    values = openpyxl.load_workbook(path, data_only=True, read_only=True)
    formulas = openpyxl.load_workbook(path, data_only=False, read_only=True)
    cells = 0
    try:
        for ws, wf in zip(values.worksheets, formulas.worksheets, strict=False):
            yield f"# sheet: {ws.title}"
            for row, frow in zip(ws.iter_rows(values_only=True), wf.iter_rows(values_only=True),
                                 strict=False):
                vals = []
                for v, f in zip(row, frow, strict=False):
                    if v is None and isinstance(f, str) and f.startswith("="):
                        v = f"{f} (not calculated)"
                    vals.append("" if v is None else str(v))
                if any(v.strip() for v in vals):
                    yield " | ".join(vals)
                cells += len(vals)
                if cells >= limits.cells:
                    contents.notes.append(f"only the first {limits.cells:,} cells were read.")
                    return
    finally:
        values.close()
        formulas.close()


def _read_pdf(path: str, limits: Limits, contents: Contents, clock: _Clock) -> None:
    from pypdf import PdfReader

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


def _pictures(path: str, pages: list[int], jpg_quality: int = 82, max_side: int = 1400) -> dict[int, str]:
    """The given pages (counted from 0) as JPEG, in base64."""
    import pypdfium2 as pdfium

    out: dict[int, str] = {}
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
                out[i] = base64.b64encode(buf.getvalue()).decode()
                page.close()
        finally:
            doc.close()
    return out
