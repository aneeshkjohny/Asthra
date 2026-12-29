"""A model that goes round in circles is stopped, instead of filling the chat."""
import asyncio

import pytest
from conftest import new_chat, send

START = "I have no source code."
AGAIN = " It is not possible to find any code that can be used by myself to write any code."


def last(client, chat):
    return client.get(f"/api/conversations/{chat}").json()["messages"][-1]


def pieces(text, size=7):
    return [text[i:i + size] for i in range(0, len(text), size)]


@pytest.mark.parametrize("text", [
    START + AGAIN * 40,
    "Sure.\n" + "the " * 700,
    "1. First\n" + ("A longer paragraph that comes back. " * 3 + "Then it goes on. " * 20 + "\n\n") * 12,
], ids=["a sentence", "a word", "a long paragraph"])
def test_a_loop_is_noticed_wherever_it_is_cut_off(client, text):
    from app.services import repetition

    for end in range(len(text) - 30, len(text)):
        assert repetition.loops(text[:end])


@pytest.mark.parametrize("text", [
    "",
    START + AGAIN * 5,
    "\n".join(f"{i}. It is not possible to find any code that can be used." for i in range(300)),
    "| 0 | 0 | 0 | 0 |\n" * 400,
    "-" * 5000,
    " " * 5000 + "x",
    "I will not talk in class.\n" * 60,
], ids=["nothing", "a few times", "a numbered list", "zeros", "a line", "spaces", "sixty lines as asked"])
def test_other_texts_are_left_alone(client, text):
    from app.services import repetition

    assert not repetition.loops(text)
    assert repetition.once(text) == text


def test_the_loop_is_kept_once_and_ends_with_a_sentence(client):
    from app.services import repetition

    assert repetition.once(START + (AGAIN * 40)[:-11]) == START + AGAIN
    assert repetition.once("Sure.\n" + "the " * 700) == "Sure.\nthe "
    assert repetition.once(("Round and round it goes. " * 200)[:-9]) == "Round and round it goes. "
    assert repetition.once("Lines:\n" + "and again\n" * 300) == "Lines:\nand again\n"


def test_the_reply_ends_and_is_saved_without_the_loop(client, ollama):
    hung_up = []

    def endless(body):
        yield {"message": {"content": START}}
        try:
            for i in range(200_000):
                yield {"message": {"content": pieces(AGAIN)[i % len(pieces(AGAIN))]}}
        finally:
            hung_up.append(i)

    ollama.chat_lines = endless
    chat = new_chat(client)
    events = send(client, chat, "Help me write and debug some code")
    assert events[-1] == {"type": "done", "reason": "repetition"}
    assert sum(len(e["text"]) for e in events if e["type"] == "delta") < 4000
    assert hung_up and hung_up[0] < 199_999  # the model server does not go on writing
    assert last(client, chat)["content"] == (
        START + AGAIN + "\n\n*(Stopped: the model kept repeating itself.)*")

    # What the model reads next time has no loop in it.
    ollama.chat_lines = [{"message": {"content": "Which language?"}}, {"done": True, "done_reason": "stop"}]
    send(client, chat, "Python, please")
    assert ollama.requests[-1]["messages"][-2]["content"].count(AGAIN) == 1


def test_thoughts_that_go_round_in_circles_end_as_well(client, ollama):
    ollama.chat_lines = lambda body: ({"message": {"thinking": AGAIN}} for _ in range(5000))
    chat = new_chat(client)
    assert send(client, chat)[-1]["reason"] == "repetition"
    reply = last(client, chat)
    assert reply["thinking"].count(AGAIN.strip()) == 1
    assert reply["content"] == "*(Stopped: the model kept repeating itself.)*"


def test_a_long_reply_is_not_cut(client, ollama):
    text = " ".join(f"Sentence number {i} says something new." for i in range(2000))
    ollama.chat_lines = [{"message": {"content": p}} for p in pieces(text, 50)]
    ollama.chat_lines.append({"done": True, "done_reason": "stop"})
    chat = new_chat(client)
    assert send(client, chat)[-1]["reason"] == "stop"
    assert last(client, chat)["content"] == text


def test_no_tool_runs_after_a_loop(client):
    from app.providers.base import Delta, Done, Request, ToolCalls, Usage
    from app.services import chat

    class Server:
        async def stream_chat(self, request):
            for _ in range(100):
                yield Delta(AGAIN)
            yield ToolCalls([{"function": {"name": "calculator", "arguments": {"expression": "1+1"}}}])
            yield Done("stop", Usage())

    async def collect():
        request = Request("m1", [], 0.7, 4096, tools=[{"function": {"name": "calculator"}}])
        return [e["type"] async for e in chat.generate(Server(), request)]

    assert set(asyncio.run(collect())) == {"delta", "done"}
