"""Size limits that are enforced while data is still arriving."""
import os

from fastapi import HTTPException, UploadFile

from . import config


async def save_upload(file: UploadFile, path: str) -> int:
    """Copy an upload to `path` in chunks; stop with 413 as soon as it is too big."""
    size = 0
    with open(path, "wb") as out:
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                return size
            size += len(chunk)
            if size > config.MAX_UPLOAD:
                break
            out.write(chunk)
    os.remove(path)
    raise HTTPException(413, f"File too large (max {config.MAX_UPLOAD_MB} MB)")
