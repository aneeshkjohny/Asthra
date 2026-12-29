"""App-wide settings that are changed in the app. The others come from the environment (config.py)."""
from .. import database as db


def get(key: str) -> str | None:
    row = db.get_one("SELECT value FROM app_settings WHERE key=?", (key,))
    return row["value"] if row else None


def put(key: str, value: str) -> None:
    db.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES (?,?)", (key, value))


def delete(key: str) -> None:
    db.execute("DELETE FROM app_settings WHERE key=?", (key,))
