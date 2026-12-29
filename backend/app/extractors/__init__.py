"""Read the text of a file, within limits. There is one extractor for each kind of file.

The parsers of others do the work, and files come from anywhere. So the app does not call `read`
itself: `isolated.read` does it in a process of its own (worker.py), which can hang or crash alone.
Nothing here may use the app's settings or data.
"""
import os

from .base import DAMAGED, Contents, Extractor, Limits, Unreadable
from .office import Excel, Word
from .pdf import Pdf, is_thin
from .text import Text

__all__ = ["DAMAGED", "Contents", "Limits", "Unreadable", "find", "is_thin", "read", "unsupported_reason"]

EXTRACTORS: list[Extractor] = [Pdf(), Word(), Excel(), Text()]  # the first that supports a file reads it

# Binary formats we cannot read yet. Refused at upload so the model never gets noise.
UNSUPPORTED_EXTS = {".doc", ".xls", ".ppt", ".pptx", ".odt", ".ods", ".parquet"}


def unsupported_reason(filename: str) -> str:
    ext = os.path.splitext(filename or "")[1].lower()
    if ext not in UNSUPPORTED_EXTS:
        return ""
    return f"{ext} files are not supported yet. Save it as PDF, .docx, .xlsx or .csv and attach that."


def find(name: str, head: bytes) -> Extractor:
    return next(e for e in EXTRACTORS if e.supports(name.lower(), head))


def read(path: str, name: str, limits: Limits) -> Contents:
    with open(path, "rb") as f:
        head = f.read(1024)
    try:
        return find(name, head).extract(path, limits)
    except (Unreadable, OSError, MemoryError):
        raise
    except Exception as e:  # the libraries raise many kinds
        raise Unreadable(DAMAGED) from e
