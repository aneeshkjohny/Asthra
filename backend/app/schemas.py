"""Pydantic request schemas shared across controllers."""
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    system: Optional[str] = None
    temperature: Optional[float] = Field(None, ge=0, le=2)
    max_tokens: Optional[int] = Field(None, ge=0, le=1_000_000)
    think: Optional[bool] = None


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = ""
    attachments: Optional[List[Dict[str, Any]]] = None
    images: Optional[List[str]] = None


class ChatRequest(BaseModel):
    model: str = Field(min_length=1)
    messages: List[ChatMessage] = Field(min_length=1)
    system: Optional[str] = None
    temperature: float = Field(0.7, ge=0, le=2)
    max_tokens: Optional[int] = Field(None, ge=0)
    think: bool = False
    tools: bool = False  # enable the local tool-calling loop
    conversation_id: Optional[str] = None
    regenerate: bool = False  # redo the last reply: the user's message is already saved


class ConversationCreate(BaseModel):
    title: str = "New chat"
    model: str = "qwen3.8:latest"
    settings: Settings = Settings()
    skills: List[str] = []
    project_id: Optional[str] = None


class ConversationPatch(BaseModel):
    title: Optional[str] = None
    model: Optional[str] = None
    settings: Optional[Settings] = None
    skills: Optional[List[str]] = None
    project_id: Optional[str] = None  # explicit null moves the chat to General


class MessageIn(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    images: List[str] = []                  # legacy (image names)
    attachments: List[Dict[str, Any]] = []  # rich attachments
    thinking: Optional[str] = None


class PersistIn(BaseModel):
    conversation_id: str = Field(min_length=1)
    content: str = ""
    thinking: Optional[str] = None
    tools: Optional[List[Dict[str, Any]]] = None
    replace_last: bool = False  # this reply replaces the previous assistant reply


class ProjectCreate(BaseModel):
    name: str = ""
    description: str = ""
    system_prompt: str = ""
    default_skills: List[str] = []


class ProjectPatch(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    system_prompt: Optional[str] = None
    default_skills: Optional[List[str]] = None


class SkillIn(BaseModel):
    name: str = ""
    description: str = ""
    content: str = ""
