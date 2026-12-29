"""What the app needs from a model server."""
from dataclasses import dataclass
from typing import Protocol


class Unavailable(Exception):
    """The server gave no usable answer. The text says why, in words for the reader."""


@dataclass(frozen=True)
class Model:
    name: str
    size: int
    family: str
    parameter_size: str
    quantization: str
    capabilities: list[str]


class Provider(Protocol):
    address: str

    async def version(self, timeout: float) -> str | None:
        """What the server says its version is, if it says so."""

    async def list_models(self, timeout: float) -> list[Model]:
        """The models that may be used."""

    async def ocr(self, image_b64: str) -> str:
        """The text in the picture of a page, read by the OCR model."""

    def is_cloud_model(self, name: str) -> bool:
        """Whether the model of this name would run on somebody else's computers."""
