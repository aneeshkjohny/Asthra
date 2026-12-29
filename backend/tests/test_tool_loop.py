"""The rounds of a reply that uses tools, with a stand-in for the model server and no HTTP."""
import asyncio

import pytest


@pytest.fixture()
def reply(client):
    """reply(rounds) answers each round with the next list of events. Gives the events and what was sent."""
    from app.providers.base import Request
    from app.services import chat

    def run(rounds, tools=({"function": {"name": "calculator"}},)):
        sent = []

        class Server:
            async def stream_chat(self, request):
                sent.append([dict(m) for m in request.messages])
                for event in rounds[min(len(sent), len(rounds)) - 1]:
                    yield event

        async def collect():
            request = Request("m1", [{"role": "user", "content": "hi"}], 0.7, 4096, tools=list(tools))
            events = [event async for event in chat.generate(Server(), request)]
            assert request.messages == [{"role": "user", "content": "hi"}]  # the caller's list is not changed
            return events

        return asyncio.run(collect()), sent

    return run


@pytest.fixture()
def ask(client):
    from app.providers.base import Done, ToolCalls, Usage

    def calls(*expressions):
        return [ToolCalls([{"function": {"name": "calculator", "arguments": {"expression": e}}}
                           for e in expressions]), Done("stop", Usage(10**9, 2, 10**9, 5))]

    return calls


def test_results_go_back_to_the_model_and_usage_adds_up(reply, ask):
    from app.providers.base import Delta, Done, Usage

    events, sent = reply([ask("1+1", "2+2"), [Delta("done"), Done("stop", Usage(10**9, 3, 10**9, 9))]])
    assert [e["result"] for e in events if e["type"] == "tool"] == ["2", "4"]
    assert [m["content"] for m in sent[1] if m["role"] == "tool"] == ["2", "4"]
    assert events[-1] == {"type": "done", "reason": "stop", "stats": {
        "duration_s": 2.0, "eval_count": 5, "eval_duration_s": 2.0, "prompt_eval_count": 14}}


def test_a_model_that_keeps_asking_is_stopped(reply, ask):
    events, sent = reply([ask("1+1")])
    assert len(sent) == 6 and events[-1]["reason"] == "tool_limit"


def test_tools_that_were_not_offered_do_not_run(reply, ask):
    events, sent = reply([ask("1+1")], tools=())
    assert len(sent) == 1 and [e["type"] for e in events] == ["done"] and events[-1]["reason"] == "stop"


def test_a_failure_in_a_later_round_ends_the_reply(reply, ask):
    from app.providers.base import Failed

    events, _ = reply([ask("1+1"), [Failed("gone", "runtime_unavailable")]])
    assert events[-1] == {"type": "error", "text": "gone", "code": "runtime_unavailable"}
    assert sum(e["type"] in ("done", "error") for e in events) == 1
