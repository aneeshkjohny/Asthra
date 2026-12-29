"""Text, code, CSV and everything else that is text inside."""
from .base import Contents, Limits, Unreadable


class Text:
    def supports(self, name: str, head: bytes) -> bool:
        return True

    def extract(self, path: str, limits: Limits) -> Contents:
        with open(path, "rb") as f:
            # Windows tools often save text as UTF-16, which is full of zero bytes.
            utf16 = f.read(2) in (b"\xff\xfe", b"\xfe\xff")  # byte-order mark
        with open(path, encoding="utf-16" if utf16 else "utf-8", errors="replace") as f:
            text = f.read(max(limits.chars + 1, 8192))
        if "\x00" in text[:8192]:  # real text has no NUL characters
            raise Unreadable("could not be read: it holds no text.")
        return Contents([text])
