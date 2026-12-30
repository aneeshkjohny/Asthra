"""Models for pictures and video. Each has several files, and some share one. No test reaches the internet."""
import hashlib
import json
import re
import threading
from pathlib import Path

import pytest
from test_model_downloads import ended, jobs, until

CONTENT = {"one": b"1" * 300_000, "two": b"2" * 200_000, "both": b"b" * 400_000}
OF = {"Painter One": ["one", "both"], "Painter Two": ["both", "two"]}


class Store:
    """In place of Hugging Face. `ranges`: what was asked for of each file, in this order."""

    def __init__(self, hub):
        self.ranges, self.hub = [], hub
        self.go_on = threading.Event()
        for name in CONTENT:
            self.sends(name)

    def sends(self, name, content=None, stops_at=None, ignores_range=False, waits=False):
        content = CONTENT[name] if content is None else content

        def answer(handler):
            asked = handler.headers.get("Range")
            self.ranges.append((name, asked))
            begin = int(re.fullmatch(r"bytes=(\d+)-", asked)[1]) if asked and not ignores_range else 0
            handler.send_response(206 if begin else 200)
            handler.send_header("Content-Length", str(len(content) - begin))
            handler.end_headers()
            handler.wfile.write(content[begin:stops_at() if callable(stops_at) else stops_at])
            if waits:
                self.go_on.wait(20)
        self.hub.answers[f"/{name}"] = (200, answer)


@pytest.fixture()
def store(hub, monkeypatch):
    from app import fetching, hugging_face, picture_models, programs
    monkeypatch.setattr(fetching, "_PAUSE", 0)
    monkeypatch.setattr(picture_models, "_MODELS", {name: {
        "makes": "pictures", "maker": "somebody", "page": "https://example.org", "licence": "MIT",
        "memory": 5, "files": {"--diffusion-model": first, "--vae": second}}
        for name, (first, second) in OF.items()})
    monkeypatch.setattr(picture_models, "_FILES", {name: {
        "url": f"{hugging_face.ADDRESS}/{name}", "size": len(content),
        "sha256": hashlib.sha256(content).hexdigest()} for name, content in CONTENT.items()})
    monkeypatch.setattr(programs, "_lacking", lambda build: "")
    store = Store(hub)
    yield store
    store.go_on.set()


def install(client, name="Painter One"):
    return client.post("/api/models/pictures", params={"name": name})


def remove(client, name="Painter One"):
    return client.delete("/api/models/pictures", params={"name": name})


def end_of(client, job):
    ended = [j for j in jobs(client) if j["id"] == job["id"] and j["state"] != "running"]
    return ended[0] if ended else None


def installed(client, name="Painter One"):
    """Download it and wait. Returns how that ended, and forgets it."""
    job = install(client, name).json()
    how = until(lambda: end_of(client, job))
    client.delete(f"/api/models/downloads/{job['id']}")
    return how


def about(client, name="Painter One"):
    return next(m for m in client.get("/api/models/pictures").json()["models"] if m["name"] == name)


def files():
    from app import config
    folder = Path(config.PICTURE_MODELS_DIR)
    return {p.name: p.read_bytes() for p in folder.iterdir()} if folder.exists() else {}


def test_nothing_is_asked_for_before_somebody_agrees(client, store):
    assert about(client) == {
        "name": "Painter One", "makes": "pictures", "maker": "somebody", "page": "https://example.org",
        "licence": "MIT", "memory": 5, "size": 700_000, "missing": 700_000, "removable": 0,
        "installed": False}
    assert store.ranges == [] and files() == {}


def test_a_file_that_two_models_need_is_there_once(client, store):
    how = installed(client)
    assert (how["state"], how["name"], how["done"], how["total"]) == ("done", "Painter One", 700_000, 700_000)
    assert files() == {name: CONTENT[name] for name in ("one", "both")}
    assert about(client) == about(client) | {"missing": 0, "removable": 700_000, "installed": True}
    assert about(client, "Painter Two") == about(client, "Painter Two") | {
        "missing": 200_000, "removable": 0, "installed": False}
    assert install(client).status_code == 409

    assert installed(client, "Painter Two")["state"] == "done"
    assert store.ranges == [("one", None), ("both", None), ("two", None)]
    assert about(client)["removable"] == 300_000
    assert remove(client).is_success and set(files()) == {"both", "two"}
    assert remove(client).status_code == 404
    assert remove(client, "Painter Two").is_success and files() == {}


def test_two_downloads_at_once_do_not_fetch_a_file_twice(client, store):
    store.sends("both", stops_at=1000, waits=True)
    first = install(client, "Painter Two").json()
    until(lambda: store.ranges)
    second = install(client, "Painter One").json()
    until(lambda: ("one", None) in store.ranges)
    store.sends("both")
    assert client.delete(f"/api/models/downloads/{first['id']}").is_success  # the other one goes on with it
    assert until(lambda: end_of(client, second))["state"] == "done"
    assert files() == {name: CONTENT[name] for name in ("one", "both")}
    assert store.ranges == [("both", None), ("one", None), ("both", "bytes=1000-")]


def test_a_download_that_broke_off_goes_on_from_there(client, store):
    store.sends("both", stops_at=150_000)
    how = installed(client)
    assert how["state"] == "failed" and "broke off" in how["error"]
    assert files() == {"one": CONTENT["one"], "both.part": CONTENT["both"][:150_000]}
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
    store.sends("one", stops_at=1000)
    installed(client)
    store.sends("one", ignores_range=True)
    assert installed(client)["state"] == "done"
    assert files()["one"] == CONTENT["one"]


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
    folder = Path(config.PICTURE_MODELS_DIR)
    folder.mkdir(parents=True)
    (folder / "one.part").write_bytes(CONTENT["one"])
    (folder / "both.part").write_bytes(b"x" * 400_000)
    how = installed(client)
    assert how["state"] == "failed" and set(files()) == {"one"} and store.ranges == []
    assert installed(client)["state"] == "done"


def test_a_full_disk(client, store, monkeypatch):
    from app.controllers import incoming
    asked = []
    monkeypatch.setattr(incoming, "check_space", asked.append)
    installed(client)
    install(client, "Painter Two")
    ended(client)
    assert asked == [700_000, 200_000], "only what is missing"
    monkeypatch.undo()
    monkeypatch.setattr(incoming, "_KEEP_FREE", 1 << 60)
    assert install(client, "Wan 2.1 1.3B").status_code in (409, 507)


def test_what_cannot_be_downloaded(client, store, monkeypatch):
    from app import programs
    assert install(client, "Other").status_code == 404 and remove(client, "Other").status_code == 404
    monkeypatch.setattr(programs, "_lacking", lambda build: "This Linux is too old")
    answer = install(client)
    assert answer.status_code == 409 and answer.json()["detail"] == "This Linux is too old"
    assert client.get("/api/models/pictures").json()["lacking"] == "This Linux is too old"
    assert store.ranges == []


def test_each_file_in_the_list_is_fixed_and_needed():
    data = json.loads((Path(__file__).parents[1] / "picture_models.json").read_text())
    needed = [file for model in data["models"].values() for file in model["files"].values()]
    assert set(needed) == set(data["files"])
    for name, file in data["files"].items():
        assert re.match(r"https://huggingface\.co/[\w.-]+/[\w.-]+/resolve/[0-9a-f]{40}/", file["url"]), name
        assert len(bytes.fromhex(file["sha256"])) == 32 and file["url"].endswith("/" + name), name
    for name, model in data["models"].items():
        assert model["makes"] in ("pictures", "video") and model["memory"] > 1_000_000_000, name
        assert model["width"] % 16 == model["height"] % 16 == 0 and model["steps"], name
        assert ("frames" in model, "fps" in model) == ((model["makes"] == "video",) * 2), name
        assert {"--diffusion-model", "--vae"} < set(model["files"]) and all(
            option.startswith("--") for option in (*model["files"], *model["options"])), name
