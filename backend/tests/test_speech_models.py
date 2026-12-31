"""Models for speech: Whisper, as it is on Hugging Face in several files. No test reaches the internet."""
import hashlib
import json
from pathlib import Path

import pytest
import whisper_files
from test_model_downloads import jobs, until

COMMIT = "d" * 40
NAME = "hf.co/talker/Whisper-Tiny:int8"
FILES = {name: data.ljust(3000) if name.endswith(".json") else data
         for name, data in whisper_files.files().items()}


def described(repo, sizes, **more):
    """What Hugging Face says about a model. It gives no checksum for the small files."""
    return {"id": repo, "sha": COMMIT, "pipeline_tag": "automatic-speech-recognition", "downloads": 7,
            "config": {"model_type": "whisper"}, "cardData": {"license": "apache-2.0"},
            "siblings": [{"rfilename": name, "size": size} | (
                {"lfs": {"sha256": hashlib.sha256(FILES.get(name, b"")).hexdigest()}}
                if name.endswith(".onnx") else {}) for name, size in sizes.items()], **more}


@pytest.fixture()
def talker(client, hub):
    hub.answers["/api/models/talker/Whisper-Tiny?blobs=true"] = (
        200, described("talker/Whisper-Tiny", {name: len(data) for name, data in FILES.items()}))
    for name, data in FILES.items():
        hub.answers[f"/talker/Whisper-Tiny/resolve/{COMMIT}/{name}"] = (200, data)
    return hub


def find(client, name):
    return client.get("/api/models/find", params={"q": name}).json()["repo"]


def install(client, name=NAME):
    return client.post("/api/models/speech", params={"name": name})


def installed(client, name=NAME):
    job = install(client, name).json()
    return until(lambda: next((j for j in jobs(client)
                               if j["id"] == job["id"] and j["state"] != "running"), None))


def listed(client):
    return client.get("/api/models/speech").json()["models"]


def kept():
    from app import config
    folder = Path(config.SPEECH_MODELS_DIR)
    return sorted(path.name for path in folder.iterdir()) if folder.exists() else []


def test_looking_at_a_model_shows_its_versions(client, talker):
    found = find(client, "https://huggingface.co/talker/Whisper-Tiny")
    size = sum(len(data) for data in FILES.values())
    assert found["capabilities"] == ["transcribe"] and found["licence"] == "apache-2.0" and found["speech"]
    assert found["pictures"] is None
    assert found["versions"] == [{"name": NAME, "label": "int8", "size": size, "balanced": True}]
    assert kept() == [] and len(talker.asked) == 1


def test_a_model_is_downloaded_listed_and_removed(client, talker):
    pytest.importorskip("onnxruntime")
    assert client.get("/api/models/speech").json() == {"models": [], "lacking": ""}
    how = installed(client)
    size = sum(len(data) for data in FILES.values())
    assert (how["state"], how["done"], how["total"], how["error"]) == ("done", size, size, "")
    assert listed(client) == [{"name": NAME, "licence": "apache-2.0", "size": size, "missing": 0,
                               "removable": size, "installed": True}]
    assert len(kept()) == 6, "the five files, and a note"
    assert install(client).status_code == 409
    assert client.delete("/api/models/speech", params={"name": NAME}).is_success and kept() == []
    assert client.delete("/api/models/speech", params={"name": NAME}).status_code == 404


def test_a_download_that_failed_goes_on(client, talker):
    pytest.importorskip("onnxruntime")
    path = f"/talker/Whisper-Tiny/resolve/{COMMIT}/onnx/decoder_model_merged_int8.onnx"
    right = talker.answers[path]
    talker.answers[path] = (200, b"x" * len(right[1]))
    assert "not the expected" in installed(client)["error"]
    [model] = listed(client)
    assert not model["installed"] and model["missing"] == len(right[1]) + 3 * 3000, "it stopped there"
    talker.answers[path] = right
    assert installed(client)["state"] == "done"


def test_which_versions_are_offered(client, hub):
    """Whole ones that a processor can use, from any publisher, in a folder or not."""
    parts = {"_int8": 80, "_quantized": 80, "_uint8": 80, "_q4": 140, "_fp16": 150, "_q4f16": 70,
             "_bnb4": 139, "": 290}
    names = {f"onnx/{part}{kind}.onnx": size for kind, size in parts.items()
             for part in ("encoder_model", "decoder_model_merged")}
    small = {"config.json": 1, "generation_config.json": 1, "tokenizer.json": 1}
    hub.answers["/api/models/a/Many?blobs=true"] = (200, described("a/Many", names | small))
    assert [(v["label"], v["size"], v["balanced"]) for v in find(client, "hf.co/a/Many")["versions"]] == [
        ("int8", 163, True), ("q4", 283, False), ("fp32", 583, False)]

    split = names | small | {"onnx/encoder_model.onnx_data": 2 ** 31}
    del split["onnx/encoder_model_int8.onnx"], split["onnx/decoder_model_merged_q4.onnx"]
    hub.answers["/api/models/a/Split?blobs=true"] = (200, described("a/Split", split))
    assert [v["label"] for v in find(client, "hf.co/a/Split")["versions"]] == ["quantized"]

    flat = {name.removeprefix("onnx/"): size for name, size in names.items()} | small
    hub.answers["/api/models/a/Flat?blobs=true"] = (200, described("a/Flat", flat))
    assert len(find(client, "hf.co/a/Flat")["versions"]) == 3


@pytest.mark.parametrize("change", [
    {"config": {"model_type": "parakeet"}}, {"siblings": [{"rfilename": "model.onnx", "size": 5}]}])
def test_a_model_for_speech_that_asthra_cannot_use(client, hub, change):
    sizes = {name: len(data) for name, data in FILES.items()}
    hub.answers["/api/models/a/Other?blobs=true"] = (200, described("a/Other", sizes, **change))
    found = find(client, "hf.co/a/Other")
    assert found["speech"] and found["versions"] == []


def test_models_for_speech_are_found_by_words(client, hub):
    good = described("talker/Whisper-Tiny", dict.fromkeys(FILES, 0))
    other = described("a/Other", {"model.onnx": 0}, config={"model_type": "parakeet"})
    asked = []

    def answer(handler):
        asked.append(handler.path)
        body = [good, other] if "speech-recognition" in handler.path else []
        data = json.dumps(body).encode()
        handler.send_response(200)
        handler.send_header("Content-Length", str(len(data)))
        handler.end_headers()
        handler.wfile.write(data)
    hub.answers["*"] = (200, answer)
    models = client.get("/api/models/find", params={"q": "whisper tiny"}).json()["models"]
    assert [(m["id"], m["capabilities"]) for m in models] == [("talker/Whisper-Tiny", ["transcribe"])]
    assert len(asked) == 4


def test_what_cannot_be_downloaded(client, talker, monkeypatch):
    from app import speech_models
    pytest.importorskip("onnxruntime")
    for odd in ("llama3.2:3b", "hf.co/talker/Whisper-Tiny", "../../etc/passwd"):
        assert install(client, odd).status_code == 422
    assert install(client, NAME.replace("int8", "q4")).status_code == 502
    talker.answers[f"/talker/Whisper-Tiny/resolve/{COMMIT}/config.json"] = (404, b"")
    assert install(client).status_code == 502
    monkeypatch.setattr(speech_models, "_there_is_onnx", lambda: False)
    assert install(client).status_code == 409 and "no ONNX Runtime" in install(client).json()["detail"]
    assert "no ONNX Runtime" in client.get("/api/models/speech").json()["lacking"]
    assert kept() == []
