"""The address of the model server can be set in the app, for models on another computer."""
import pytest
from conftest import new_chat, running_app, running_ollama, sse_events


@pytest.fixture()
def other():
    """A second model server, with a model of its own."""
    with running_ollama() as fake:
        fake.models = [{"name": "m2", "details": {}, "capabilities": ["completion", "tools"]}]
        fake.version = "0.41.0"
        yield fake


def models(client):
    return [m["name"] for m in client.get("/api/models").json()]


def ask(client, **fields):
    body = {"model": "m1", "messages": [{"role": "user", "content": "hi"}], **fields}
    return sse_events(client.post("/api/chat", json=body).text)


def test_the_default_is_the_environment(client, ollama):
    assert client.get("/api/model-server").json() == {
        "url": ollama.url, "default_url": ollama.url, "saved": False, "this_computer": True}


def test_everything_uses_the_saved_server_until_it_is_forgotten(client, ollama, other):
    answer = client.put("/api/model-server", json={"url": f" {other.url}/ "})
    assert answer.status_code == 200
    assert answer.json() == client.get("/api/model-server").json() == {
        "url": other.url, "default_url": ollama.url, "saved": True, "this_computer": True}
    assert models(client) == ["m2"] and client.get("/api/health").json()["ollama"]["version"] == "0.41.0"
    assert ask(client)[-1]["done"] and len(other.requests) == 1 and ollama.requests == []
    other.models = []
    assert client.get("/api/ready").json()["checks"]["model"] is False

    assert client.delete("/api/model-server").json()["saved"] is False
    assert models(client) == ["m1"] and ask(client)[-1]["done"] and len(ollama.requests) == 1


def test_the_address_outlives_a_restart(dirs, ollama, other):
    with running_app() as client:
        client.put("/api/model-server", json={"url": other.url})
    with running_app() as client:
        assert models(client) == ["m2"]


def test_nothing_is_sent_when_the_saved_address_cannot_be_read(client, ollama, other):
    from app import database

    client.put("/api/model-server", json={"url": other.url})
    database.execute("ALTER TABLE app_settings RENAME TO gone")
    answer = client.post("/api/chat", json={"model": "m1", "messages": [{"role": "user", "content": "hi"}]})
    assert answer.status_code == 500
    assert ollama.requests == [] and other.requests == []
    assert client.get("/api/health").json()["ollama"]["version"] is None  # and these still answer
    checks = client.get("/api/ready").json()["checks"]
    assert checks["ollama"] is False


def test_a_reply_in_progress_stays_on_its_server(client, ollama, other):
    from app.models import app_settings

    def lines(body):
        if body["messages"][-1]["role"] == "tool":
            return [{"message": {"content": "4"}}, {"done": True}]
        app_settings.put("model_server", other.url)  # changed while the first round is running
        call = {"function": {"name": "calculator", "arguments": {"expression": "2+2"}}}
        return [{"message": {"tool_calls": [call]}}, {"done": True}]

    ollama.chat_lines = lines
    assert ask(client, tools=True)[-1]["done"]
    assert len(ollama.requests) == 2 and other.requests == []


@pytest.mark.parametrize("url", ["", "ftp://x", "x:11434", "http://", "http://user:pw@x", "http://x/?a=1",
                                 "http://x/#part", "http://x:99999", "http://[x", "http://a\\b", "http://a b",
                                 "http://x\ny"])
@pytest.mark.parametrize("method, path", [("PUT", "/api/model-server"), ("POST", "/api/model-server/test")])
def test_a_bad_address_is_refused_with_a_reason(client, method, path, url):
    answer = client.request(method, path, json={"url": url})
    assert answer.status_code == 422 and isinstance(answer.json()["detail"], str)
    assert "pw" not in answer.text
    assert client.get("/api/model-server").json()["saved"] is False


@pytest.mark.parametrize("url, here", [
    ("http://localhost:11434", True), ("http://127.0.0.1:1", True), ("http://[::1]:11434", True),
    ("http://gpu.example:11434", False), ("https://localhost.example/ollama", False),
    ("http://10.0.0.5", False)])
def test_which_addresses_are_this_computer(client, url, here):
    assert client.put("/api/model-server", json={"url": url}).json()["this_computer"] is here
    about = client.get("/api/data").json()
    assert about["models_on_this_computer"] is here and about["model_host"] in url


def test_testing_an_address_saves_nothing(client, ollama, other):
    def attempt(url):
        return client.post("/api/model-server/test", json={"url": url}).json()

    assert attempt(other.url) == {"ok": True, "version": "0.41.0", "models": 1}
    closed = attempt("http://127.0.0.1:1")
    assert closed["ok"] is False and closed["error"]
    other.redirect_to = ollama.url
    redirected = attempt(other.url)
    assert redirected["ok"] is False and "redirect" in redirected["error"]
    other.redirect_to, other.version, other.models = "", None, "SECRET-BODY"  # something else answers there
    strange = attempt(other.url)
    assert strange["ok"] is False and "SECRET-BODY" not in str(strange)
    assert client.get("/api/model-server").json()["saved"] is False


@pytest.mark.parametrize("method, path", [
    ("PUT", "/api/model-server"), ("DELETE", "/api/model-server"), ("POST", "/api/model-server/test")])
@pytest.mark.parametrize("headers", [{"Origin": "https://example.com"}, {"Origin": "null"},
                                     {"Sec-Fetch-Site": "cross-site"}])
def test_other_websites_cannot_change_it(client, method, path, headers):
    body = {} if method == "DELETE" else {"json": {"url": "http://evil.example"}}
    assert client.request(method, path, headers=headers, **body).status_code == 403
    assert client.get("/api/model-server").json()["saved"] is False


def test_a_password_in_the_environment_is_never_shown(dirs, monkeypatch):
    monkeypatch.setenv("OLLAMA_URL", "http://someone:hunter2@127.0.0.1:1")
    with running_app() as client:
        answers = [client.get("/api/model-server"), client.get("/api/models")]
        text = "".join(a.text for a in answers) + str(ask(client, conversation_id=new_chat(client)))
    assert "127.0.0.1:1" in text and "hunter2" not in text
