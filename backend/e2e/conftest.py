"""The built app in a real browser, against a stand-in Ollama and a throwaway data folder.

Needs the UI built (cd frontend && npm run build) and a browser
(python -m playwright install chromium). Run with: python -m pytest e2e
"""
import json
import os
import pathlib
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from playwright.sync_api import expect, sync_playwright

BACKEND = pathlib.Path(__file__).resolve().parent.parent
FRONTEND = pathlib.Path(os.environ.get("E2E_FRONTEND", BACKEND.parent / "frontend"))
sys.path.append(str(BACKEND / "tests"))  # for the small ONNX models
expect.set_options(timeout=15_000)  # only an upper limit, for slow machines

PAGE = """Here is your page:

```html
<!doctype html>
<html><head><title>Demo</title></head><body>
<h1>Made by the model</h1>
<img src="https://tracker.example/pixel.png">
<p id="done">waiting</p>
<button onclick="location.href='https://tracker.example/next'">Go</button>
<script>
const tried = () => { document.getElementById('done').textContent = 'tried' }
fetch('https://tracker.example/steal').catch(() => {}).then(tried)
</script>
</body></html>
```
"""
PICTURE = "A cat: ![cat](https://tracker.example/cat.png)"
REVIEW = {"comments": [
    {"line": 5, "kind": "bug", "comment": "It fails for `[]`. ![x](https://tracker.example/x.png)",
     "fix": "    return total / (len(prices) or 1)"},
    {"line": 1, "kind": "tip", "comment": "Say what it is for.", "fix": ""},
    {"line": 99, "kind": "security", "comment": "The names are <b>public</b>.", "fix": ""}]}
MISCOUNTED = {"comments": [
    {"line": 1, "quote": "return 1 / count", "kind": "bug", "comment": "It can be 0.",
     "fix": "return 1 / (count or 1)"},
    {"line": 2, "quote": "os.remove(path)", "kind": "bug", "comment": "It is gone then.", "fix": ""}]}


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class FakeOllama:
    """Replies according to the question. "slowly" keeps the reply going until it is stopped."""

    def __init__(self, host="127.0.0.1", model="m1"):
        self.version = "0.40.0"
        self.models = [model]
        self.capabilities = ["completion"]
        self.broken = None  # a model that fails
        self.asked = []  # what the app sent for each reply
        self.arrive = threading.Event()  # set: a download may come to its end
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                models = [{"name": m, "details": {}, "capabilities": fake.capabilities} for m in fake.models]
                body = {"version": fake.version} if self.path == "/api/version" else {
                    "models": [] if self.path == "/api/ps" else models}  # none is loaded
                data = json.dumps(body).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_HEAD(self):
                self.send_response(404)
                self.end_headers()

            def do_DELETE(self):
                fake.models.remove(json.loads(self.rfile.read(int(self.headers["Content-Length"])))["model"])
                self.send_response(200)
                self.send_header("Content-Length", "0")
                self.end_headers()

            def do_POST(self):
                sent = self.rfile.read(int(self.headers["Content-Length"]))
                if self.path.startswith("/api/blobs/"):
                    self.send_response(201)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                body = json.loads(sent)
                if self.path in ("/api/pull", "/api/create"):
                    self.send_response(200)
                    self.end_headers()
                    if self.path == "/api/pull":
                        self.line({"digest": "sha256:a", "total": 4 * 1024 ** 3, "completed": 1024 ** 3})
                        fake.arrive.wait(20)
                    fake.models.append(body["model"])
                    self.line({"status": "success"})
                    return
                question = body["messages"][-1]["content"]
                fake.asked.append(body)
                self.send_response(200)
                self.send_header("Content-Type", "application/x-ndjson")
                self.end_headers()
                try:
                    if body["model"] == fake.broken:
                        self.line({"error": "out of memory"})
                    elif "in circles" in question:
                        for _ in range(20_000):  # until the app hangs up
                            self.line({"message": {"content": "Round and round it goes. "}})
                    elif "slowly" in question:
                        self.line({"message": {"content": "The first words"}})
                        for _ in range(300):  # until the app hangs up
                            time.sleep(0.1)
                            self.line({"message": {"content": ""}})
                    elif body.get("format"):
                        answer = {"comments": []} if "good code" in question else REVIEW
                        answer = MISCOUNTED if "1 / count" in question else answer
                        for part in json.dumps(answer).partition('"line": 1,'):  # in the middle of a comment
                            self.line({"message": {"content": part}})
                    elif pictures := body["messages"][-1].get("images"):
                        answer = f"**{len(pictures)} picture**. You asked: {question}"
                        self.line({"message": {"content": answer}})
                    else:
                        reply = {"make me a page": PAGE, "show me a picture": PICTURE}.get(question)
                        self.line({"message": {"content": reply or f"Echo: {question}"}})
                    self.line({"done": True, "done_reason": "stop"})
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def line(self, chunk):
                self.wfile.write((json.dumps(chunk) + "\n").encode())
                self.wfile.flush()

        self.server = ThreadingHTTPServer((host, 0), Handler)
        threading.Thread(target=self.server.serve_forever, args=(0.05,), daemon=True).start()
        self.url = f"http://{host}:{self.server.server_address[1]}"

    def stop(self):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture()
def ollama():
    fake = FakeOllama()
    yield fake
    fake.stop()


@pytest.fixture()
def another_computer():
    """A second Ollama, at an address the app does not count as this computer."""
    fake = FakeOllama(host="127.0.0.2", model="m2")
    fake.version = "0.41.0"
    yield fake
    fake.stop()


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as playwright:
        launched = playwright.chromium.launch(
            channel=os.environ.get("E2E_CHANNEL") or None,
            # A microphone that beeps, and never the real one. The Chromium of Playwright cannot ask
            # whether it may be used, so nobody is asked.
            args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"])
        yield launched
        launched.close()


@pytest.fixture()
def outside():
    """Addresses the browser tried to reach that are not the app. Every attempt is blocked."""
    return []


@pytest.fixture()
def open_app(tmp_path, browser, ollama, outside):
    """Start the app on throwaway data and open it. Returns a function that gives a page."""
    assert (FRONTEND / "dist" / "index.html").is_file(), "Build the UI first: cd frontend && npm run build"
    servers, contexts, script_errors = [], [], []

    def start(ollama_url=None, viewport=None, **settings):
        port = free_port()
        address = f"http://127.0.0.1:{port}"
        env = {k: v for k, v in os.environ.items() if not k.startswith(("ASTHRA_", "OLLAMA_"))}
        env.update(ASTHRA_DATA_DIR=str(tmp_path / "data"), ASTHRA_DIST_DIR=str(FRONTEND / "dist"),
                   ASTHRA_SKILLS_DIR=str(tmp_path / "skills"), ASTHRA_PORT=str(port),
                   OLLAMA_URL=ollama_url or ollama.url, ASTHRA_MAX_GPU_TEMPERATURE="0", **settings)
        with open(tmp_path / "server.log", "w") as log:
            servers.append(subprocess.Popen([sys.executable, str(BACKEND / "main.py")],  # noqa: S603
                                            env=env, stdout=log, stderr=subprocess.STDOUT))
        for _ in range(200):
            try:
                urllib.request.urlopen(address + "/api/health", timeout=5).read()  # noqa: S310 - ours
                break
            except OSError:
                time.sleep(0.1)
        else:
            pytest.fail("the app did not start:\n" + (tmp_path / "server.log").read_text())

        context = browser.new_context(viewport=viewport or {"width": 1280, "height": 800})
        contexts.append(context)

        def guard(route):
            if route.request.url.startswith(address):
                route.continue_()
            else:
                outside.append(route.request.url)
                route.abort()

        context.route("**/*", guard)
        page = context.new_page()
        page.on("pageerror", lambda error: script_errors.append(str(error)))
        page.goto(address)
        return page

    yield start
    for context in contexts:
        context.close()
    for server in servers:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()
    assert script_errors == [], "the page raised errors"
