"""What a turn needs from the modules in models/, which are passed to it. A test can pass others."""
from typing import Any, Protocol

Row = dict[str, Any]


class Conversations(Protocol):
    def get(self, conv_id: str) -> Row | None: ...


class Messages(Protocol):
    def list_for(self, conv_id: str) -> list[Row]: ...

    def add(self, conv_id: str, role: str, content: str, attachments: list[Row] | None = None,
            thinking: str | None = None, tools: list[Row] | None = None,
            sources: list[Row] | None = None, replace_last: bool = False,
            replaces: str | None = None) -> Row: ...

    def auto_title(self, conv_id: str, user_text: str) -> None: ...


class Projects(Protocol):
    def get(self, project_id: str) -> Row | None: ...

    def file_paths(self, project_id: str) -> list[dict[str, str]]: ...


class Skills(Protocol):
    def resolve(self, names: list[str]) -> list[str]: ...

    def extract_invocations(self, text: str) -> tuple[str, list[str]]: ...
