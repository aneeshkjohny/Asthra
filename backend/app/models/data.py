"""Everything the app holds, taken as one: listed for the export, or removed."""
import os
import re
import shutil

from .. import config
from .. import database as db

# Copies of earlier data that the app made itself: before an upgrade (database.py) or a restore (backup.py).
_COPY = re.compile(r"asthra\.db\.bak-v\d+|(replaced|restoring)-\d{8}-\d{6}")


def upload_paths() -> list[str]:
    """The files attached to chats (project files are kept in their own folders)."""
    with os.scandir(config.UPLOAD_DIR) as entries:
        return sorted(e.path for e in entries if e.is_file(follow_symlinks=False))


def _remove(path: str) -> None:
    if os.path.isdir(path) and not os.path.islink(path):
        shutil.rmtree(path)
    else:
        os.remove(path)


def delete_everything() -> None:
    """Remove every chat, test run, project and uploaded file, and the copies the app made of them."""
    with db.transaction() as t:
        for table in ("messages", "conversations", "project_files", "projects", "extractions",
                      "run_results", "runs"):
            t.execute(f"DELETE FROM {table}")  # noqa: S608 - fixed table names
        for index in ("chunk_search", "message_search"):  # deleted words can stay in an index for a while
            t.execute(f"INSERT INTO {index}({index}) VALUES ('delete-all')")  # noqa: S608
    # Files go only after the database change has been committed.
    for folder in (config.PROJECT_UPLOAD_DIR, config.UPLOAD_DIR):
        for name in os.listdir(folder):
            path = os.path.join(folder, name)
            if path != config.PROJECT_UPLOAD_DIR:  # the folders themselves stay
                _remove(path)
    for name in os.listdir(config.DATA_DIR):
        if _COPY.fullmatch(name):
            _remove(os.path.join(config.DATA_DIR, name))
    db.compact()  # last: it needs free space, which the files may have been using
