"""Models can be downloaded, added from a file, and removed, on whichever server is the chosen one."""
import hashlib
import threading
import time

import pytest
from conftest import running_ollama

HF = "hf.co/someone/Some-GGUF:Q4_K_M"


def until(condition):
    for _ in range(300):
        if result := condition():
            return result
        time.sleep(0.01)
    raise AssertionError("it did not happen in time")


def jobs(client):
    return client.get("/api/models/downloads").json()


def ended(client):
    return until(lambda: next((j for j in jobs(client) if j["state"] != "running"), None))


def download(client, name):
    return client.post("/api/models/downloads", json={"name": name})


@pytest.fixture()
def halfway(ollama):
    """A download that waits in the middle, until the test sets the event or ends."""
    go_on = threading.Event()
    ollama.pull_lines = [
        {"status": "pulling manifest"},
        {"status": "pulling aaa", "digest": "sha256:aaa", "total": 3000},
        {"status": "pulling aaa", "digest": "sha256:aaa", "total": 3000, "completed": 3000},
        {"status": "pulling bbb", "digest": "sha256:bbb", "total": 1000, "completed": 200},
        lambda: go_on.wait(20),
        {"status": "verifying sha256 digest"}, {"status": "success"}]
    yield go_on
    go_on.set()


def test_a_download_goes_on_by_itself_and_says_how_far_it_is(client, ollama, halfway):
    link = "https://huggingface.co/someone/Some-GGUF/blob/main/Some-Q4_K_M.gguf"
    job = download(client, link).json()
    assert job["name"] == HF and ollama.pulls in ([], [HF])
    until(lambda: jobs(client)[0]["done"] == 3200)
    assert jobs(client)[0] | {"left": None} == job | {"done": 3200, "total": 4000, "left": None}
    assert download(client, HF).json()["id"] == job["id"]  # not twice
    halfway.set()
    assert ended(client)["state"] == "done"
    assert ollama.pulls == [HF]
    client.delete(f"/api/models/downloads/{job['id']}")
    assert jobs(client) == []


def test_a_download_can_be_cancelled(client, ollama, halfway):
    job = download(client, "gemma4:12b").json()
    until(lambda: jobs(client)[0]["done"])
    assert client.delete(f"/api/models/downloads/{job['id']}").status_code == 200
    assert jobs(client) == []
    assert client.delete("/api/models/downloads/nope").status_code == 404


@pytest.mark.parametrize("name, says, shown", [
    (HF, 'pull model manifest: realm host "huggingface.co" does not match original host "hf.co"',
     "not public"),
    (HF, 'pull model manifest: 400: {"error":"This tag is a sharded GGUF. Ollama does"}', "several files"),
    (HF, 'pull model manifest: 400: {"error":"The specified tag is not a valid quantization"}',
     "no such version"),
    ("nope", "pull model manifest: file does not exist", "library has no"),
    ("big", "digest mismatch: sha256:9412c401e403", "digest mismatch"),  # not the numbers of errors
    ("big", "pull model manifest: 412: \n\nThe model you are pulling requires a newer version", "Update"),
    ("big", "write /models/blobs/x: no space left on device", "space"),
    ("big", 'Get "https://registry": dial tcp: lookup registry: no such host', "internet"),
    ("big", "something nobody has seen", "something nobody has seen"),
])
def test_a_failed_download_says_why_in_plain_words(client, ollama, name, says, shown):
    ollama.pull_lines = [{"status": "pulling manifest"}, {"error": says}]
    download(client, name)
    job = ended(client)
    assert job["state"] == "failed" and shown in job["error"]
    ollama.pull_lines = [{"status": "success"}]  # and it can be tried again, in place of the failed one
    download(client, name)
    assert ended(client)["state"] == "done" and len(jobs(client)) == 1


def test_a_download_that_breaks_off_has_failed(client, ollama):
    ollama.pull_lines = [{"status": "pulling manifest"}]
    download(client, "x")
    assert ended(client)["state"] == "failed"


def test_what_is_no_model_or_a_cloud_model_is_not_downloaded(client, ollama):
    assert download(client, "https://evil.example/a/b").status_code == 422
    refused = download(client, "gpt:120b-cloud")
    assert refused.status_code == 400 and "ollama.com" in refused.json()["detail"]
    assert ollama.pulls == [] and jobs(client) == []


def test_a_download_stays_on_its_server(client, ollama, halfway):
    download(client, "x")
    until(lambda: jobs(client)[0]["done"])
    with running_ollama() as other:
        client.put("/api/model-server", json={"url": other.url})
        halfway.set()
        assert ended(client)["state"] == "done" and other.pulls == []


def own(client, content, name="my-model", **headers):
    return client.post(f"/api/models/own?name={name}", content=content, headers=headers)


def test_a_model_of_your_own_is_added_from_a_file(client, ollama, dirs):
    content = b"GGUF" + bytes(range(256)) * 40_000  # more than one piece
    answer = own(client, content)
    assert answer.status_code == 200, answer.text
    assert ended(client) | {"left": None} == {
        "id": answer.json()["id"], "name": "my-model", "state": "done", "done": len(content),
        "total": len(content), "left": None, "error": ""}
    digest = "sha256:" + hashlib.sha256(content).hexdigest()
    assert ollama.blobs == {digest: content}
    assert ollama.created == [{"model": "my-model", "files": {"my-model.gguf": digest}}]
    assert [p.name for p in dirs["data"].iterdir() if "asthra" not in p.name] == ["uploads"]


@pytest.mark.parametrize("content, name, status, says", [
    (b"PK\x03\x04 a zip", "my-model", 415, "GGUF"),
    (b"GG", "my-model", 415, "GGUF"),
    (b"GGUF...", "m1", 409, "already"),
    (b"GGUF...", "../x", 422, "letters"),
    (b"GGUF...", "hf.co/a/b", 422, "letters"),
    (b"GGUF...", "x:cloud", 422, "cloud"),
])
def test_a_file_that_cannot_be_used_is_refused(client, ollama, content, name, status, says):
    ollama.models.append({"name": "m1:latest"})
    answer = own(client, content, name)
    assert answer.status_code == status and says in answer.json()["detail"]
    assert ollama.blobs == {} and jobs(client) == []


def test_a_file_that_does_not_fit_on_the_disk_is_refused_at_once(client, ollama, monkeypatch):
    import shutil
    from types import SimpleNamespace
    monkeypatch.setattr(shutil, "disk_usage", lambda _: SimpleNamespace(free=1_000_000_000))
    answer = own(client, b"GGUF...")
    assert answer.status_code == 507 and "space" in answer.json()["detail"]


def test_a_model_can_be_removed(client, ollama):
    assert client.delete("/api/models", params={"name": "m1"}).status_code == 200
    assert client.get("/api/models").json() == []
    assert client.delete("/api/models", params={"name": "m1"}).status_code == 404


def test_the_suggested_models_are_those_of_the_list(client):
    suggested = client.get("/api/models/suggested").json()
    assert suggested[0] == {"name": "llama3.2:3b", "why": "light & fast, runs almost anywhere", "gb": 2,
                            "capabilities": ["completion", "tools"], "tests": "38 of 45"}
    assert "glm-ocr:latest" not in [m["name"] for m in suggested]


def test_files_that_ollama_cannot_download_are_given_to_it(client, ollama, hub):
    """Ollama stops at small files that Hugging Face sends at once, instead of saying where they are."""
    small = b"{{ .Prompt }}"
    digest = "sha256:" + hashlib.sha256(small).hexdigest()
    hub.answers = {
        "/v2/someone/Some-GGUF/manifests/Q4_K_M": (200, {"layers": [
            {"digest": "sha256:big", "size": 5_000_000_000}, {"digest": digest, "size": len(small)}]}),
        f"/v2/someone/Some-GGUF/blobs/{digest}": (200, small)}
    ollama.pull_fails = [{"error": "http: no Location header in response"}]
    download(client, HF)
    assert ended(client)["state"] == "done"
    assert ollama.blobs == {digest: small} and ollama.pulls == [HF, HF]


def test_it_is_not_tried_for_ever(client, ollama, hub):
    ollama.pull_lines = [{"error": "http: no Location header in response"}]
    download(client, HF)
    assert "cannot download" in ended(client)["error"]
    assert ollama.pulls == [HF]  # Hugging Face had nothing to give
