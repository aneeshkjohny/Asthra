"""A spreadsheet that defines its own XML entities is refused, like any file that cannot be read."""
import zipfile

import openpyxl
import pytest
from conftest import sse_events

MAIN = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
ENTITIES = '<!DOCTYPE x [<!ENTITY a "EXPANDED"><!ENTITY b "&a;&a;">]>'
SHARED_TYPE = ('<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-'
               'officedocument.spreadsheetml.sharedStrings+xml"/>')


def workbook(folder, where, before, text):
    """A workbook whose one cell holds `text`, kept in the cell ("inline") or in the shared table."""
    made = openpyxl.Workbook()
    made.save(folder / "empty.xlsx")
    with zipfile.ZipFile(folder / "empty.xlsx") as source:
        parts = {name: source.read(name).decode() for name in source.namelist()}
    if where == "shared":
        parts["xl/sharedStrings.xml"] = f"{before}<sst {MAIN}><si><t>{text}</t></si></sst>"
        types = parts["[Content_Types].xml"]
        parts["[Content_Types].xml"] = types.replace("</Types>", f"{SHARED_TYPE}</Types>")
        before, cell = "", '<c r="A1" t="s"><v>0</v></c>'
    else:
        cell = f'<c r="A1" t="inlineStr"><is><t>{text}</t></is></c>'
    parts["xl/worksheets/sheet1.xml"] = (
        f'{before}<worksheet {MAIN}><sheetData><row r="1">{cell}</row></sheetData></worksheet>')
    path = folder / "book.xlsx"
    with zipfile.ZipFile(path, "w") as target:
        for name, content in parts.items():
            target.writestr(name, content)
    return path


@pytest.mark.parametrize("where", ["shared", "inline"])
def test_entities_in_a_spreadsheet_are_refused(client, ollama, tmp_path, where):
    from app import ingest

    def ask(path):
        file = client.post("/api/upload", files={"file": (path.name, path.read_bytes())}).json()
        question = {"role": "user", "content": "sum it", "attachments": [file]}
        events = sse_events(client.post("/api/chat", json={"model": "m1", "messages": [question]}).text)
        assert events[-1]["done"]
        sent = ollama.requests[-1]["messages"][-1]["content"]
        return [e["warning"] for e in events if "warning" in e], sent

    warnings, sent = ask(workbook(tmp_path, where, "", "ordinary words"))
    assert warnings == [] and "ordinary words" in sent  # the same file is fine without entities
    warnings, sent = ask(workbook(tmp_path, where, ENTITIES, "&b;"))
    assert warnings == [f"book.xlsx: {ingest.DAMAGED}"] and "EXPANDED" not in sent
