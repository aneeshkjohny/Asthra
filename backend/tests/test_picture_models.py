"""Models for pictures and video. Each has several files, and some share one. No test reaches the internet."""
import contextlib
import hashlib
import json
import re
import threading
from pathlib import Path

import pytest
from test_model_downloads import ended, jobs, until
from test_weights import safetensors

SHAPES = {"kind.weight": [4, 2]}
CONTENT = {"one.safetensors": safetensors(SHAPES).ljust(300_000, b"1"),
           "two.safetensors": safetensors(SHAPES).ljust(200_000, b"2"), "both": b"b" * 400_000}
ONE, TWO = "hf.co/painter/One:one.safetensors", "hf.co/painter/Two:two.safetensors"
COMMIT = "c" * 40


def described(repo, *files, **more):
    """What Hugging Face says about a model with these files."""
    return {"id": repo, "sha": COMMIT, "pipeline_tag": "text-to-image", "cardData": {"license": "mit"},
            "siblings": [{"rfilename": file, "size": len(CONTENT.get(file, b"")) or 500_000,
                          "lfs": {"sha256": hashlib.sha256(CONTENT.get(file, b"")).hexdigest()}}
                         for file in files], **more}


class Store:
    """In place of Hugging Face. `ranges`: what was asked for of each file, in this order.

    The first look at a file, to see what kind of model it is, is counted in `looks`."""

    def __init__(self, hub):
        self.ranges, self.looks, self.hub = [], 0, hub
        self.go_on = threading.Event()
        for name in CONTENT:
            self.sends(name)

    def sends(self, name, content=None, stops_at=None, ignores_range=False, waits=False):
        content = CONTENT[name] if content is None else content

        def answer(handler):
            asked = handler.headers.get("Range")
            if asked and asked.startswith("bytes=0-"):
                self.looks += 1
                handler.send_response(200)
                handler.send_header("Content-Length", str(len(CONTENT[name])))
                handler.end_headers()
                handler.wfile.write(CONTENT[name])
                return
            self.ranges.append((name.split(".")[0], asked))
            begin = int(re.fullmatch(r"bytes=(\d+)-", asked)[1]) if asked and not ignores_range else 0
            handler.send_response(206 if begin else 200)
            handler.send_header("Content-Length", str(len(content) - begin))
            handler.end_headers()
            handler.wfile.write(content[begin:stops_at() if callable(stops_at) else stops_at])
            if waits:
                self.go_on.wait(20)
        repo = {"one.safetensors": "painter/One", "two.safetensors": "painter/Two"}.get(name, "parts/files")
        self.hub.answers[f"/{repo}/resolve/{COMMIT}/{name}"] = (200, answer)


@pytest.fixture()
def store(hub, monkeypatch):
    from app import fetching, hugging_face, picture_kinds, programs
    monkeypatch.setattr(fetching, "_PAUSE", 0)
    monkeypatch.setattr(hugging_face, "_LARGE", 1000)
    for name in list(picture_kinds.KINDS):
        monkeypatch.delitem(picture_kinds.KINDS, name)
    monkeypatch.setitem(picture_kinds.KINDS, "Painter", {
        "makes": "pictures", "has": SHAPES, "lacks": [], "option": "--diffusion-model", "room": 5,
        "steps": 4, "options": {}, "files": {"--vae": "both"}})
    monkeypatch.setitem(picture_kinds.FILES, "both", {
        "url": f"{hugging_face.ADDRESS}/parts/files/resolve/{COMMIT}/both", "size": 400_000,
        "sha256": hashlib.sha256(CONTENT["both"]).hexdigest()})
    monkeypatch.setattr(programs, "_lacking", lambda build: "")
    for repo, file in (("painter/One", "one.safetensors"), ("painter/Two", "two.safetensors")):
        hub.answers[f"/api/models/{repo}?blobs=true"] = (200, described(repo, file))
    store = Store(hub)
    yield store
    store.go_on.set()


def install(client, name=ONE):
    return client.post("/api/models/pictures", params={"name": name})


def remove(client, name=ONE):
    return client.delete("/api/models/pictures", params={"name": name})


def end_of(client, job):
    ended = [j for j in jobs(client) if j["id"] == job["id"] and j["state"] != "running"]
    return ended[0] if ended else None


def installed(client, name=ONE):
    """Download it and wait. Returns how that ended, and forgets it."""
    job = install(client, name).json()
    how = until(lambda: end_of(client, job))
    client.delete(f"/api/models/downloads/{job['id']}")
    return how


def about(client, name=ONE):
    return next((m for m in client.get("/api/models/pictures").json()["models"] if m["name"] == name), None)


def files():
    """The files of models by their names on Hugging Face, without what makes them unique."""
    from app import config
    folder = Path(config.PICTURE_MODELS_DIR)
    there = [p for p in folder.iterdir() if p.suffix != ".json"] if folder.exists() else []
    return {p.name.split("-", 1)[1].replace(".safetensors", ""): p.read_bytes() for p in there}


def content(*names):
    return {name: CONTENT.get(name) or CONTENT[f"{name}.safetensors"] for name in names}


def test_looking_at_a_model_downloads_nothing(client, store):
    found = client.get("/api/models/find", params={"q": "https://huggingface.co/painter/One"}).json()["repo"]
    assert found["capabilities"] == ["pictures"] and found["licence"] == "mit"
    assert found["versions"] == [{"name": ONE, "label": "one", "size": 300_000, "balanced": False}]
    assert found["pictures"] == {"kind": "Painter", "besides": 400_000, "room": 5, "known": ["Painter"]}
    assert store.looks == 1 and store.ranges == [] and files() == {}
    assert client.get("/api/models/pictures").json() == {"models": [], "lacking": "", "ready": False}


def test_a_file_that_two_models_need_is_there_once(client, store):
    how = installed(client)
    assert (how["state"], how["name"], how["done"], how["total"]) == ("done", ONE, 700_000, 700_000)
    assert files() == content("one", "both")
    assert about(client) == {
        "name": ONE, "kind": "Painter", "makes": "pictures", "steps": 4, "licence": "mit", "memory": 300_005,
        "size": 700_000, "missing": 0, "removable": 700_000, "installed": True}
    assert [install(client, name).status_code for name in (ONE, ONE.replace("One", "one"))] == [409, 409]
    other = client.get("/api/models/find", params={"q": "hf.co/painter/Two"}).json()["repo"]
    assert other["pictures"]["besides"] == 0, "it is there already"

    assert installed(client, TWO)["state"] == "done"
    assert store.ranges == [("one", None), ("both", None), ("two", None)]
    assert about(client)["removable"] == 300_000
    assert remove(client).is_success and set(files()) == {"both", "two"}
    assert remove(client).status_code == 404
    assert remove(client, TWO).is_success and files() == {}


def test_two_downloads_at_once_do_not_fetch_a_file_twice(client, store):
    store.sends("both", stops_at=1000, waits=True)
    first = install(client, TWO).json()
    until(lambda: ("both", None) in store.ranges)
    second = install(client, ONE).json()
    until(lambda: ("one", None) in store.ranges)
    store.sends("both")
    assert client.delete(f"/api/models/downloads/{first['id']}").is_success  # the other one goes on with it
    assert until(lambda: end_of(client, second))["state"] == "done"
    assert files() == content("one", "two", "both")
    assert store.ranges == [("two", None), ("both", None), ("one", None), ("both", "bytes=1000-")]


def test_a_download_that_broke_off_goes_on_from_there(client, store):
    store.sends("both", stops_at=150_000)
    how = installed(client)
    assert how["state"] == "failed" and "broke off" in how["error"]
    assert files() == content("one") | {"both.part": CONTENT["both"][:150_000]}
    assert about(client) == about(client) | {"missing": 250_000, "removable": 450_000, "installed": False}
    store.sends("both")
    assert installed(client)["state"] == "done"
    assert files()["both"] == CONTENT["both"]
    # It tried some times by itself. What was there is never fetched again.
    assert store.ranges == [("one", None), ("both", None)] + [("both", "bytes=150000-")] * 4


def test_a_download_goes_on_by_itself_as_long_as_something_comes(client, store):
    """Ten times a piece of the file, and then the connection ends."""
    parts = iter(range(40_000, 400_001, 40_000))
    store.sends("both", stops_at=lambda: next(parts))
    assert installed(client)["state"] == "done" and files()["both"] == CONTENT["both"]
    assert len(store.ranges) == 11


def test_a_server_that_only_sends_all_of_it(client, store):
    store.sends("both", stops_at=1000)
    installed(client)
    store.sends("both", ignores_range=True)
    assert installed(client)["state"] == "done" and files() == content("one", "both")


def test_a_cancelled_download_can_go_on_or_be_removed(client, store):
    store.sends("both", stops_at=100_000, waits=True)
    job = install(client).json()
    until(lambda: jobs(client)[0]["done"] == 400_000)
    assert remove(client).status_code == 409  # not from under it
    assert client.delete(f"/api/models/downloads/{job['id']}").is_success
    assert set(files()) == {"one", "both.part"}
    assert remove(client).is_success and files() == {}


@pytest.mark.parametrize("content", [b"x" * 400_000, b"b" * 400_001, b"b" * 399_999])
def test_another_file_than_expected_is_not_kept(client, store, content):
    store.sends("both", content)
    how = installed(client)
    assert how["state"] == "failed" and "not the expected" in how["error"]
    assert set(files()) == {"one"} and not about(client)["installed"]
    store.sends("both")
    assert installed(client)["state"] == "done"


def test_a_complete_file_that_was_not_checked_yet(client, store):
    from app import config
    installed(client)
    for path in Path(config.PICTURE_MODELS_DIR).glob("*[!n]"):
        path.rename(f"{path}.part")
    [both] = Path(config.PICTURE_MODELS_DIR).glob("*-both.part")
    both.write_bytes(b"x" * 400_000)
    store.ranges.clear()
    how = installed(client)
    assert how["state"] == "failed" and set(files()) == {"one"} and store.ranges == []
    assert installed(client)["state"] == "done"


def test_a_full_disk(client, store, monkeypatch):
    from app.controllers import incoming
    asked = []
    with monkeypatch.context() as patched:
        patched.setattr(incoming, "check_space", asked.append)
        installed(client)
        install(client, TWO)
        ended(client)
    assert asked == [700_000, 200_000], "only what is missing"
    monkeypatch.setattr(incoming, "_KEEP_FREE", 1 << 60)
    assert remove(client).is_success and install(client).status_code == 507


def test_what_cannot_be_downloaded(client, store, monkeypatch):
    from app import programs
    for odd in ("llama3.2:3b", "hf.co/painter/One", "https://evil.example/a/b", "../../etc/passwd"):
        assert install(client, odd).status_code == 422 and remove(client, odd).status_code == 404
    assert install(client, "hf.co/painter/One:other.safetensors").status_code == 502
    monkeypatch.setattr(programs, "_lacking", lambda build: "This Linux is too old")
    answer = install(client)
    assert answer.status_code == 409 and answer.json()["detail"] == "This Linux is too old"
    assert client.get("/api/models/pictures").json()["lacking"] == "This Linux is too old"
    assert store.ranges == []


def test_a_kind_that_asthra_does_not_know(client, store, hub):
    from app import picture_kinds
    picture_kinds.KINDS["Painter"]["has"] = {"kind.weight": [9, 9]}
    found = client.get("/api/models/find", params={"q": "hf.co/painter/One"}).json()["repo"]
    assert found["pictures"]["kind"] == "" and found["pictures"]["known"] == ["Painter"]
    answer = install(client)
    assert answer.status_code == 502 and "does not know this kind" in answer.json()["detail"]
    assert store.ranges == [] and files() == {}


def test_only_the_start_of_a_file_is_read_to_see_its_kind(client, store, hub):
    """Also if the server sends all of it, whatever was asked for."""
    sent = []

    def endless(handler):
        handler.send_response(200)
        handler.send_header("Content-Length", str(1 << 40))
        handler.end_headers()
        handler.wfile.write(CONTENT["one.safetensors"])
        with contextlib.suppress(OSError):  # until the app hangs up
            while len(sent) < 200:
                handler.wfile.write(b"0" * 1_000_000)
                sent.append(1)
    hub.answers[f"/painter/One/resolve/{COMMIT}/one.safetensors"] = (200, endless)
    found = client.get("/api/models/find", params={"q": "hf.co/painter/One"}).json()["repo"]
    assert found["pictures"]["kind"] == "Painter" and len(sent) < 100


def test_only_whole_models_are_offered(client, store, hub):
    names = ["Fox-Q8_0.gguf", "Fox-Q4_K_M.gguf", "fox.safetensors", "fox_vae.safetensors", "clip-l.gguf",
             "fox-lora.safetensors", "text_encoder.safetensors", "fox_unet.safetensors", "umt5.gguf",
             "a-00001-of-00002.safetensors", "unet/model.safetensors", "fox.ckpt", "ae.gguf"]
    hub.answers["/api/models/a/Fox?blobs=true"] = (200, described("a/Fox", *names))
    hub.answers[f"/a/Fox/resolve/{COMMIT}/Fox-Q4_K_M.gguf"] = (200, CONTENT["one.safetensors"])
    versions = client.get("/api/models/find", params={"q": "hf.co/a/Fox"}).json()["repo"]["versions"]
    assert [(v["name"], v["label"], v["balanced"]) for v in versions] == [
        ("hf.co/a/Fox:Fox-Q8_0.gguf", "Q8_0", False), ("hf.co/a/Fox:Fox-Q4_K_M.gguf", "Q4_K_M", True),
        ("hf.co/a/Fox:fox.safetensors", "fox", False)]


def test_one_that_asks_for_an_account_is_not_looked_at(client, store, hub):
    hub.answers["/api/models/painter/One?blobs=true"] = (
        200, described("painter/One", "one.safetensors", gated="auto"))
    found = client.get("/api/models/find", params={"q": ONE}).json()["repo"]
    assert found["restricted"] and found["pictures"]["kind"] == "" and store.looks == 0


def test_a_note_that_cannot_be_read_does_not_hide_the_others(client, store):
    from app import config
    installed(client)
    for name, text in (("a", "{"), ("b", "[]"), ("c", '{"name": "x", "kind": "gone", "files": {}}')):
        (Path(config.PICTURE_MODELS_DIR) / f"{name}.json").write_text(text)
    assert about(client)["installed"]


def test_each_kind_is_complete_and_each_file_is_needed():
    data = json.loads((Path(__file__).parents[1] / "picture_kinds.json").read_text())
    needed = {file for kind in data["kinds"].values() for file in kind["files"].values()}
    assert needed == set(data["files"])
    for name, file in data["files"].items():
        assert re.match(r"https://huggingface\.co/[\w.-]+/[\w.-]+/resolve/[0-9a-f]{40}/", file["url"]), name
        assert len(bytes.fromhex(file["sha256"])) == 32 and file["url"].endswith("/" + name), name
    for name, kind in data["kinds"].items():
        assert kind["makes"] in ("pictures", "video") and kind["room"] >= 1024 ** 3 and kind["has"], name
        assert kind["width"] % 16 == kind["height"] % 16 == 0 and kind["steps"], name
        assert ("frames" in kind, "fps" in kind) == ((kind["makes"] == "video",) * 2), name
        options = [kind["option"], *kind["files"], *kind["options"]]
        assert all(option.startswith("--") for option in options), name
