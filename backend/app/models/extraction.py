"""What was read from files, by the name each is stored under. It goes when the file goes."""
import json
import os
import sqlite3
from collections.abc import Iterable
from typing import Any

from .. import config, timestamps
from .. import database as db


def get(file_id: str, extractor: str) -> sqlite3.Row | None:
    """What this extractor has read from the file, if it has."""
    return db.get_one("SELECT * FROM extractions WHERE file_id=? AND extractor=?", (file_id, extractor))


def put(file_id: str, extractor: str, text: str, notes: list[str], readable: bool, complete: bool,
        chunks: Iterable[tuple[int | None, str]]) -> None:
    """Keep the text whole, and as chunks with their page to search in."""
    with db.transaction() as t:
        t.execute("DELETE FROM extractions WHERE file_id=?", (file_id,))
        t.execute("INSERT INTO extractions (file_id, extractor, text, notes, readable, complete, created_at)"
                  " VALUES (?,?,?,?,?,?,?)", (file_id, extractor, text, json.dumps(notes), int(readable),
                                              int(complete), timestamps.now()))
        t.executemany("INSERT INTO chunks (file_id, page, text) VALUES (?,?,?)",
                      ((file_id, page, part) for page, part in chunks))
        t.execute("INSERT INTO chunk_search(rowid, text)"  # in one go, which a trigger could not do
                  " SELECT id, text FROM chunks WHERE file_id=?", (file_id,))


def search(files: dict[str, int], query: str, limit: int) -> list[dict[str, Any]]:
    """The chunks that match best, the best first. files: which ones -> only after this chunk."""
    of_files = " OR ".join(["(c.file_id = ? AND c.id > ?)"] * len(files))
    ids = ",".join("?" * len(files))
    rows = db.get_all(
        "SELECT c.* FROM chunk_search JOIN chunks c ON c.id = chunk_search.rowid"  # noqa: S608 - only marks
        f" WHERE chunk_search MATCH ? AND ({of_files})"
        # The chunks of a file are next to each other, so this spares ranking those of all other files.
        f" AND chunk_search.rowid BETWEEN (SELECT min(id) FROM chunks WHERE file_id IN ({ids}))"
        f" AND (SELECT max(id) FROM chunks WHERE file_id IN ({ids}))"
        " ORDER BY chunk_search.rank LIMIT ?",
        (query, *[value for file in files.items() for value in file], *files, *files, limit))
    return [dict(r) for r in rows]


def first(file_id: str, count: int) -> list[dict[str, Any]]:
    """The first chunks of a file."""
    return [dict(r) for r in db.get_all(
        "SELECT * FROM chunks WHERE file_id=? ORDER BY id LIMIT ?", (file_id, count))]


def count(file_id: str) -> int:
    """How many chunks the file has."""
    return db.get_one("SELECT count(*) AS n FROM chunks WHERE file_id=?", (file_id,))["n"]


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
