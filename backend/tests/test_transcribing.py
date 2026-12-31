"""The playground writes down what is said in a sound."""
import io
import json
import os
import threading
import wave
import zipfile
from pathlib import Path

import pytest
import whisper_files
from conftest import sse_events, until

pytest.importorskip("onnxruntime")
np = pytest.importorskip("numpy")
TINY, OTHER = "hf.co/talker/Tiny:int8", "hf.co/talker/Other:int8"
SAID = [{"from": 0.0, "to": 2.0, "text": "Hello world."}, {"from": 2.0, "to": 4.0, "text": "Goodbye."}]


def speech(seconds=4.0, loudness=0.3):
    t = np.arange(round(seconds * 16_000)) / 16_000
    values = loudness * np.sin(1257 * t) * np.maximum(0, np.sin(13 * t)) ** 2
    file = io.BytesIO()
    with wave.open(file, "wb") as w:
        w.setparams((1, 2, 16_000, 0, "NONE", ""))
        w.writeframes((values * 32767).astype("<i2").tobytes())
    return file.getvalue()


def upload(client, data=None):
    file = ("a.wav", data or speech(), "audio/wav")
    return client.post("/api/upload/sound", files={"file": file}).json()["id"]


@pytest.fixture()
def models(client):
    from app import config
    whisper_files.keep(config.SPEECH_MODELS_DIR, TINY)
    whisper_files.keep(config.SPEECH_MODELS_DIR, OTHER, says=(0.0, "ĠHello", 1.0), language_of_model="de")


def run(client, sound, model=TINY, **more):
    body = {"task": "transcribe", "model": model, "sound": sound, **more}
    reply = client.post("/api/playground/runs", json=body)
    assert reply.is_success, reply.text
    return sse_events(reply.text)


def said(events):
    return [{k: e[k] for k in ("from", "to", "text")} for e in events if e["type"] == "heard"]


def runs(client):
    return client.get("/api/playground/runs").json()


def test_the_sentences_arrive_and_are_saved(client, models):
    sound = upload(client)
    events = run(client, sound)
    assert said(events) == SAID
    assert "Listening… 100%" in [e.get("text") for e in events]
    done = events[-1]
    assert done["type"] == "done" and done["stats"]["language"] == "en" and done["stats"]["sound_s"] == 4
    saved = client.get(f"/api/playground/runs/{done['run']}").json()
    assert saved["title"] == "Hello world. Goodbye." and saved["input"] == {"text": "", "sound": sound}
    assert saved["settings"] == {"temperature": 0.2, "hear": {}}
    [result] = saved["results"]
    assert [json.loads(line) for line in result["content"].splitlines()] == SAID


def test_another_model_hears_the_same(client, models):
    events = run(client, upload(client), hear={"language": "en"})
    reply = client.post(f"/api/playground/runs/{events[-1]['run']}/results", json={"model": OTHER})
    events = sse_events(reply.text)
    assert said(events) == [{"from": 0.0, "to": 1.0, "text": "Hello"}]
    assert events[-1]["stats"]["language"] == "en", "the one that was asked for"
    assert len(client.get(f"/api/playground/runs/{events[-1]['run']}").json()["results"]) == 2


def test_nothing_said_is_a_result_too(client, models):
    events = run(client, upload(client, speech(40, loudness=0)))
    assert said(events) == [] and events[-1]["type"] == "done"
    assert [r["title"] for r in runs(client)] == ["Nobody speaks"]


def test_a_sound_goes_with_its_run(client, models):
    from app import config
    sound = upload(client)
    first, second = (run(client, sound)[-1]["run"] for _ in range(2))
    with zipfile.ZipFile(io.BytesIO(client.get("/api/export").content)) as exported:
        assert any(sound in name for name in exported.namelist())
    client.delete(f"/api/playground/runs/{first}")
    assert os.path.exists(os.path.join(config.UPLOAD_DIR, sound))
    client.delete(f"/api/playground/runs/{second}")
    assert not os.path.exists(os.path.join(config.UPLOAD_DIR, sound))


def test_why_it_does_not_work(client, models):
    from app import config
    sound = upload(client)
    for body, code, says in (
            ({"model": "m1"}, "model_error", "is not one of your models for speech"),
            ({"sound": "0" * 32 + ".wav"}, "no_sound", "no longer there"),
            ({"hear": {"language": "fr"}}, "model_error", "Tiny:int8 does not know this language")):
        last = run(client, **{"sound": sound, **body})[-1]
        assert (last["type"], last["code"]) == ("error", code) and says in last["text"]
    [encoder] = {p for p in Path(config.SPEECH_MODELS_DIR).iterdir() if "encoder" in p.name}
    encoder.unlink()
    assert "is not one of your models" in run(client, sound)[-1]["text"], "a part of it is missing"
    assert runs(client) == []


@pytest.mark.parametrize("body", [
    {}, {"text": "x"}, {"task": "make", "sound": "0" * 32 + ".wav"},
    {"sound": "../../asthra.db"}, {"sound": "0" * 32 + ".png"}, {"sound": "0" * 32 + ".wav", "text": "x"},
    {"sound": "0" * 32 + ".wav", "hear": {"language": "../x"}},
    {"sound": "0" * 32 + ".wav", "hear": {"pitch": 1}},
    {"task": "make", "text": "x", "sound": "0" * 32 + ".wav"}, {"task": "make", "text": "x", "hear": {}}])
def test_what_is_no_such_test_is_refused(client, body):
    sent = {"task": "transcribe", "model": TINY, **body}
    assert client.post("/api/playground/runs", json=sent).status_code == 422


def test_it_ends_when_nobody_listens_any_more(client, models, monkeypatch, tmp_path):
    import sys

    from app.onnx import isolated
    from app.services import playground
    pid = tmp_path / "pid"
    code = (f"import os, time; open({str(pid)!r}, 'w').write(str(os.getpid())); "
            "print('{\"at\": 1}', flush=True); time.sleep(60)")
    monkeypatch.setattr(isolated, "LISTEN", [sys.executable, "-c", code])
    thread = threading.Thread(target=run, args=(client, upload(client)))
    thread.start()
    until(lambda: pid.exists() and pid.read_text())
    [test] = playground._running
    client.portal.call(test.end, "interrupted")
    thread.join(10)
    with pytest.raises(ProcessLookupError):
        os.kill(int(pid.read_text()), 0)
    assert runs(client) == []


def test_the_models_need_no_ollama_and_stay_when_everything_is_deleted(client, models, ollama):
    assert [m["name"] for m in client.get("/api/models/speech").json()["models"]] == [OTHER, TINY]
    assert client.get("/api/models/speech").json()["models"][0]["installed"]
