"""Word and Excel files, which are zip archives of XML."""
import zipfile
from collections.abc import Iterator

from .base import Contents, Limits, Unreadable, gather

MAX_UNPACKED = 200_000_000  # bytes. A long document has a few million.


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


class Word:
    """Headers, then paragraphs and tables in the order they appear."""
    def supports(self, name: str, head: bytes) -> bool:
        return name.endswith(".docx")

    def extract(self, path: str, limits: Limits) -> Contents:
        check_unpacked(path)
        contents = Contents()
        gather(_docx_lines(path), limits, contents)
        return contents


class Excel:
    """The rows of each sheet. A formula with no saved result is shown as the formula itself."""
    def supports(self, name: str, head: bytes) -> bool:
        return name.endswith(".xlsx")

    def extract(self, path: str, limits: Limits) -> Contents:
        check_unpacked(path)
        contents = Contents()
        gather(_xlsx_lines(path, limits, contents), limits, contents)
        return contents


def _docx_lines(path: str) -> Iterator[str]:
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
