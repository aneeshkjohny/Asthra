"""A whole turn of a chat without HTTP: a fake model server, and the repositories given as arguments."""
import asyncio
import os

import pytest
from conftest import forget_app


class FakeProvider:
    """Answers each request with the next of the replies, and keeps the requests."""
    address = "http://fake"

    def __init__(self, *replies, capabilities=("completion", "tools"), context_length=8192):
        self.replies, self.requests = list(replies), []
        self.capabilities, self.context_length = list(capabilities), context_length

    async def details(self, model):
        from app.providers.base import Details

        return Details(self.context_length, self.capabilities)

    async def stream_chat(self, request):
        self.requests.append((request, list(request.messages)))
        for event in self.replies.pop(0):
            if isinstance(event, Exception):
                raise event
            yield event

    def is_cloud_model(self, name):
        return name.endswith("-cloud")


@pytest.fixture()
def service(dirs):
    """service(provider) is the chat service on a fresh database."""
    forget_app()
    from app import database
    from app.models import conversation, message, project, skills
    from app.services.chat import Chats

    database.init_db()
    return lambda provider: Chats(provider, conversation, message, project, skills)


def turn(chats, chat, content="hi", **options):
    """All events of one turn."""
    from app.schemas import TurnIn

    async def run():
        turn = await chats.start(chat, TurnIn(content=content, **options))
        return [event async for event in turn.listen()]

    return asyncio.run(run())


def words(*texts):
    from app.providers.base import Delta, Done, Usage

    return [*(Delta(text) for text in texts), Done("stop", Usage(prompt_tokens=7, reply_tokens=2))]


def test_a_whole_turn(service):
    from app import config
    from app.models import conversation, message, project
    from app.providers.base import Done, ToolCalls, Usage

    team = project.create("Team", system_prompt="Be brief.")["id"]
    chat = conversation.create("New chat", "m1", {"system": "Use British spelling."}, [], team)["id"]
    message.add(chat, "user", "What came before")
    message.add(chat, "assistant", "An earlier answer")
    sums = ToolCalls([{"function": {"name": "calculator", "arguments": {"expression": "6*7"}}}])
    provider = FakeProvider([sums, Done("stop", Usage())], words("It is ", "42."))
    os.makedirs(config.UPLOAD_DIR, exist_ok=True)
    with open(os.path.join(config.UPLOAD_DIR, "f1.txt"), "w", encoding="utf-8") as f:
        f.write("Six and seven.")
    file = {"id": "f1.txt", "name": "numbers.txt", "kind": "text"}

    events = turn(service(provider), chat, "/explain What is 6*7?", tools=True, attachments=[file])

    assert [e["type"] for e in events] == ["status", "status", "tool", "delta", "delta", "done"]
    assert events[2]["result"] == "42" and events[-1]["stats"]["prompt_eval_count"] == 7
    request, first = provider.requests[0]
    assert request.model == "m1" and request.tools
    assert first[0] == {"role": "system", "content": "Be brief.\n\nUse British spelling.\n\n"
                        "Active skills (follow these instructions for this reply):\n\n"
                        "[Skill: explain]\nExplain clearly."}
    assert [m["content"] for m in first[1:]] == [
        "What came before", "An earlier answer",
        "What is 6*7?\n\nAttached file contents:\n\n[File: numbers.txt]\nSix and seven."]
    assert [m["role"] for m in provider.requests[1][1][-2:]] == ["assistant", "tool"]
    last = message.list_for(chat)[-1]
    assert (last["role"], last["content"], last["tools"][0]["result"]) == ("assistant", "It is 42.", "42")


def test_a_prompt_that_is_too_long_is_made_shorter(service):
    from app.models import conversation, message
    from app.providers.base import TooLong

    chat = conversation.create("New chat", "m1", {}, [], None)["id"]
    for i in range(20):
        message.add(chat, "user" if i % 2 == 0 else "assistant", f"{i} " + "word " * 200)
    provider = FakeProvider([TooLong(20_000)], words("ok"), context_length=8192)
    events = turn(service(provider), chat)
    assert events[-1]["type"] == "done"
    assert len(provider.requests[1][1]) < len(provider.requests[0][1])


def test_what_cannot_be_started_changes_nothing(service, monkeypatch):
    from app import config
    from app.models import conversation, message
    from app.services.chat import NotAllowed
    from app.services.turns import NotFound, NothingToAnswer

    chats = service(FakeProvider())
    chat = conversation.create("New chat", "m1", {}, [], None)["id"]
    with pytest.raises(NotFound, match="Conversation not found"):
        turn(chats, "gone")
    with pytest.raises(NotFound, match="Message not found"):
        turn(chats, chat, replaces="gone")
    with pytest.raises(NothingToAnswer):
        turn(chats, chat, "", regenerate=True)
    monkeypatch.setattr(config, "ALLOW_CLOUD_MODELS", False)
    with pytest.raises(NotAllowed, match="Cloud models are disabled on this server"):
        turn(chats, chat, model="big-cloud")
    assert message.list_for(chat) == []


def test_the_service_uses_the_repositories_it_is_given(service):
    """No database: the chat and its messages are in memory."""
    from app.services.chat import Chats

    class Memory:
        rows = []

        def get(self, conv_id):
            return {"id": conv_id, "model": "m1", "settings": {}, "skills": [], "project_id": None}

        def add(self, conv_id, role, content, attachments=None, **_):
            self.rows.append({"role": role, "content": content, "attachments": attachments or []})
            return self.rows[-1]

        def list_for(self, conv_id):
            return list(self.rows)

        def auto_title(self, conv_id, user_text):
            self.title = user_text

        def resolve(self, names):
            return []

        def extract_invocations(self, text):
            return text, []

    memory = Memory()
    chats = Chats(FakeProvider(words("Hello")), memory, memory, memory, memory)
    assert turn(chats, "any")[-1]["type"] == "done"
    assert [(m["role"], m["content"]) for m in memory.rows] == [("user", "hi"), ("assistant", "Hello")]
    assert memory.title == "hi"
