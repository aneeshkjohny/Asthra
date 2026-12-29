"""Only the owner of the data folder can read what is in it."""
import os
import stat

import pytest
from conftest import new_chat, running_app

pytestmark = pytest.mark.skipif(os.name == "nt", reason="Windows has no such modes")


def mode(path):
    return stat.S_IMODE(os.stat(path).st_mode)


def test_the_data_is_private_after_startup(dirs):
    data = dirs["data"]
    project = data / "uploads" / "projects" / "p1"
    project.mkdir(parents=True, mode=0o755)
    readable = [data / "uploads" / "old.txt", project / "notes.txt", data / "asthra.db.bak-v0"]
    for path in readable:
        path.write_text("from before")
        path.chmod(0o644)
    data.chmod(0o755)
    outside = dirs["root"] / "outside.txt"
    outside.write_text("not the app's")
    outside.chmod(0o644)
    (data / "uploads" / "link.txt").symlink_to(outside)
    (data / "other.txt").write_text("not the app's")  # the default data folder also holds the code
    (data / "other.txt").chmod(0o644)

    with running_app() as client:
        new_chat(client)
        for folder in (data, data / "uploads", project.parent, project):
            assert mode(folder) == 0o700, folder
        for path in (*readable, *data.glob("asthra.db*")):
            assert mode(path) == 0o600, path
    assert mode(outside) == 0o644 and mode(data / "other.txt") == 0o644


def test_a_data_folder_behind_a_link_is_private_too(dirs, monkeypatch):
    real = dirs["root"] / "elsewhere"
    (real / "uploads").mkdir(parents=True, mode=0o755)
    dirs["data"].symlink_to(real)
    with running_app():
        assert mode(real) == mode(real / "uploads") == 0o700 and mode(real / "asthra.db") == 0o600


def test_what_the_server_writes_later_is_private(client, dirs, no_real_server):
    from app import main

    before = os.umask(0o022)
    try:
        main.run()
        upload = client.post("/api/upload", files={"file": ("a.txt", b"words", "text/plain")}).json()
        project = client.post("/api/projects", json={"name": "P"}).json()["id"]
        client.post(f"/api/projects/{project}/files", files={"file": ("n.txt", b"n", "text/plain")})
    finally:
        os.umask(before)
    uploads = dirs["data"] / "uploads"
    assert mode(uploads / upload["id"]) == 0o600
    [saved] = (uploads / "projects" / project).iterdir()
    assert mode(saved.parent) == 0o700 and mode(saved) == 0o600


def test_a_folder_that_cannot_be_changed_is_reported_not_fatal(dirs, monkeypatch, caplog):
    def refuse(*args, **kwargs):
        raise PermissionError("not yours")

    monkeypatch.setattr(os, "chmod", refuse)
    dirs["data"].mkdir(mode=0o755)
    with running_app() as client:
        assert client.get("/api/health").status_code == 200
    said = [r.getMessage() for r in caplog.records if r.name == "asthra" and "private" in r.getMessage()]
    assert len(said) == 1 and str(dirs["data"]) not in said[0]
