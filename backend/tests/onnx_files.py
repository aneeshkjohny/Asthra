"""Tiny ONNX files for the tests, written by hand so that the package `onnx` is not needed.

The numbers of the fields are those of https://github.com/onnx/onnx/blob/main/onnx/onnx.proto
"""
import struct

FLOAT, INT64 = 1, 7  # types of the values
Shape = list[int | str]
Rows = list[list[float]]


def _number(value: int) -> bytes:
    value &= (1 << 64) - 1
    out = bytearray()
    while value > 127:
        out.append(value & 127 | 128)
        value >>= 7
    return bytes([*out, value])


def message(*fields: tuple[int, int | str | bytes]) -> bytes:
    """A message of protobuf: numbers as they are, and everything else with its length."""
    out = b""
    for field, value in fields:
        if isinstance(value, int):
            out += _number(field << 3) + _number(value)
        else:
            data = value.encode() if isinstance(value, str) else value
            out += _number(field << 3 | 2) + _number(len(data)) + data
    return out


def value(name: str, shape: Shape, kind: int = FLOAT) -> bytes:
    """An input or output. A size that is not fixed has a name."""
    sizes = [(1, message((1 if isinstance(size, int) else 2, size))) for size in shape]
    return message((1, name), (2, message((1, message((1, kind), (2, message(*sizes)))))))


def node(operator: str, inputs: list[str], outputs: list[str], *more: tuple[int, bytes | str]) -> bytes:
    return message(*((1, i) for i in inputs), *((2, o) for o in outputs), (4, operator), *more)


def elsewhere(name: str, path: str, size: int = 2) -> bytes:
    """Numbers that are in another file."""
    return message((1, size), (2, FLOAT), (8, name), (13, message((1, "location"), (2, path))), (14, 1))


def constant(name: str, numbers: list[int]) -> bytes:
    """A node that gives these numbers."""
    data = message((1, len(numbers)), (2, INT64), (9, b"".join(n.to_bytes(8, "little") for n in numbers)))
    return node("Constant", [], [name], (5, message((1, "value"), (5, data), (20, 4))))


def numbers(name: str, rows: Rows, size: list[int] | None = None) -> bytes:
    """A node that gives these numbers, as a list for the one picture or in this form."""
    data = message(*((1, n) for n in size or [1, len(rows), len(rows[0])]), (2, FLOAT),
                   (9, b"".join(struct.pack("<f", n) for row in rows for n in row)))
    return node("Constant", [], [name], (5, message((1, "value"), (5, data), (20, 4))))


def graph(nodes: list[bytes], inputs: list[bytes], outputs: list[bytes],
          data: tuple[bytes, ...] = ()) -> bytes:
    return message(*((1, n) for n in nodes), (2, "g"), *((5, d) for d in data),
                   *((11, i) for i in inputs), *((12, o) for o in outputs))


def model(inside: bytes, *more: tuple[int, bytes], metadata: dict[str, str] | None = None,
          version: int = 8, operators: int = 17) -> bytes:
    notes = [(14, message((1, name), (2, text))) for name, text in (metadata or {}).items()]
    return message((1, version), (7, inside), (8, message((1, ""), (2, operators))), *notes, *more)


def double() -> bytes:
    """Adds its input to itself."""
    return model(graph([node("Add", ["x", "x"], ["y"])], [value("x", [1, "n"])], [value("y", [1, "n"])]),
                 metadata={"names": "{0: 'cat'}"})


def finds(outputs: dict[str, Rows], names: str = "", size: Shape | None = None) -> bytes:
    """A model that takes a picture, and always gives these outputs."""
    return model(graph([numbers(name, rows) for name, rows in outputs.items()],
                       [value("images", [1, 3, *(size or [64, 64])])],
                       [value(name, [1, len(rows), len(rows[0])]) for name, rows in outputs.items()]),
                 metadata={"names": names} if names else None)
