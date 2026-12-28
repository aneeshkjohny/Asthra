#!/usr/bin/env python3
"""List uploaded files that no chat refers to, and remove them if asked.

    python3 backend/cleanup.py             list them, with their total size
    python3 backend/cleanup.py --delete    remove the listed files

Only files directly in the uploads folder that are more than a day old.
Project files are never touched. Needs only Python.
"""
import os
import sys
import time

from app import config
from app.models import conversation

MIN_AGE_SECONDS = 24 * 60 * 60  # a file just attached may not have been sent yet


def unused() -> list[tuple[str, int]]:
    """The path and size of each old upload that no message refers to."""
    if not os.path.isfile(config.DB_PATH):  # without it every file would look unused
        raise SystemExit(f"Not done: there is no database at {config.DB_PATH}.")
    referred = conversation.referenced_files()
    newest = time.time() - MIN_AGE_SECONDS
    found = []
    with os.scandir(config.UPLOAD_DIR) as entries:
        for entry in entries:
            kept = entry.name.startswith(".") or entry.name in referred
            if kept or not entry.is_file(follow_symlinks=False):
                continue
            details = entry.stat(follow_symlinks=False)
            if details.st_mtime < newest:
                found.append((entry.path, details.st_size))
    return sorted(found)


def main(arguments: list[str]) -> int:
    if arguments not in ([], ["--delete"]):
        print((__doc__ or "").strip())
        return 2
    found = unused()
    if not found:
        print("Nothing to remove: every upload is referred to by a chat, or is less than a day old.")
        return 0
    for path, size in found:
        print(f"{size:>12,}  {path}")
    total = f"{len(found)} file(s), {sum(size for _, size in found):,} bytes"
    if not arguments:
        print(f"{total}. Nothing was removed: run again with --delete to remove them.")
        return 0
    for path, _ in found:
        os.remove(path)
    print(f"Removed {total}.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
