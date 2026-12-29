"""What was read from files, by the name each is stored under. It goes when the file goes."""
import json
import os
from collections.abc import Iterable

from .. import config, timestamps
from .. import database as db


def get(file_id: str, extractor: str) -> tuple[str, list[str], bool] | None:
    """The text, the notes and whether the file could be read, if this extractor has read it."""
    row = db.get_one("SELECT * FROM extractions WHERE file_id=? AND extractor=?", (file_id, extractor))
    return (row["text"], json.loads(row["notes"]), bool(row["readable"])) if row else None


def put(file_id: str, extractor: str, text: str, notes: list[str], readable: bool) -> None:
    db.execute("INSERT OR REPLACE INTO extractions (file_id, extractor, text, notes, readable, created_at)"
               " VALUES (?,?,?,?,?,?)",
               (file_id, extractor, text, json.dumps(notes), int(readable), timestamps.now()))


def forget(file_ids: Iterable[str]) -> None:
    with db.transaction() as t:
        for file_id in file_ids:
            t.execute("DELETE FROM extractions WHERE file_id=?", (os.path.basename(file_id),))


def forget_missing() -> None:
    """For files that were removed by other means, such as cleanup.py."""
    on_disk = {name for _, _, names in os.walk(config.UPLOAD_DIR) for name in names}
    known = {row["file_id"] for row in db.get_all("SELECT file_id FROM extractions")}
    if known - on_disk:
        forget(known - on_disk)
