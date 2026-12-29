"""Makes the files that the cases are about. Everything in them is made up, and the same every time."""
import os
import random
from typing import Any

PAGES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pages")  # pictures of pages, for OCR


def make(spec: dict[str, Any], folder: str) -> str:
    """Write the file that a case describes, and give its path."""
    path = os.path.join(folder, spec["name"])
    kind = os.path.splitext(path)[1]
    if "picture" in spec:
        _scan(path, os.path.join(PAGES, spec["picture"] + ".jpg"))
    elif kind == ".pdf":
        with open(path, "wb") as f:
            f.write(pdf(*(_handbook(spec) if "handbook" in spec else spec["pages"])))
    elif kind == ".xlsx":
        _xlsx(path, {"Orders": _orders(spec)} if "orders" in spec else spec["sheets"])
    elif kind == ".docx":
        _docx(path, spec["blocks"])
    else:
        with open(path, "w", encoding="utf-8") as f:
            f.write(_diary(spec) if "diary" in spec else spec["text"])
    return path


def pdf(*pages: str) -> bytes:
    """A PDF with this text on each page, line by line. A page without text is like a scan."""
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(len(pages)))
    objects = ["<< /Type /Catalog /Pages 2 0 R >>",
               f"<< /Type /Pages /Count {len(pages)} /Kids [{kids}] >>",
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    for i, text in enumerate(pages):
        escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        shown = " T* ".join(f"({line}) Tj" for line in escaped.split("\n"))
        content = f"BT /F1 12 Tf 14 TL 72 720 Td {shown} ET"
        objects += [f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {5 + 2 * i} 0 R "
                    "/Resources << /Font << /F1 3 0 R >> >> >>",
                    f"<< /Length {len(content)} >>\nstream\n{content}\nendstream"]
    out, starts = "%PDF-1.4\n", []
    for number, body in enumerate(objects, start=1):
        starts.append(len(out))
        out += f"{number} 0 obj\n{body}\nendobj\n"
    table = "".join(f"{start:010} 00000 n \n" for start in starts)
    out += (f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n{table}"
            f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{len(out)}\n%%EOF\n")
    return out.encode("ascii")


def _scan(path: str, picture: str) -> None:
    from PIL import Image

    with Image.open(picture) as image:
        image.save(path, "PDF", resolution=100)


def _xlsx(path: str, sheets: dict[str, list[list[Any]]]) -> None:
    import openpyxl

    book = openpyxl.Workbook()
    book.remove(book.worksheets[0])
    for title, rows in sheets.items():
        sheet = book.create_sheet(title)
        for row in rows:
            sheet.append(row)
    book.save(path)


def _docx(path: str, blocks: list[str | list[list[str]]]) -> None:
    """A text is a paragraph, and a list of rows is a table."""
    import docx

    document = docx.Document()
    for block in blocks:
        if isinstance(block, str):
            document.add_paragraph(block)
        else:
            table = document.add_table(len(block), len(block[0]))
            for r, row in enumerate(block):
                for c, text in enumerate(row):
                    table.cell(r, c).text = text
    document.save(path)


# --- long files: "plant" puts a fact on a page, or in a row or entry, between others like it ---

_ROOMS = ["archive", "boiler room", "canteen", "cloakroom", "courtyard", "darkroom", "foyer", "greenhouse",
          "kitchen", "laundry", "library", "loading bay", "map room", "music room", "pantry", "reading room",
          "roof terrace", "server room", "stairwell", "storeroom", "studio", "tool shed", "washroom",
          "workshop"]
_TASKS = ["check the windows", "empty the bins", "note the temperature", "sweep the floor", "test the alarm",
          "water the plants", "wipe the tables", "lock the cupboards", "count the chairs", "air the room"]
_WHO = ["the caretaker", "the evening shift", "the front desk", "the morning shift", "a volunteer"]


def _handbook(spec: dict[str, Any]) -> list[str]:
    """A handbook with one room per page. `handbook` is the number of pages."""
    rng, pages = random.Random(spec["name"]), []  # noqa: S311 - only has to be the same every time
    for number in range(1, spec["handbook"] + 1):
        room = f"{_ROOMS[(number * 7) % len(_ROOMS)]} {'ABCDEFGHIJ'[number // len(_ROOMS)]}"
        lines = [f"Building handbook, page {number}. The {room}"]
        for _ in range(12):
            lines.append(f"{rng.choice(_WHO).capitalize()} must {rng.choice(_TASKS)} in the {room} "
                         f"at {rng.randint(6, 21)}:{rng.choice(['00', '15', '30', '45'])}.")
        if fact := spec["plant"].get(str(number)):
            lines.insert(7, fact)
        pages.append("\n".join(lines))
    return pages


def _orders(spec: dict[str, Any]) -> list[list[Any]]:
    """A sheet with this many orders."""
    rng = random.Random(spec["name"])  # noqa: S311
    rows: list[list[Any]] = [["Order", "Customer", "Item", "Pieces", "City"]]
    for number in range(1, spec["orders"] + 1):
        rows.append(spec["plant"].get(str(number)) or [
            f"OR-{10000 + number}", f"Customer {rng.randint(100, 999)}",
            rng.choice(["lamp", "chair", "desk", "shelf", "rug", "clock", "vase"]), rng.randint(1, 90),
            rng.choice(["Northport", "Easton", "Westbrook", "Southgate", "Midvale"])])
    return rows


def _diary(spec: dict[str, Any]) -> str:
    """A diary with this many entries."""
    rng, entries = random.Random(spec["name"]), []  # noqa: S311
    for day in range(1, spec["diary"] + 1):
        weather = rng.choice(["Rain all day", "Clear and cold", "Fog until noon", "Warm, with a light wind"])
        text = (f"{weather}. We walked {rng.randint(4, 27)} km and slept near a {rng.choice(_ROOMS)}. "
                f"{rng.choice(['Soup', 'Rice', 'Bread and cheese', 'Beans'])} for dinner.")
        entries.append(f"Day {day}\n{spec['plant'].get(str(day), text)}")
    return "\n\n".join(entries)
