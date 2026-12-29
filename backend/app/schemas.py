"""Pydantic request schemas shared across controllers."""
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    system: str | None = None
    temperature: float | None = Field(None, ge=0, le=2)
    max_tokens: int | None = Field(None, ge=0, le=1_000_000)
    think: bool | None = None


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = ""
    attachments: list[dict[str, Any]] | None = None
    images: list[str] | None = None


class ChatRequest(BaseModel):
    model: str = Field(min_length=1)
    messages: list[ChatMessage] = Field(min_length=1)
    system: str | None = None
    temperature: float = Field(0.7, ge=0, le=2)
    max_tokens: int | None = Field(None, ge=0)
    think: bool = False
    tools: bool = False  # enable the local tool-calling loop
    conversation_id: str | None = None
    regenerate: bool = False  # redo the last reply: the user's message is already saved


class ConversationCreate(BaseModel):
    title: str = "New chat"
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
    role: Literal["user", "assistant"]
    content: str
    images: list[str] = []                  # legacy (image names)
    attachments: list[dict[str, Any]] = []  # rich attachments
    thinking: str | None = None


class ModelServer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: str = Field(max_length=2000)


class DeleteEverything(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm: Literal["DELETE"]


class PersistIn(BaseModel):
    conversation_id: str = Field(min_length=1)
    content: str = ""
    thinking: str | None = None
    tools: list[dict[str, Any]] | None = None
    replace_last: bool = False  # this reply replaces the previous assistant reply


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
