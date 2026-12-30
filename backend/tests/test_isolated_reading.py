"""Files are read by a process of their own: a parser that hangs or crashes does not stop the app."""
import asyncio
import os
import subprocess
import sys
import threading
import time

import pytest
from conftest import make_pdf, new_chat, saved, send, texts


@pytest.fixture()
def parser(client, monkeypatch):
    """parser(code) replaces the process that reads files with one that runs this."""
    from app.extractors import isolated

    def replace(code, seconds=60):
        monkeypatch.setattr(isolated, "COMMAND", [sys.executable, "-c", code])
        monkeypatch.setattr(isolated, "KILL_AFTER", seconds)

    return replace


def attach(client, name="a.pdf", data=None):
    file = client.post("/api/upload", files={"file": (name, data or make_pdf("The words."), "x/y")})
    assert file.status_code == 200
    return file.json()


def running(process_id):
    try:
        os.kill(process_id, 0)
    except ProcessLookupError:
        return False
    return True


def test_a_parser_that_hangs_is_killed_and_reported(client, parser, tmp_path):
    marker = tmp_path / "pid"
    parser(f"import os, time; open({str(marker)!r}, 'w').write(str(os.getpid())); time.sleep(60)", seconds=1)
    begin = time.monotonic()
    events = send(client, attachments=[attach(client)])
    assert texts(events, "warning") == ["a.pdf: took too long to read, so that was given up."]
    assert events[-1]["type"] == "done" and time.monotonic() - begin < 10
    assert not running(int(marker.read_text()))


@pytest.mark.parametrize("code", ["import os; os.abort()", "raise SystemExit(3)", "print('not an answer')"])
def test_a_parser_that_crashes_does_not_stop_the_app(client, parser, code):
    parser(code)
    events = send(client, attachments=[attach(client)])
    assert texts(events, "warning") == ["a.pdf: could not be read. It may be damaged or password-protected."]
    assert events[-1]["type"] == "done" and client.get("/api/health").status_code == 200


def test_stopping_the_reply_ends_the_parser(client, parser, monkeypatch, tmp_path):
    from app.services import extraction

    file, chat = attach(client), new_chat(client)
    monkeypatch.setattr(extraction, "VERSION", "another")  # so that it is read again
    marker = tmp_path / "pid"
    parser(f"import os, time; open({str(marker)!r}, 'w').write(str(os.getpid())); time.sleep(60)")
    reply = threading.Thread(target=send, args=(client, chat), kwargs={"attachments": [file]})
    reply.start()
    while not (marker.exists() and marker.read_text()):
        time.sleep(0.02)
    begin = time.monotonic()
    assert client.post(f"/api/conversations/{chat}/stop").json() == {"stopped": True}
    assert time.monotonic() - begin < 2 and not running(int(marker.read_text()))
    reply.join()
    assert saved(client, chat) == [("user", "hi")]


def test_what_is_read_survives_the_way_back(client, tmp_path):
    """Text in any script, and pictures of pages without text."""
    from app.extractors import Limits, isolated

    (tmp_path / "a.txt").write_text("“ഹലോ” \N{GRINNING FACE} \x01\n", encoding="utf-8")
    page = "A page with quite enough words on it to count as text."
    (tmp_path / "scan.pdf").write_bytes(make_pdf(page, ""))
    limits = Limits(chars=1000, scans=2)
    contents = asyncio.run(isolated.read(str(tmp_path / "a.txt"), "a.txt", limits))
    assert contents.pages == ["“ഹലോ” \N{GRINNING FACE} \x01\n"]
    contents = asyncio.run(isolated.read(str(tmp_path / "scan.pdf"), "scan.pdf", limits))
    assert len(contents.pages) == 2 and list(contents.scans) == [1] and contents.scans[1].startswith("/9j/")


def test_a_file_that_cannot_be_opened_is_not_called_damaged(client, tmp_path):
    from app.extractors import Limits, isolated

    with pytest.raises(OSError, match="FileNotFoundError"):
        asyncio.run(isolated.read(str(tmp_path / "gone.txt"), "gone.txt", Limits(chars=10, scans=0)))


@pytest.mark.skipif(sys.platform != "linux", reason="other systems do not enforce this limit")
def test_the_parser_cannot_use_all_the_memory(client):
    from app import isolation

    code = ("from app.extractors import worker; from app.isolation import limit_resources; "
            "limit_resources(60, worker.MEMORY); bytearray(3 * 1024 ** 3)")
    result = subprocess.run([sys.executable, "-c", code], cwd=isolation.BACKEND,  # noqa: S603 - our own code
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 1 and "MemoryError" in result.stderr


@pytest.mark.parametrize("name, head, reader", [
    ("a.pdf", b"", "Pdf"), ("scan", b"%PDF-1.7\n", "Pdf"), ("a.DOCX", b"PK\x03\x04", "Word"),
    ("a.xlsx", b"PK\x03\x04", "Excel"), ("a.py", b"import os", "Text"), ("notes", b"", "Text")])
def test_which_extractor_reads_a_file(client, name, head, reader):
    from app import extractors

    assert type(extractors.find(name, head)).__name__ == reader
