"""The names and shapes of the parts of a model, from the start of its file: GGUF or safetensors.

They tell what kind of model it is, whatever it is called. The files come from strangers.
"""
import json
import struct

START = 2 * 1024 * 1024  # bytes that are enough for models that make pictures
Shapes = dict[str, list[int]]

_SIZES = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}  # of GGUF's numbers, in bytes
_TEXT, _LIST = 8, 9


class _Gguf:
    def __init__(self, data: bytes) -> None:
        self.data, self.at = data, 8

    def numbers(self, form: str) -> tuple[int, ...]:
        found = struct.unpack_from(f"<{form}", self.data, self.at)
        self.at += struct.calcsize(f"<{form}")
        return found

    def text(self) -> str:
        [length] = self.numbers("Q")
        self.at += length
        return self.data[self.at - length:self.at].decode()

    def skip(self, kind: int) -> None:
        if kind == _TEXT:
            self.text()
        elif kind == _LIST:
            of, count = self.numbers("IQ")
            if of in _SIZES:
                self.at += _SIZES[of] * count
                return
            for _ in range(count):
                self.skip(of)
        else:
            self.at += _SIZES[kind]

    def shapes(self) -> Shapes:
        parts, notes = self.numbers("QQ")
        for _ in range(notes):
            self.text()
            self.skip(*self.numbers("I"))
        found = {}
        for _ in range(parts):
            name = self.text()
            [dimensions] = self.numbers("I")
            found[name] = list(reversed(self.numbers(f"{min(dimensions, 99)}Q")))
            self.numbers("IQ")  # how its numbers are written, and where
        return found


def _safetensors(data: bytes) -> Shapes:
    [length] = struct.unpack_from("<Q", data)
    parts = json.loads(data[8:8 + length])
    return {name: list(part["shape"]) for name, part in parts.items() if name != "__metadata__"}


def shapes(start: bytes) -> Shapes:
    """Nothing if it is something else, or if these bytes do not reach to its end."""
    try:
        return _Gguf(start).shapes() if start.startswith(b"GGUF") else _safetensors(start)
    except (struct.error, ValueError, LookupError, TypeError, AttributeError, OverflowError, RecursionError):
        return {}
