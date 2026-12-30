"""What a model file says about itself, and why it cannot be used."""
from dataclasses import dataclass

NONE_HERE = "cannot be run: there is no ONNX Runtime for this computer, or for its version of Python."


class Unusable(Exception):
    """The model cannot be used. The text says why, and is written to follow its name."""


class BadPicture(Exception):
    """A picture could not be read. It has the place of the picture among those that were given."""


@dataclass(frozen=True)
class Value:
    """An input or output."""

    name: str
    shape: list[int | str | None]  # a size that is not fixed has a name, or none
    type: str  # in the words of ONNX Runtime, such as "tensor(float)"


@dataclass(frozen=True)
class About:
    inputs: list[Value]
    outputs: list[Value]
    metadata: dict[str, str]  # whatever its maker wrote down
    names: list[str]  # of the objects that it finds, if the file has them
