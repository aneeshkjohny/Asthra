"""Size limits on uploads."""
import os
import zipfile

from fastapi import HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

from . import config
from .extractors import Unreadable, office


async def save_upload(file: UploadFile, path: str) -> int:
    """Copy an upload to `path` in chunks; stop with 413 as soon as it is too big. Returns its size."""
    size = 0
    with open(path, "wb") as out:
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > config.MAX_UPLOAD:
                break
            out.write(chunk)
    if size > config.MAX_UPLOAD:
        os.remove(path)
        raise HTTPException(413, f"File too large (max {config.MAX_UPLOAD_MB} MB)")
    if path.lower().endswith((".docx", ".xlsx")):
        try:
            await run_in_threadpool(office.check_unpacked, path)
        except Unreadable as e:
            os.remove(path)
            raise HTTPException(413, f"{file.filename}: {e}") from None
        except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError):
            pass  # damaged or encrypted: said when it is read
    return size
