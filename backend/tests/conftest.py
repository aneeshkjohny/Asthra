"""Shared fixtures: an isolated data directory and a fake Ollama server."""
import json
import os
import sys
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class FakeOllama:
    """Set the attributes in a test; read `requests` to see what the app sent."""

    def __init__(self):
        self.requests = []  # JSON bodies POSTed to /api/chat
        self.models = [{"name": "m1", "details": {}, "capabilities": ["completion", "tools"]}]
        self.chat_status = 200
        self.version = "0.40.0"  # None: Ollama does not say
        self.context_length = 131072  # what every model was made for
        # Each item is one NDJSON line. A callable(body) -> list is also allowed.
        self.chat_lines = [{"message": {"content": "hello"}}, {"done": True, "done_reason": "stop"}]
        self.ocr_text = ""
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
            else:
                body = {"models": fake.models}
            self._send(200, json.dumps(body).encode())

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path == "/api/show":
                self._send(200, json.dumps({"model_info": {
                    "general.architecture": "fake", "fake.context_length": fake.context_length}}).encode())
                return
            fake.requests.append(body)
            if not body.get("stream", True):  # the OCR call
                self._send(200, json.dumps({"message": {"content": fake.ocr_text}}).encode())
                return
            lines = fake.chat_lines(body) if callable(fake.chat_lines) else fake.chat_lines
            data = "".join(json.dumps(line) + "\n" for line in lines).encode()
            self._send(fake.chat_status, data, "application/x-ndjson")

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
    return {"root": tmp_path, "data": data, "dist": dist, "skills": skills}


@contextmanager
def running_app():
    """The app, freshly imported and started on the test folders, and stopped at the end."""
    for name in [m for m in sys.modules if m == "app" or m.startswith("app.")]:
        del sys.modules[name]
    from fastapi.testclient import TestClient

    from app.main import app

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


def new_chat(client, **fields):
    body = {"title": "New chat", "model": "m1", **fields}
    return client.post("/api/conversations", json=body).json()["id"]
