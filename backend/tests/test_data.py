"""Everything can be taken out, everything can be removed, and old chats can expire."""
import io
import json
import logging
import zipfile

import pytest
from conftest import new_chat, running_app


def make_data(client):
    project = client.post("/api/projects", json={"name": "Trip ../plan"}).json()["id"]
    client.post(f"/api/projects/{project}/files",
                files={"file": ("notes.txt", b"project words", "text/plain")})
    upload = client.post("/api/upload", files={"file": ("a.txt", b"attached words", "text/plain")}).json()
    first = new_chat(client, title="../../First chat", project_id=project)
    client.post(f"/api/conversations/{first}/messages",
                json={"role": "user", "content": "SECRET-CANARY question", "attachments": [upload]})
    second = new_chat(client, title="Second")
    client.post(f"/api/conversations/{second}/messages", json={"role": "assistant", "content": "an answer"})
    return upload


def test_the_export_holds_every_chat_project_and_file(client):
    upload = make_data(client)
    response = client.get("/api/export")
    assert response.status_code == 200 and response.headers["content-type"] == "application/zip"
    assert "asthra-export-" in response.headers["content-disposition"]
    archive = zipfile.ZipFile(io.BytesIO(response.content))
    names = archive.namelist()
    assert all(not name.startswith("/") and ".." not in name.split("/") for name in names)

    chats = {json.loads(archive.read(name))["title"]: name.removesuffix(".json")
             for name in names if name.startswith("chats/") and name.endswith(".json")}
    assert set(chats) == {"../../First chat", "Second"}
    assert all(f"{path}.md" in names for path in chats.values())
    assert b"SECRET-CANARY question" in archive.read(chats["../../First chat"] + ".md")
    [message] = json.loads(archive.read(chats["../../First chat"] + ".json"))["messages"]
    assert archive.read(f"files/{message['attachments'][0]['id']}") == b"attached words"
    assert archive.read(f"files/{upload['id']}") == b"attached words"

    [described] = [name for name in names if name.endswith("/project.json")]
    project = json.loads(archive.read(described))
    assert project["name"] == "Trip ../plan" and [f["name"] for f in project["files"]] == ["notes.txt"]
    assert archive.read(project["files"][0]["path"]) == b"project words"


@pytest.mark.parametrize("body", [None, {}, {"confirm": "delete"}, {"confirm": "DELETE", "also": 1}])
def test_deleting_everything_needs_the_word(client, body):
    make_data(client)
    response = client.request("DELETE", "/api/data", **({} if body is None else {"json": body}))
    assert response.status_code == 422
    assert len(client.get("/api/conversations").json()) == 2


def test_deleting_everything_leaves_no_rows_files_or_copies(client, dirs):
    from app import database

    make_data(client)
    data = dirs["data"]
    (data / "asthra.db.bak-v0").write_bytes(b"a copy made before an upgrade")
    (data / "replaced-20260101-000000" / "uploads").mkdir(parents=True)
    (data / "replaced-by-me").mkdir()  # not one of the app's copies

    assert client.request("DELETE", "/api/data", json={"confirm": "DELETE"}).status_code == 200

    for table in ("conversations", "messages", "projects", "project_files"):
        assert database.get_one(f"SELECT count(*) FROM {table}")[0] == 0  # noqa: S608 - fixed names
    assert [p for p in (data / "uploads").rglob("*") if p.is_file()] == []
    assert sorted(p.name for p in data.iterdir() if p.name.startswith(("asthra.db.", "replaced"))) == [
        "replaced-by-me"]
    assert (dirs["skills"] / "explain.md").is_file()
    for name in ("asthra.db", "asthra.db-wal"):  # the text cannot be read back from the database files
        assert not (data / name).exists() or b"SECRET-CANARY" not in (data / name).read_bytes()
    assert client.post("/api/upload", files={"file": ("b.txt", b"x", "text/plain")}).status_code == 200
    assert new_chat(client)


def test_old_chats_stay_unless_a_limit_is_set(dirs, monkeypatch, caplog):
    with running_app() as client:
        upload = make_data(client)
        from app import database

        long_ago = "2020-01-01T00:00:00"
        database.execute("UPDATE conversations SET updated_at=? WHERE title LIKE '%First%'", (long_ago,))
    path = dirs["data"] / "uploads" / upload["id"]
    with running_app() as client:  # no limit is set
        assert len(client.get("/api/conversations").json()) == 2
    assert path.exists()

    monkeypatch.setenv("ASTHRA_RETENTION_DAYS", "30")
    caplog.set_level(logging.INFO)
    with running_app() as client:
        assert [c["title"] for c in client.get("/api/conversations").json()] == ["Second"]
    assert not path.exists()
    logged = [r.getMessage() for r in caplog.records if r.name == "asthra"]
    assert any(m.startswith("Removing 1 chat(s) not updated for 30 days") for m in logged)
    assert not any("First" in m for m in logged)


@pytest.fixture()
def cannot_compact(client, monkeypatch):
    """The database cannot be rewritten: the disk is full, or a backup is reading it."""
    from app import database

    def fail():
        raise database.Error("database or disk is full")

    monkeypatch.setattr(database, "compact", fail)


def test_files_are_deleted_even_if_the_database_cannot_be_compacted(client, dirs, cannot_compact):
    make_data(client)
    response = client.request("DELETE", "/api/data", json={"confirm": "DELETE"})
    assert response.status_code == 500  # the text may still be in the database file, so it is not a success
    assert client.get("/api/conversations").json() == []
    assert [p for p in (dirs["data"] / "uploads").rglob("*") if p.is_file()] == []


def test_removing_old_chats_never_stops_the_app_from_starting(client, cannot_compact):
    from app import database, retention

    make_data(client)
    database.execute("UPDATE conversations SET updated_at='2020-01-01T00:00:00'")
    retention.remove_older_than(30)
    assert client.get("/api/conversations").json() == []


def test_the_app_says_where_the_data_is_and_what_can_leave(client, dirs):
    assert client.get("/api/data").json() == {
        "database": str(dirs["data"] / "asthra.db"), "uploads": str(dirs["data"] / "uploads"),
        "model_host": "127.0.0.1", "models_on_this_computer": True,
        "cloud_models": False, "python_tool": False, "retention_days": 0}


def test_what_can_leave_follows_the_settings(dirs, ollama, monkeypatch):
    monkeypatch.setenv("OLLAMA_URL", "http://someone:hunter2@gpu.example:11434")
    monkeypatch.setenv("ASTHRA_ALLOW_CLOUD_MODELS", "1")
    monkeypatch.setenv("ASTHRA_ENABLE_PYTHON_TOOL", "1")
    monkeypatch.setenv("ASTHRA_RETENTION_DAYS", "30")
    with running_app() as client:
        response = client.get("/api/data")
    said = response.json()
    assert (said["model_host"], said["models_on_this_computer"]) == ("gpu.example", False)
    assert (said["cloud_models"], said["python_tool"], said["retention_days"]) == (True, True, 30)
    assert "hunter2" not in response.text
