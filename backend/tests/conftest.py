"""Shared fixtures: an isolated data directory and a fake Ollama server."""
import asyncio
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, suppress
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from evals.documents import pdf as make_pdf  # noqa: E402, F401 - for the tests


class FakeOllama:
    """Set the attributes in a test; read `requests` to see what the app sent."""

    def __init__(self):
        self.requests = []  # JSON bodies POSTed to /api/chat
        self.models = [{"name": "m1", "details": {}, "capabilities": ["completion", "tools"]}]
        self.chat_status = 200
        self.version = "0.40.0"  # None: Ollama does not say
        self.context_length = 131072  # what every model was made for
        self.count = None  # count(text) gives its tokens. Then a prompt that is too long is refused
        # Each item is one NDJSON line, or a function to call before the next one, such as an
        # Event's wait. A callable(body) -> list is also allowed.
        self.chat_lines = [{"message": {"content": "hello"}}, {"done": True, "done_reason": "stop"}]
        self.ocr_text = ""
        self.ocr_done = "stop"
        self.ocr_status = 200
        self.loaded = []  # as Ollama lists them: {"name", "size", "size_vram"}
        self.unloads = []  # the names it was told to unload. Each is gone a moment later,
        self.in_use = []  # except these, which are writing for another program
        self.pulls = []  # the names it was asked to download
        self.pull_lines = [{"status": "pulling manifest"}, {"status": "success"}]  # as chat_lines
        self.pull_fails = []  # sent instead, until it was given a file
        self.blobs = {}  # files it was given: digest -> content
        self.created = []  # JSON bodies POSTed to /api/create
        self.redirect_to = ""  # answer every GET with a redirect to this address
        self.url = ""


def _handler(fake):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, status, body, content_type="application/json"):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if fake.redirect_to:
                self.send_response(302)
                self.send_header("Location", fake.redirect_to + self.path)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if self.path == "/api/version":
                body = {"version": fake.version} if fake.version else {}
            elif self.path == "/api/ps":
                body = {"models": fake.loaded}
                gone = set(fake.unloads) - set(fake.in_use)
                fake.loaded = [m for m in fake.loaded if m["name"] not in gone]
            else:
                body = {"models": fake.models}
            self._send(200, json.dumps(body).encode())

        def do_HEAD(self):
            self._send(200 if self.path.rsplit("/", 1)[-1] in fake.blobs else 404, b"")

        def do_DELETE(self):
            name = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["model"]
            there = [m for m in fake.models if m["name"] == name]
            fake.models = [m for m in fake.models if m not in there]
            self._send(200 if there else 404, b"{}")

        def _stream(self, lines):
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.end_headers()
            with suppress(BrokenPipeError, ConnectionResetError):  # the app hung up
                for line in lines:
                    if callable(line):
                        line()
                    else:
                        self.wfile.write(json.dumps(line).encode() + b"\n")

        def do_POST(self):
            sent = self.rfile.read(int(self.headers["Content-Length"]))
            if self.path.startswith("/api/blobs/"):
                fake.blobs[self.path.rsplit("/", 1)[-1]] = sent
                self._send(201, b"")
                return
            body = json.loads(sent)
            if self.path == "/api/pull":
                fake.pulls.append(body["model"])
                self._stream(fake.pull_lines if fake.blobs or not fake.pull_fails else fake.pull_fails)
                return
            if self.path == "/api/generate" and body["keep_alive"] == 0:
                fake.unloads.append(body["model"])
                self._send(200, b'{"done": true, "done_reason": "unload"}')
                return
            if self.path == "/api/create":
                fake.created.append(body)
                self._stream([{"status": "parsing GGUF"}, {"status": "success"}])
                return
            if self.path == "/api/show":
                model = next((m for m in fake.models if m["name"] == body["model"]), {})
                if "ocr" in body["model"] and fake.ocr_status != 200:
                    self._send(404, b'{"error": "model not found"}')
                    return
                self._send(200, json.dumps({
                    "capabilities": model.get("capabilities", []),
                    "model_info": {"general.architecture": "fake",
                                   "fake.context_length": fake.context_length}}).encode())
                return
            fake.requests.append(body)
            if not body.get("stream", True):  # the OCR call
                self._send(fake.ocr_status, json.dumps({
                    "message": {"content": fake.ocr_text}, "done_reason": fake.ocr_done}).encode())
                return
            if fake.count and body.get("truncate") is False:
                tokens = sum(fake.count(m["content"]) for m in body["messages"])
                if tokens > body["options"]["num_ctx"]:  # word for word what Ollama 0.40 says
                    self._send(400, json.dumps({"error": (
                        f"request ({tokens} tokens) exceeds the available context size "
                        f"({body['options']['num_ctx']} tokens), try increasing it")}).encode())
                    return
            lines = fake.chat_lines(body) if callable(fake.chat_lines) else fake.chat_lines
            self.send_response(fake.chat_status)
            self.send_header("Content-Type", "application/x-ndjson")
            self.end_headers()
            with suppress(BrokenPipeError, ConnectionResetError):  # the app hung up
                for line in lines:
                    if callable(line):
                        line()
                    else:
                        self.wfile.write(json.dumps(line).encode() + b"\n")

    return Handler


@pytest.fixture(autouse=True)
def no_real_server(monkeypatch):
    """A test must never open a real port: record uvicorn.run calls instead."""
    import uvicorn
    calls = []
    monkeypatch.setattr(uvicorn, "run", lambda *args, **kwargs: calls.append(kwargs))
    before = os.umask(0o022)  # a usual one: main.run() changes it for the whole process
    yield calls
    os.umask(before)


@contextmanager
def running_ollama():
    fake = FakeOllama()
    server = ThreadingHTTPServer(("127.0.0.1", 0), _handler(fake))
    threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True).start()
    fake.url = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        yield fake
    finally:
        server.shutdown()
        server.server_close()


@pytest.fixture()
def ollama():
    with running_ollama() as fake:
        yield fake


@pytest.fixture()
def dirs(tmp_path, monkeypatch, ollama):
    """Point the app at temporary folders and the fake Ollama."""
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>Asthra</title>")
    skills = tmp_path / "skills"
    skills.mkdir()
    (skills / "explain.md").write_text("---\ndescription: Explain\n---\n\nExplain clearly.\n")
    data = tmp_path / "data"
    monkeypatch.setenv("ASTHRA_DATA_DIR", str(data))
    monkeypatch.setenv("ASTHRA_DIST_DIR", str(dist))
    monkeypatch.setenv("ASTHRA_SKILLS_DIR", str(skills))
    monkeypatch.setenv("OLLAMA_URL", ollama.url)
    monkeypatch.setenv("ASTHRA_MAX_GPU_TEMPERATURE", "0")  # however hot this computer is
    return {"root": tmp_path, "data": data, "dist": dist, "skills": skills}


def forget_app():
    """Make the next import of the app a fresh one, which reads the settings of this test."""
    for name in [m for m in sys.modules if m == "app" or m.startswith("app.")]:
        del sys.modules[name]


@contextmanager
def running_app():
    """The app, freshly imported and started on the test folders, and stopped at the end."""
    forget_app()
    from fastapi.testclient import TestClient

    from app import hugging_face, ollama_library
    from app.main import app

    hugging_face.ADDRESS = ollama_library.ADDRESS = "http://127.0.0.1:1"  # never the real ones
    with TestClient(app, base_url="http://localhost:8787") as test_client:
        yield test_client


@pytest.fixture()
def client(dirs):
    """A TestClient on a freshly imported app."""
    with running_app() as test_client:
        yield test_client


def sse_events(text):
    """Turn a server-sent-events body into a list of dicts."""
    return [json.loads(line[5:]) for line in text.splitlines() if line.startswith("data:")]


def texts(events, kind):
    """What the events of this type say, in order."""
    return [e["text"] for e in events if e["type"] == kind]


def until(condition):
    end = time.monotonic() + 10
    while not condition():
        assert time.monotonic() < end, "it did not happen"
        time.sleep(0.02)


def in_line(count=1):
    """Wait until this many replies, tests or programs wait for their turn on the graphics card."""
    from app.services import card
    until(lambda: sum(len(turn._waiters or ()) for turn in (card._places, card._program)) == count)


def new_chat(client, **fields):
    body = {"title": "New Chat", "model": "m1", **fields}
    return client.post("/api/conversations", json=body).json()["id"]


def add_history(chat, *texts):
    """Earlier messages of a chat, by the user and the assistant in turn. Gives their IDs."""
    from app.models import message

    return [message.add(chat, ("user", "assistant")[i % 2], text)["id"] for i, text in enumerate(texts)]


def saved(client, chat):
    return [(m["role"], m["content"]) for m in client.get(f"/api/conversations/{chat}").json()["messages"]]


def post_turn(client, chat=None, content="hi", **options):
    """Send a message to a chat, by default a new one."""
    return client.post(f"/api/conversations/{chat or new_chat(client)}/turns",
                       json={"content": content, **options})


def send(client, chat=None, content="hi", **options):
    """Send a message and give the events of its reply."""
    reply = post_turn(client, chat, content, **options)
    assert reply.status_code == 200, reply.text
    return sse_events(reply.text)


def visit_until(client, path, body, text):
    """Post this, as a browser that goes away once it has received `text`."""
    sent = json.dumps(body).encode()
    scope = {"type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"}, "http_version": "1.1",
             "method": "POST", "scheme": "http", "path": path,
             "query_string": b"",
             "headers": [(b"host", b"localhost:8787"), (b"content-type", b"application/json")]}

    async def visit():
        requests = [{"type": "http.request", "body": sent}]
        seen = asyncio.Event()

        async def receive():
            if requests:
                return requests.pop()
            await seen.wait()
            return {"type": "http.disconnect"}

        async def respond(message):
            if text.encode() in message.get("body", b""):
                seen.set()

        await client.app(scope, receive, respond)

    client.portal.call(visit)


@pytest.fixture()
def slow(ollama):
    """The model says "first" and then waits until the test calls `go_on`, or ends."""
    class Slow:
        waiting, on = threading.Event(), threading.Event()
        go_on = on.set

    ollama.chat_lines = [{"message": {"content": "first"}}, Slow.waiting.set, lambda: Slow.on.wait(20),
                         {"message": {"content": " second"}}, {"done": True, "done_reason": "stop"}]
    yield Slow
    Slow.on.set()


@pytest.fixture()
def background():
    with ThreadPoolExecutor() as pool:
        yield pool.submit


@pytest.fixture()
def hub(client, monkeypatch):
    """A stand-in for huggingface.co and the Ollama library. Set `answers`; read `asked`."""
    from app import hugging_face, ollama_library

    class Hub:
        answers: dict = {}  # path -> (status, body)
        asked: list = []

    Hub.answers, Hub.asked = {}, []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            Hub.asked.append(self.path)
            status, body = Hub.answers.get(self.path, Hub.answers.get("*", (404, {"error": "?"})))
            if callable(body):  # it answers by itself
                body(self)
                return
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True).start()
    for library in (hugging_face, ollama_library):
        monkeypatch.setattr(library, "ADDRESS", f"http://127.0.0.1:{server.server_address[1]}")
    yield Hub
    server.shutdown()
    server.server_close()
