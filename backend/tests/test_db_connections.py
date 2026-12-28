import sqlite3

import pytest


def test_foreign_keys_are_enforced(client):
    from app.models import message
    with pytest.raises(sqlite3.IntegrityError):
        message.add("no-such-conversation", "user", "x")


def test_database_uses_wal(client):
    from app import database
    assert database.get_one("PRAGMA journal_mode")[0] == "wal"


def test_connections_are_closed(client):
    from app import database
    with database.connect() as c:
        pass
    with pytest.raises(sqlite3.ProgrammingError):
        c.execute("SELECT 1")
