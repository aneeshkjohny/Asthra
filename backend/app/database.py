"""Model layer (infrastructure): SQLite connection, schema, and migrations."""
import os
import sqlite3
import threading
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import Any

from . import config

_lock = threading.Lock()
Error = sqlite3.Error  # for callers that only need to know the database failed


def lock() -> threading.Lock:
    """Process-wide write lock around SQLite (single-writer safety)."""
    return _lock


@contextmanager
def connect():
    """One connection: commits on success, rolls back on error, always closes."""
    c = sqlite3.connect(config.DB_PATH, timeout=10)
    try:
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys = ON")
        with c:
            yield c
    finally:
        c.close()


@contextmanager
def transaction():
    """Several statements that must all succeed or all be undone."""
    with _lock, connect() as c:
        yield c


def get_all(sql: str, params: tuple = ()) -> Any:
    with _lock, connect() as c:
        return c.execute(sql, params).fetchall()


def get_one(sql: str, params: tuple = ()):
    with _lock, connect() as c:
        return c.execute(sql, params).fetchone()


def execute(sql: str, params: Sequence[Any] = ()) -> int:
    with _lock, connect() as c:
        cur = c.execute(sql, params)
        return cur.rowcount


def execute_many(sql: str, rows: Iterator[tuple]) -> None:
    with _lock, connect() as c:
        c.executemany(sql, rows)


SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    model TEXT NOT NULL,
    settings TEXT NOT NULL DEFAULT '{}',
    skills TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    thinking TEXT,
    images TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_messages_conv ON messages(conversation_id, created_at);
CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    system_prompt TEXT NOT NULL DEFAULT '',
    default_skills TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS project_files (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    filename TEXT NOT NULL,
    name TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'file',
    mime TEXT NOT NULL DEFAULT '',
    size INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_project_files ON project_files(project_id);
CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


def _columns(c: sqlite3.Connection, table: str) -> list:
    return [r["name"] for r in c.execute(f"PRAGMA table_info({table})").fetchall()]


def _m001_add_columns(c: sqlite3.Connection) -> None:
    """Columns added after the first release (safe on databases that already have them)."""
    wanted = [
        ("messages", "attachments", "TEXT NOT NULL DEFAULT '[]'"),
        ("messages", "tools", "TEXT NOT NULL DEFAULT '[]'"),
        ("conversations", "skills", "TEXT NOT NULL DEFAULT '[]'"),
        ("conversations", "project_id", "TEXT"),
    ]
    for table, column, ddl in wanted:
        if column not in _columns(c, table):
            c.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


def _m002_remove_orphans(c: sqlite3.Connection) -> None:
    """Rows left behind while foreign keys were off. They are not visible in the app."""
    c.execute("DELETE FROM messages WHERE conversation_id NOT IN (SELECT id FROM conversations)")
    c.execute("DELETE FROM project_files WHERE project_id NOT IN (SELECT id FROM projects)")


def _m003_extractions(c: sqlite3.Connection) -> None:
    """The text of attached files, so that each is read once (models/extraction.py)."""
    c.execute("CREATE TABLE extractions (file_id TEXT PRIMARY KEY, extractor TEXT NOT NULL,"
              " text TEXT NOT NULL, notes TEXT NOT NULL, readable INTEGER NOT NULL,"
              " created_at TEXT NOT NULL)")


def _m004_message_search(c: sqlite3.Connection) -> None:
    """An index for the search in chats. It holds pieces of three characters, not words: that also
    finds parts of words, and works for languages that are written without spaces.
    """
    # The index needs a number for each message, and VACUUM may change the one that SQLite gives.
    c.execute("ALTER TABLE messages ADD COLUMN search_id INTEGER")
    c.execute("UPDATE messages SET search_id = rowid")
    c.execute("CREATE UNIQUE INDEX idx_messages_search ON messages(search_id)")
    c.execute("CREATE VIRTUAL TABLE message_search USING fts5("
              "content, content='messages', content_rowid='search_id', tokenize='trigram')")
    c.execute("INSERT INTO message_search(message_search) VALUES ('rebuild')")
    c.execute("CREATE TRIGGER message_added AFTER INSERT ON messages BEGIN"
              " UPDATE messages SET search_id = (SELECT coalesce(max(search_id), 0) + 1 FROM messages)"
              " WHERE id = new.id;"
              " INSERT INTO message_search(rowid, content)"
              " SELECT search_id, content FROM messages WHERE id = new.id; END")
    c.execute("CREATE TRIGGER message_removed AFTER DELETE ON messages BEGIN"
              " INSERT INTO message_search(message_search, rowid, content)"
              " VALUES ('delete', old.search_id, old.content); END")


def _m005_chunks(c: sqlite3.Connection) -> None:
    """The text of files in pieces, to give the model those that match a question."""
    c.execute("ALTER TABLE extractions ADD COLUMN complete INTEGER NOT NULL DEFAULT 1")
    c.execute("ALTER TABLE messages ADD COLUMN sources TEXT NOT NULL DEFAULT '[]'")
    c.execute("CREATE TABLE chunks (id INTEGER PRIMARY KEY, file_id TEXT NOT NULL"
              " REFERENCES extractions(file_id) ON DELETE CASCADE, page INTEGER, text TEXT NOT NULL)")
    c.execute("CREATE INDEX idx_chunks_file ON chunks(file_id)")
    # Filled by extraction.put(), a file at a time: a trigger would be much slower.
    c.execute("CREATE VIRTUAL TABLE chunk_search USING fts5("
              "text, content='chunks', content_rowid='id', tokenize='trigram')")
    c.execute("CREATE TRIGGER chunk_removed AFTER DELETE ON chunks BEGIN"
              " INSERT INTO chunk_search(chunk_search, rowid, text) VALUES ('delete', old.id, old.text); END")


def _m006_runs(c: sqlite3.Connection) -> None:
    """The tests in the playground. Several models can get the same input."""
    c.execute("CREATE TABLE runs (id TEXT PRIMARY KEY, task TEXT NOT NULL, title TEXT NOT NULL,"
              " input TEXT NOT NULL, settings TEXT NOT NULL, created_at TEXT NOT NULL)")
    c.execute("CREATE TABLE run_results (id TEXT PRIMARY KEY, run_id TEXT NOT NULL"
              " REFERENCES runs(id) ON DELETE CASCADE, model TEXT NOT NULL, content TEXT NOT NULL,"
              " stats TEXT NOT NULL, created_at TEXT NOT NULL)")
    c.execute("CREATE INDEX idx_run_results ON run_results(run_id)")


# Append only. Never edit or reorder a migration that has been released.
MIGRATIONS = [_m001_add_columns, _m002_remove_orphans, _m003_extractions, _m004_message_search,
              _m005_chunks, _m006_runs]


def _backup(version: int) -> None:
    source = sqlite3.connect(config.DB_PATH)
    target = sqlite3.connect(f"{config.DB_PATH}.bak-v{version}")
    try:
        source.backup(target)
    finally:
        source.close()
        target.close()


def compact() -> None:
    """Rewrite the database without its deleted rows, and empty the write-ahead log."""
    with _lock:
        c = sqlite3.connect(config.DB_PATH, timeout=10, isolation_level=None)  # VACUUM: no transaction
        try:
            c.execute("VACUUM")
            c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        finally:
            c.close()


def init_db() -> None:
    """Create missing tables, then run pending migrations, each in its own transaction."""
    with _lock:
        existed = os.path.exists(config.DB_PATH)
        with connect() as c:
            version = c.execute("PRAGMA user_version").fetchone()[0]
        if existed and version < len(MIGRATIONS):
            _backup(version)
        with connect() as c:
            c.execute("PRAGMA journal_mode = WAL")  # readers no longer block the writer
            c.executescript(SCHEMA)
        for number, migration in enumerate(MIGRATIONS[version:], start=version + 1):
            with connect() as c:
                c.execute("BEGIN IMMEDIATE")
                migration(c)
                c.execute(f"PRAGMA user_version = {number}")
