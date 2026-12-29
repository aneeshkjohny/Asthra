"""Each file is read once, within limits, and what was read goes when the file goes."""
import io
import struct
import zipfile

import openpyxl
import pytest
from conftest import make_pdf, new_chat, sse_events

SCANNED = "Words read from a scanned page, enough of them to count as text."


def attach(client, name, data):
    reply = client.post("/api/upload", files={"file": (name, data, "application/octet-stream")})
    assert reply.status_code == 200, reply.text
    return reply.json()


def ask(client, chat, *attachments):
    message = {"role": "user", "content": "read", "attachments": list(attachments)}
    events = sse_events(client.post("/api/chat", json={
        "model": "m1", "conversation_id": chat, "messages": [message]}).text)
    assert events[-1].get("done"), events
    return [e["warning"] for e in events if "warning" in e]


def ocr_calls(ollama):
    return sum(not body.get("stream", True) for body in ollama.requests)


def rows():
    from app import database

    return [r["file_id"] for r in database.get_all("SELECT file_id FROM extractions")]


def project_with(client, *files):
    project = client.post("/api/projects", json={"name": "p"}).json()["id"]
    url = f"/api/projects/{project}/files"
    return project, [client.post(url, files={"file": (name, data, "application/octet-stream")}).json()["id"]
                     for name, data in files]


def workbook(rows_, columns):
    book = openpyxl.Workbook(write_only=True)
    sheet = book.create_sheet()
    for _ in range(rows_):
        sheet.append([1] * columns)
    data = io.BytesIO()
    book.save(data)
    return data.getvalue()


def test_a_scan_is_read_once(client, ollama):
    ollama.ocr_text = SCANNED
    scan = attach(client, "scan.pdf", make_pdf(""))
    assert ocr_calls(ollama) == 0  # nothing goes to the model server before a message is sent
    for _ in range(2):
        assert ask(client, new_chat(client), scan) == []
        assert SCANNED in ollama.requests[-1]["messages"][-1]["content"]
    assert ocr_calls(ollama) == 1


def test_a_scan_in_a_project_is_read_once_for_all_its_chats(client, ollama):
    ollama.ocr_text = SCANNED
    project, _ = project_with(client, ("scan.pdf", make_pdf("")))
    for _ in range(2):
        assert ask(client, new_chat(client, project_id=project)) == []
        assert SCANNED in ollama.requests[-1]["messages"][-2]["content"]
    assert ocr_calls(ollama) == 1


def test_ocr_that_failed_is_tried_again(client, ollama):
    ollama.ocr_text, ollama.ocr_status = SCANNED, 500
    scan = attach(client, "scan.pdf", make_pdf(""))
    ask(client, new_chat(client), scan)
    assert rows() == [] and ollama.requests[-1]["messages"][-1]["images"]  # the page itself
    ollama.ocr_status = 200
    ask(client, new_chat(client), scan)
    assert SCANNED in ollama.requests[-1]["messages"][-1]["content"] and rows() == [scan["id"]]


def test_warnings_are_kept_with_the_text(client, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "MAX_EXTRACT_CHARS", 10)
    file = attach(client, "long.txt", b"x" * 50)
    first, second = ask(client, new_chat(client), file), ask(client, new_chat(client), file)
    assert first == second and "first 10 characters" in first[0]


@pytest.mark.parametrize("change", ["version", "setting"])
def test_a_file_is_read_again_when_the_result_would_differ(client, ollama, monkeypatch, change):
    from app import config
    from app.services import extraction

    file = attach(client, "a.txt", b"0123456789")
    if change == "version":
        monkeypatch.setattr(extraction, "VERSION", extraction.VERSION + 1)
        monkeypatch.setattr(extraction, "TOO_LONG", "note of the new version")
    monkeypatch.setattr(config, "MAX_EXTRACT_CHARS", 4)
    assert len(ask(client, new_chat(client), file)) == 1
    assert "0123\n" in ollama.requests[-1]["messages"][-1]["content"] and rows() == [file["id"]]


def test_what_was_read_goes_when_the_file_goes(client):
    from app import database

    file = attach(client, "a.txt", b"some text")
    chat = new_chat(client)
    ask(client, chat, file)
    project, [one, _] = project_with(client, ("b.txt", b"text b"), ("c.txt", b"text c"))
    assert len(rows()) == 3
    client.delete(f"/api/conversations/{chat}")
    assert file["id"] not in rows() and len(rows()) == 2
    client.delete(f"/api/projects/{project}/files/{one}")
    assert len(rows()) == 1
    client.delete(f"/api/projects/{project}")
    assert rows() == []
    attach(client, "d.txt", b"text d")
    client.request("DELETE", "/api/data", json={"confirm": "DELETE"})
    assert rows() == []
    database.execute("INSERT INTO extractions VALUES ('gone.txt', '', 'left behind', '[]', 1, '')")
    from app.models import extraction

    extraction.forget_missing()  # as at each start
    assert rows() == []


def test_a_large_spreadsheet_is_not_read_to_its_end(client, dirs):
    """This one is damaged at its end, and like many it does not state how large its sheet is."""
    from app import ingest

    path = dirs["root"] / "big.xlsx"
    with zipfile.ZipFile(io.BytesIO(workbook(3000, 20))) as source, zipfile.ZipFile(path, "w") as target:
        for name in source.namelist():
            data = source.read(name)
            if name == "xl/worksheets/sheet1.xml":
                assert b"<dimension" not in data
                data = data[:-200]
            target.writestr(name, data)
    limits = ingest.Limits(chars=100, scans=0)
    [text] = ingest.read(str(path), "big.xlsx", "", limits).pages
    assert text.startswith("# sheet: Sheet\n1 | 1 | 1") and 100 < len(text) < 300


@pytest.mark.parametrize("limits, note", [
    ({"pages": 2}, "first 2 pages"), ({"seconds": 0}, "longer than 0 seconds")])
def test_limits_on_a_pdf(client, dirs, limits, note):
    from app import ingest

    path = dirs["root"] / "a.pdf"
    path.write_bytes(make_pdf("one", "two", "three"))
    contents = ingest.read(str(path), "a.pdf", "pdf", ingest.Limits(chars=1000, scans=0, **limits))
    assert "three" not in "".join(contents.pages) and note in contents.notes[0]


def test_limit_on_cells(client, dirs):
    from app import ingest

    path = dirs["root"] / "a.xlsx"
    path.write_bytes(workbook(50, 10))
    contents = ingest.read(str(path), "a.xlsx", "", ingest.Limits(chars=10**6, scans=0, cells=100))
    assert contents.pages[0].count("1") <= 110 and "first 100 cells" in contents.notes[0]


def packed(size, claimed=None):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", b"A" * size)
    if claimed is None:
        return data.getvalue()
    return data.getvalue().replace(struct.pack("<I", size), struct.pack("<I", claimed))


@pytest.mark.parametrize("path", ["/api/upload", "/api/projects/{project}/files"])
def test_a_file_that_unpacks_to_too_much_is_refused(client, dirs, monkeypatch, path):
    from app import ingest

    monkeypatch.setattr(ingest, "MAX_UNPACKED", 1_000_000)
    project, _ = project_with(client)
    files = [p for p in (dirs["data"] / "uploads").rglob("*") if p.is_file()]
    for name in ("a.docx", "a.XLSX"):
        reply = client.post(path.format(project=project), files={"file": (name, packed(2_000_000), "x/y")})
        assert reply.status_code == 413 and "unpacks to more than" in reply.json()["detail"]
    assert [p for p in (dirs["data"] / "uploads").rglob("*") if p.is_file()] == files == []  # and not kept


def test_a_false_size_is_found_without_unpacking_it_all(client, dirs):
    import tracemalloc

    from app import ingest

    path = dirs["root"] / "a.docx"
    path.write_bytes(packed(50_000_000, claimed=1000))
    tracemalloc.start()
    with pytest.raises(ingest.Unreadable):
        ingest.read(str(path), "a.docx", "", ingest.Limits(chars=100, scans=0))
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert peak < 5_000_000
