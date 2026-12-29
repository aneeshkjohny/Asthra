import sqlite3

import pytest
from conftest import add_history

OLD_SCHEMA = """
CREATE TABLE conversations (id TEXT PRIMARY KEY, title TEXT NOT NULL, model TEXT NOT NULL,
    settings TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE messages (id TEXT PRIMARY KEY, conversation_id TEXT NOT NULL, role TEXT NOT NULL,
    content TEXT NOT NULL, thinking TEXT, images TEXT NOT NULL DEFAULT '[]', created_at TEXT NOT NULL);
INSERT INTO conversations VALUES ('c1','old chat','m','{}','2026-01-01','2026-01-01');
INSERT INTO messages VALUES ('m1','c1','user','hello',NULL,'[]','2026-01-01');
INSERT INTO messages VALUES ('m2','gone','user','orphan',NULL,'[]','2026-01-01');
"""


@pytest.fixture()
def old_database(dirs):
    dirs["data"].mkdir(parents=True, exist_ok=True)
    path = dirs["data"] / "asthra.db"
    c = sqlite3.connect(path)
    c.executescript(OLD_SCHEMA)
    c.close()
    return path


def test_old_database_is_upgraded_and_backed_up(old_database, client):
    from app import database
    assert database.get_one("PRAGMA user_version")[0] == len(database.MIGRATIONS)
    assert client.get("/api/conversations/c1").json()["messages"][0]["content"] == "hello"
    assert [r["id"] for r in database.get_all("SELECT id FROM messages")] == ["m1"]
    backup = sqlite3.connect(str(old_database) + ".bak-v0")
    assert backup.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 2
    backup.close()


def test_messages_from_before_the_search_index_are_found(old_database, client):
    def found(query):
        return [r["message_id"] for r in client.get("/api/search", params={"q": query}).json()]

    assert found("hello") == ["m1"] and found("orphan") == []
    [new] = add_history("c1", "hello again")
    assert found("hello") == [new, "m1"]


def test_failed_migration_changes_nothing(client, monkeypatch):
    from app import database

    def broken(c):
        c.execute("CREATE TABLE half_done (x)")
        raise RuntimeError("boom")

    before = database.get_one("PRAGMA user_version")[0]
    monkeypatch.setattr(database, "MIGRATIONS", database.MIGRATIONS + [broken])
    with pytest.raises(RuntimeError):
        database.init_db()
    assert database.get_one("PRAGMA user_version")[0] == before
    assert database.get_one("SELECT 1 FROM sqlite_master WHERE name='half_done'") is None
