"""What the app needs from a model server."""
from collections.abc import AsyncGenerator, Callable
from dataclasses import dataclass, field
from typing import Any, BinaryIO, Protocol


class Unavailable(Exception):
    """The server gave no usable answer. The text says why, in words for the reader."""


@dataclass(frozen=True)
class Model:
    name: str
    size: int
    family: str
    parameter_size: str
    quantization: str
    capabilities: list[str]  # in Ollama's words, and "ocr" if it only reads pages
    changed: bool  # not the build that models.json describes
    program: str = "ollama"  # what runs it: this, or "onnx"


@dataclass(frozen=True)
class Details:
    context_length: int | None = None  # the longest it was made for, in tokens
    capabilities: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Request:
    """One question to a model. Messages and tools are in the form Ollama uses."""
    model: str
    messages: list[dict[str, Any]]
    temperature: float
    context: int  # tokens, for the prompt and the reply together
    max_tokens: int | None = None
    think: bool = False
    tools: list[dict[str, Any]] = field(default_factory=list)
    form: dict[str, Any] | None = None  # a JSON schema that the reply has to follow
    truncate: bool = False  # if the prompt is too long, drop its oldest messages, without saying so


class TooLong(Exception):
    """The prompt does not fit into the context, and was not to be truncated."""
    def __init__(self, tokens: int) -> None:
        super().__init__(tokens)
        self.tokens = tokens  # as counted by the model server


@dataclass(frozen=True)
class Usage:
    total_ns: int = 0
    reply_tokens: int = 0
    reply_ns: int = 0
    prompt_tokens: int = 0

    def __add__(self, other: "Usage") -> "Usage":
        return Usage(self.total_ns + other.total_ns, self.reply_tokens + other.reply_tokens,
                     self.reply_ns + other.reply_ns, self.prompt_tokens + other.prompt_tokens)


# What a model answers, in the order it arrives. The last event is one Done or one Failed.
@dataclass(frozen=True)
class Delta:
    content: str = ""
    thinking: str = ""


@dataclass(frozen=True)
class ToolCalls:
    calls: list[dict[str, Any]]  # complete, and in the form in which they are sent back


@dataclass(frozen=True)
class Done:
    reason: str
    usage: Usage


@dataclass(frozen=True)
class Failed:
    message: str
    code: str
    status: int | None = None


Event = Delta | ToolCalls | Done | Failed
Report = Callable[[int, int], None]  # how many bytes have arrived, and of how many


class Provider(Protocol):
    address: str

    async def version(self, timeout: float) -> str | None:
        """What the server says its version is, if it says so."""

    async def list_models(self, timeout: float) -> list[Model]:
        """The models that may be used."""

    def stream_chat(self, request: Request) -> AsyncGenerator[Event]:
        """One reply. A lost connection is a Failed event too, not an exception."""

    async def ocr(self, image_b64: str) -> str:
        """The text in the picture of a page, read by the OCR model. Empty if it cannot read it."""

    async def details(self, model: str) -> Details:
        """What the server knows about a model. Empty if it does not say."""

    async def make_room(self, model: str) -> None:
        """Have the other models leave the graphics card, so that this one can have all of it. Never fails."""

    async def leave_the_card(self) -> None:
        """Have the models that Asthra used leave the graphics card, for another program. Never fails."""

    def is_cloud_model(self, name: str) -> bool:
        """Whether the model of this name would run on somebody else's computers."""

    async def pull(self, name: str, report: Report) -> None:
        """Have the server download a model. Unavailable says why it could not."""

    async def add_file(self, name: str, file: BinaryIO, size: int, sha256: str, report: Report) -> None:
        """Give the server a model from a GGUF file."""

    async def remove(self, name: str) -> bool:
        """Delete a model from the server. False if it was not there."""
