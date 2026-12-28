"""Model layer (infrastructure): SQLite connection, schema, and migrations."""
import sqlite3
import threading
from contextlib import contextmanager
from typing import Any, Iterator

from . import config

_lock = threading.Lock()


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


def execute(sql: str, params: tuple = ()) -> int:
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
"""


def _migrate(c: sqlite3.Connection) -> None:
    """Idempotent, forward-only migrations for existing databases."""
    cols = [r["name"] for r in c.execute("PRAGMA table_info(messages)").fetchall()]
    if "attachments" not in cols:
        c.execute("ALTER TABLE messages ADD COLUMN attachments TEXT NOT NULL DEFAULT '[]'")
    if "tools" not in cols:
        c.execute("ALTER TABLE messages ADD COLUMN tools TEXT NOT NULL DEFAULT '[]'")
    cconv = [r["name"] for r in c.execute("PRAGMA table_info(conversations)").fetchall()]
    if "skills" not in cconv:
        c.execute("ALTER TABLE conversations ADD COLUMN skills TEXT NOT NULL DEFAULT '[]'")
    if "project_id" not in cconv:
        c.execute("ALTER TABLE conversations ADD COLUMN project_id TEXT")


def init_db() -> None:
    with _lock, connect() as c:
        c.execute("PRAGMA journal_mode = WAL")  # readers no longer block the writer
        c.executescript(SCHEMA)
        _migrate(c)
