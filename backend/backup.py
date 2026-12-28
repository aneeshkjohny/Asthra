#!/usr/bin/env python3
"""Back up or restore Asthra's database, uploaded files and skills.

    python3 backend/backup.py backup  <folder>    write a backup into a new folder
    python3 backend/backup.py restore <folder>    put it back; what it replaces is kept

Needs only Python. A backup holds your chats and files: keep it private.
"""
import hashlib
import json
import os
import shutil
import socket
import sqlite3
import sys
from datetime import datetime

from app import config, datalock
from app.database import MIGRATIONS

MANIFEST = "manifest.json"
DATABASE = "asthra.db"
FOLDERS = {"uploads": config.UPLOAD_DIR, "skills": config.SKILLS_DIR}


class Refused(Exception):
    """Why nothing was done."""


def checksum(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def files_in(folder: str) -> list[str]:
    """Every file under `folder` except the manifest, as paths relative to it with "/"."""
    found = []
    for root, _, names in os.walk(folder):
        found += [os.path.relpath(os.path.join(root, name), folder).replace(os.sep, "/") for name in names]
    return sorted(path for path in found if path != MANIFEST)


def backup(folder: str) -> None:
    if not os.path.exists(config.DB_PATH):
        raise Refused(f"There is no database at {config.DB_PATH}, so there is nothing to back up.")
    for copied in map(os.path.realpath, FOLDERS.values()):
        if os.path.commonpath([copied, os.path.realpath(folder)]) == copied:
            raise Refused(f"{folder} is inside {copied}, which is being backed up. Choose another folder.")
    if os.path.exists(folder) and os.listdir(folder):
        raise Refused(f"{folder} is not empty. Give a new folder, so that no earlier backup is overwritten.")
    os.makedirs(folder, exist_ok=True)
    os.chmod(folder, 0o700)
    # The database first: every file it mentions is then already complete on disk.
    source = sqlite3.connect(config.DB_PATH)
    target = sqlite3.connect(os.path.join(folder, DATABASE))
    try:
        source.backup(target)  # consistent even while the app is writing
        version = target.execute("PRAGMA user_version").fetchone()[0]
    finally:
        source.close()
        target.close()
    for name, current in FOLDERS.items():
        if os.path.isdir(current):
            shutil.copytree(current, os.path.join(folder, name))
    manifest = {"schema_version": version,
                "created": datetime.now().astimezone().isoformat(timespec="seconds"),
                "files": {path: checksum(os.path.join(folder, path)) for path in files_in(folder)}}
    with open(os.path.join(folder, MANIFEST), "w", encoding="utf-8") as f:  # last: marks it complete
        json.dump(manifest, f, indent=2)


def verified(folder: str) -> dict[str, str]:
    """The backup's files and checksums, once every one of them has been checked."""
    not_a_backup = f"{folder} is not a backup"
    try:
        with open(os.path.join(folder, MANIFEST), encoding="utf-8") as f:
            manifest = json.load(f)
        files, version = dict(manifest["files"]), int(manifest["schema_version"])
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise Refused(f"{not_a_backup}: {MANIFEST} is missing or unreadable.") from e
    if DATABASE not in files:
        raise Refused(f"{not_a_backup}: it has no database.")
    if version > len(MIGRATIONS):
        raise Refused("This backup was made by a newer version of Asthra. Update Asthra first.")
    for path, expected in files.items():
        parts = path.split("/")
        if ".." in parts or os.path.isabs(path) or not (path == DATABASE or parts[0] in FOLDERS):
            raise Refused(f"{not_a_backup}: it lists {path!r}.")
        full = os.path.join(folder, *parts)
        if not os.path.isfile(full) or checksum(full) != expected:
            raise Refused(f"{path} does not match the manifest: the backup is damaged.")
    return files


def listening(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) == 0


def restore(folder: str) -> str:
    """Put the backup in `folder` back and return where the replaced data went."""
    files = verified(folder)
    if listening(config.PORT):
        raise Refused(f"Something is using port {config.PORT}. Stop Asthra first.")
    try:
        with datalock.hold(alone=True):
            return _replace(folder, files)
    except datalock.DataInUse as e:
        raise Refused(str(e)) from None


def _replace(folder: str, files: dict[str, str]) -> str:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    staged = os.path.join(config.DATA_DIR, f"restoring-{stamp}")
    aside = os.path.join(config.DATA_DIR, f"replaced-{stamp}")
    # Copy everything first, so that a full disk stops here, with the current data untouched.
    try:
        for name in FOLDERS:
            if os.path.isdir(os.path.join(folder, name)):
                os.makedirs(os.path.join(staged, name))
        for path, expected in files.items():
            copy = os.path.join(staged, *path.split("/"))
            os.makedirs(os.path.dirname(copy), exist_ok=True)
            shutil.copy2(os.path.join(folder, *path.split("/")), copy)
            if checksum(copy) != expected:
                raise OSError(f"{path} was not copied correctly")
    except OSError as e:
        shutil.rmtree(staged, ignore_errors=True)  # only the copy made just now
        raise Refused(f"Could not copy the backup ({e}). Your data is unchanged.") from e

    os.makedirs(aside, mode=0o700)
    # With its -wal and -shm files: left behind, they would be applied to the restored database.
    for name in (DATABASE, f"{DATABASE}-wal", f"{DATABASE}-shm"):
        current = os.path.join(config.DATA_DIR, name)
        if os.path.exists(current):
            os.replace(current, os.path.join(aside, name))
    os.replace(os.path.join(staged, DATABASE), config.DB_PATH)
    for name, current in FOLDERS.items():
        if os.path.isdir(os.path.join(staged, name)):  # a folder the backup lacks is left alone
            if os.path.isdir(current):
                shutil.move(current, os.path.join(aside, name))
            shutil.move(os.path.join(staged, name), current)
    os.makedirs(config.PROJECT_UPLOAD_DIR, exist_ok=True)
    shutil.rmtree(staged, ignore_errors=True)
    return aside


def main(arguments: list[str]) -> int:
    if len(arguments) != 2 or arguments[0] not in ("backup", "restore"):
        print((__doc__ or "").strip())
        return 2
    command, folder = arguments[0], os.path.abspath(os.path.expanduser(arguments[1]))
    try:
        if command == "backup":
            backup(folder)
            print(f"Backup written to {folder}\nIt holds your chats and files: keep it private.")
        else:
            aside = restore(folder)
            print(f"Restored from {folder}\nWhat it replaced is in {aside}, "
                  "which holds chats and files too: keep it private.")
    except Refused as e:
        print(f"Not done: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
