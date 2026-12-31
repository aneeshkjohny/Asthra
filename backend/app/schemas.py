"""Pydantic request schemas shared across controllers."""
import random
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    system: str | None = None
    temperature: float | None = Field(None, ge=0, le=2)
    max_tokens: int | None = Field(None, ge=0, le=1_000_000)
    think: bool | None = None


class TurnIn(BaseModel):
    """A new message for a chat. The chat itself, and its settings, are what the server has saved."""
    model_config = ConfigDict(extra="forbid")
    content: str = ""
    attachments: list[dict[str, Any]] = []
    replaces: str | None = None  # an edited message: this one takes its place, and all after it goes
    regenerate: bool = False  # no new message: answer the last one again
    model: str | None = Field(None, min_length=1)  # not given: the chat's
    think: bool | None = None  # not given: the chat's setting
    tools: bool = False  # enable the local tool-calling loop

    @model_validator(mode="after")
    def _has_a_message(self) -> "TurnIn":
        if not self.regenerate and not self.content.strip() and not self.attachments:
            raise ValueError("A message needs text or a file")
        return self


class ReviewIn(BaseModel):
    """What a review looks for, and how."""
    model_config = ConfigDict(extra="forbid")
    instructions: str | None = Field(None, max_length=10_000)  # in place of the usual ones
    kinds: list[Literal["bug", "security", "speed", "clarity"]] = Field(
        ["bug", "security", "speed", "clarity"], min_length=1)
    depth: Literal["serious", "normal", "thorough"] = "normal"
    first_line: int | None = Field(None, ge=1)  # without them, all lines
    last_line: int | None = Field(None, ge=1)

    @model_validator(mode="after")
    def _begins_before_it_ends(self) -> "ReviewIn":
        if self.last_line and self.last_line < (self.first_line or 1):
            raise ValueError("The last line comes before the first one")
        return self


# The ID of an upload.
_Picture = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{32}\.(?i:png|jpe?g|webp)$")]
_Sound = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{32}\.wav$")]


class _Drawn(BaseModel):
    """How pictures or a video are made. The same seed and settings give the same ones again."""
    model_config = ConfigDict(extra="forbid")
    shape: Literal["square", "landscape", "portrait"]
    steps: int | None = Field(None, ge=1, le=100)  # without it, what is usual for the model
    seed: int = Field(default_factory=lambda: random.randrange(2 ** 31), ge=0, lt=2 ** 31)  # noqa: S311


class DrawIn(_Drawn):
    shape: Literal["square", "landscape", "portrait"] = "square"
    count: int = Field(1, ge=1, le=4)


class FilmIn(_Drawn):
    shape: Literal["square", "landscape", "portrait"] = "landscape"
    seconds: int = Field(2, ge=1, le=5)  # the models were made for no more


class HearIn(BaseModel):
    """How a sound is transcribed."""
    model_config = ConfigDict(extra="forbid")
    language: str | None = Field(None, pattern="^[a-z]{2,3}$")  # its code. Without it, the model finds out


class RunIn(BaseModel):
    """A test in the playground: one input for one model."""
    model_config = ConfigDict(extra="forbid")
    task: Literal["make", "review", "picture", "detect", "outline", "depth", "draw", "film", "transcribe"]
    model: str = Field(min_length=1)
    text: str = Field("", max_length=200_000)  # what to make or to show, the code, or the question
    picture: _Picture | None = None
    pictures: list[_Picture] | None = Field(None, min_length=1, max_length=20)  # to find objects in
    sound: _Sound | None = None
    file: str | None = Field(None, pattern=r"^[^/\\\x00-\x1f]{1,255}$")  # the name of the one with the code
    temperature: float = Field(0.2, ge=0, le=2)
    review: ReviewIn | None = None
    draw: DrawIn | None = None
    film: FilmIn | None = None
    hear: HearIn | None = None

    @model_validator(mode="after")
    def _has_what_belongs_to_its_task(self) -> "RunIn":
        if (self.review or self.file) and self.task != "review":
            raise ValueError("Only a review has these settings, or a file")
        if self.draw and self.task != "draw":
            raise ValueError("Only a test that makes pictures has these settings")
        if self.film and self.task != "film":
            raise ValueError("Only a test that makes a video has these settings")
        if self.hear and self.task != "transcribe":
            raise ValueError("Only a test with a sound has these settings")
        if self.task == "transcribe" and not self.hear:
            self.hear = HearIn()
        if self.task == "draw" and not self.draw:
            self.draw = DrawIn()
        if self.task == "film" and not self.film:
            self.film = FilmIn()
        if (self.task == "picture") != (self.picture is not None):
            raise ValueError("A test about a picture needs one, and no other test has one")
        for_onnx = self.task in ("detect", "outline", "depth")
        if for_onnx != (self.pictures is not None):
            raise ValueError("A test of an ONNX model needs pictures, and no other test has several")
        if (self.task == "transcribe") != (self.sound is not None):
            raise ValueError("A test that transcribes needs a sound, and no other test has one")
        if (for_onnx or self.sound is not None) == bool(self.text.strip()):
            raise ValueError("Every test needs a text, except that of an ONNX model, which takes none")
        return self


class ResultIn(BaseModel):
    """Another model for the input of an earlier test."""
    model_config = ConfigDict(extra="forbid")
    model: str = Field(min_length=1)


class ConversationCreate(BaseModel):
    title: str = "New Chat"
    model: str = Field(min_length=1)
    settings: Settings = Settings()
    skills: list[str] = []
    project_id: str | None = None


class ConversationPatch(BaseModel):
    title: str | None = None
    model: str | None = None
    settings: Settings | None = None
    skills: list[str] | None = None
    project_id: str | None = None  # explicit null moves the chat to General


class MessageIn(BaseModel):
    role: Literal["user"] = "user"  # replies are saved by the app itself (services/turns.py)
    content: str
    attachments: list[dict[str, Any]] = []


class ModelServer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: str = Field(max_length=2000)


class ModelDownload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(max_length=500)  # or a link


_OneLine = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200, pattern=r"^[^\r\n]*$")]


class OnnxDescription(BaseModel):
    """What a model that Asthra keeps itself does, and the names of the objects it knows."""
    model_config = ConfigDict(extra="forbid")
    does: Literal["detect", "outline", "depth"]
    names: list[_OneLine] = Field(max_length=10_000)

    @field_validator("names")
    @classmethod
    def without_empty_ones_at_the_end(cls, names: list[str]) -> list[str]:
        """Those in between stay: the place of a name says which kind of object it is for."""
        while names and not names[-1]:
            names.pop()
        return names


class DeleteEverything(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm: Literal["DELETE"]


class ProjectCreate(BaseModel):
    name: str = ""
    description: str = ""
    system_prompt: str = ""
    default_skills: list[str] = []


class ProjectPatch(BaseModel):
    name: str | None = None
    description: str | None = None
    system_prompt: str | None = None
    default_skills: list[str] | None = None


class SkillIn(BaseModel):
    name: str = ""
    description: str = ""
    content: str = ""
