"""A backup holds everything and proves it is intact; restoring never deletes."""
import json
import os
import socket
import sqlite3
import subprocess
import sys
from contextlib import contextmanager

import pytest
from conftest import new_chat

SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backup.py")


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def run(command, folder, **env):
    """backend/backup.py, as a person would run it."""
    environment = {**os.environ, "ASTHRA_PORT": str(free_port()), **env}
    return subprocess.run([sys.executable, SCRIPT, command, str(folder)],  # noqa: S603 - our own script
                          capture_output=True, text=True, env=environment, timeout=60)


@contextmanager
def running_app():
    """The app, started on the test folders and stopped again."""
    for name in [m for m in sys.modules if m == "app" or m.startswith("app.")]:
        del sys.modules[name]
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app, base_url="http://localhost:8787") as client:
        yield client


def make_data():
    with running_app() as client:
        chat = new_chat(client, title="Kept")
        file = client.post("/api/upload", files={"file": ("a.txt", b"first", "text/plain")}).json()
        client.post(f"/api/conversations/{chat}/messages",
                    json={"role": "user", "content": "hello", "attachments": [file]})
    return chat, file


def replaced(dirs):
    return [p for p in dirs["data"].iterdir() if p.name.startswith(("replaced-", "restoring-"))]


def test_restoring_puts_everything_back_and_keeps_what_it_replaces(dirs, tmp_path):
    chat, file = make_data()
    backup = tmp_path / "backup"
    result = run("backup", backup)
    assert result.returncode == 0, result.stderr
    assert "private" in result.stdout and (backup.stat().st_mode & 0o077) == 0

    with running_app() as client:  # life goes on after the backup
        client.delete(f"/api/conversations/{chat}")
        new_chat(client, title="Newer")
    (dirs["skills"] / "new.md").write_text("new")

    result = run("restore", backup)
    assert result.returncode == 0, result.stderr
    with running_app() as client:
        assert [c["title"] for c in client.get("/api/conversations").json()] == ["Kept"]
        assert client.get(file["url"]).content == b"first"
    assert sorted(os.listdir(dirs["skills"])) == ["explain.md"]
    [aside] = replaced(dirs)
    assert str(aside) in result.stdout
    old = sqlite3.connect(aside / "asthra.db")
    assert old.execute("SELECT title FROM conversations").fetchall() == [("Newer",)]
    old.close()
    assert (aside / "skills" / "new.md").read_text() == "new"


def test_a_changed_byte_is_noticed_and_nothing_is_touched(dirs, tmp_path):
    make_data()
    backup = tmp_path / "backup"
    assert run("backup", backup).returncode == 0
    next((backup / "uploads").glob("*.txt")).write_bytes(b"firsT")

    result = run("restore", backup)
    assert result.returncode == 1 and "does not match" in result.stderr
    assert replaced(dirs) == []


def test_backing_up_is_fine_while_the_app_runs_but_restoring_is_not(client, dirs, tmp_path):
    backup = tmp_path / "backup"
    assert run("backup", backup).returncode == 0
    result = run("restore", backup)
    assert result.returncode == 1 and "Asthra is running" in result.stderr
    assert replaced(dirs) == []


def test_restoring_refuses_while_the_port_is_in_use(dirs, tmp_path):
    make_data()
    backup = tmp_path / "backup"
    assert run("backup", backup).returncode == 0
    with socket.socket() as busy:  # for instance a server from before this version
        busy.bind(("127.0.0.1", 0))
        busy.listen()
        result = run("restore", backup, ASTHRA_PORT=str(busy.getsockname()[1]))
    assert result.returncode == 1 and "port" in result.stderr
    assert replaced(dirs) == []


def test_backing_up_never_overwrites(dirs, tmp_path):
    make_data()
    (tmp_path / "backup").mkdir()
    (tmp_path / "backup" / "keep").write_text("x")
    result = run("backup", tmp_path / "backup")
    assert result.returncode == 1 and "not empty" in result.stderr
    assert os.listdir(tmp_path / "backup") == ["keep"]
    inside = run("backup", dirs["data"] / "uploads" / "backup")
    assert inside.returncode == 1 and "inside" in inside.stderr


@pytest.mark.parametrize("change, said", [
    (lambda manifest: manifest.update(schema_version=99), "newer version"),
    (lambda manifest: manifest["files"].update({"../outside": "0" * 64}), "not a backup"),
    (lambda manifest: manifest["files"].pop("asthra.db"), "not a backup"),
    (lambda manifest: manifest.clear(), "not a backup"),
])
def test_a_manifest_that_cannot_be_used_is_refused(dirs, tmp_path, change, said):
    make_data()
    backup = tmp_path / "backup"
    assert run("backup", backup).returncode == 0
    manifest = json.loads((backup / "manifest.json").read_text())
    change(manifest)
    (backup / "manifest.json").write_text(json.dumps(manifest))

    result = run("restore", backup)
    assert result.returncode == 1 and said in result.stderr
    assert replaced(dirs) == []
