import threading
import time

from conftest import new_chat


def test_a_slow_tool_does_not_block_other_requests(client, ollama, monkeypatch):
    from app import tools
    started = threading.Event()

    def slow(name, args):
        started.set()
        time.sleep(2)
        return "x"

    monkeypatch.setattr(tools, "execute", slow)

    def lines(body):
        if any(m["role"] == "tool" for m in body["messages"]):
            return [{"done": True}]
        return [{"message": {"tool_calls": [{"function": {"name": "now", "arguments": {}}}]}},
                {"done": True}]

    ollama.chat_lines = lines
    conv = new_chat(client)
    worker = threading.Thread(target=client.post, args=("/api/chat",), kwargs={"json": {
        "model": "m1", "tools": True, "conversation_id": conv,
        "messages": [{"role": "user", "content": "go"}]}})
    worker.start()
    assert started.wait(5)
    begin = time.monotonic()
    client.get("/api/conversations")
    elapsed = time.monotonic() - begin
    worker.join()
    assert elapsed < 1
