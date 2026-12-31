"""The files that were attached to chats and given to tests: which are in use, and removing the others."""
import json
import os

from .. import config
from .. import database as db
from . import extraction


def of_messages(where: str = "", params: tuple = ()) -> set[str]:
    """Stored file names referred to by the matching messages."""
    ids: set[str] = set()
    query = f"SELECT attachments, images FROM messages {where}"  # noqa: S608 - callers pass fixed text
    for row in db.get_all(query, params):
        ids.update(a["id"] for a in json.loads(row["attachments"] or "[]") if a.get("id"))
        ids.update(json.loads(row["images"] or "[]"))  # rows from before attachments existed
    return ids


def of_runs(which: str = "1", params: tuple = ()) -> set[str]:
    """The files of the matching test runs: pictures and sounds that were given, and what was made."""
    query = ("SELECT input FROM runs"  # noqa: S608 - fixed text
             f" WHERE task IN ('picture', 'detect', 'outline', 'depth', 'transcribe') AND ({which})")
    given = [json.loads(row["input"]) for row in db.get_all(query, params)]
    made = db.get_all("SELECT content FROM run_results WHERE run_id IN"  # noqa: S608 - fixed text
                      f" (SELECT id FROM runs WHERE task IN ('draw', 'film') AND ({which}))", params)
    return ({file for g in given for file in g.get("pictures", [g.get("picture") or g.get("sound")])}
            | {json.loads(line)["file"] for row in made for line in row["content"].splitlines()})


def in_use() -> set[str]:
    return of_messages() | of_runs()


def remove_unused(ids: set[str]) -> None:
    """Remove those of the files that no message and no test run refers to any more."""
    unused = ids - in_use() if ids else ids
    extraction.forget(unused)
    for file_id in unused:
        path = os.path.join(config.UPLOAD_DIR, os.path.basename(file_id))
        if os.path.isfile(path):
            os.remove(path)
