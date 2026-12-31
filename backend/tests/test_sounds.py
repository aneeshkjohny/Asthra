"""Sound for the playground: one channel, 16,000 values a second, 16 bits each."""
import io
import os
import wave

import pytest


def wav(seconds=0.5, rate=16_000, channels=1, width=2):
    file = io.BytesIO()
    with wave.open(file, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(width)
        w.setframerate(rate)
        w.writeframes(bytes(round(seconds * rate) * channels * width))
    return file.getvalue()


def send(client, data, name="speech.wav"):
    return client.post("/api/upload/sound", files={"file": (name, data, "audio/wav")})


def uploads(client):
    from app import config
    return [e.name for e in os.scandir(config.UPLOAD_DIR) if e.is_file()]


def test_a_sound_is_kept_and_can_be_played_from_any_place(client):
    data = wav(1.5)
    sent = send(client, data).json()
    assert sent["seconds"] == 1.5 and uploads(client) == [sent["id"]]
    whole = client.get(f"/api/uploads/{sent['id']}")
    assert whole.headers["content-type"] == "audio/wav" and whole.content == data
    assert "content-disposition" not in whole.headers
    assert whole.headers["content-security-policy"] == "sandbox"
    part = client.get(f"/api/uploads/{sent['id']}", headers={"Range": "bytes=44-53"})
    assert part.status_code == 206 and part.content == data[44:54]


def test_its_name_does_not_matter(client):
    assert send(client, wav(), "../../x.html").json()["id"].endswith(".wav")


@pytest.mark.parametrize("data", [
    wav(channels=2), wav(rate=44_100), wav(width=1), wav(0), b"", b"RIFF", b"ID3 an MP3 file", wav()[:-100],
    wav().replace(b"\x01\x00\x01\x00", b"\x03\x00\x01\x00", 1),  # numbers of another kind
], ids=["stereo", "another rate", "8 bits", "no sound", "empty", "a part", "an MP3", "cut off", "floats"])
def test_anything_else_is_refused_and_not_kept(client, data):
    reply = send(client, data)
    assert reply.status_code == 415 and "WAV" in reply.json()["detail"]
    assert uploads(client) == []


def test_a_sound_can_be_too_long(client, monkeypatch):
    from app import sound
    monkeypatch.setattr(sound, "LONGEST", 1)
    assert send(client, wav(1)).status_code == 200
    reply = send(client, wav(1.1))
    assert reply.status_code == 413 and "minutes" in reply.json()["detail"]
    assert len(uploads(client)) == 1


def test_the_limit_for_uploads_holds_too(client, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "MAX_UPLOAD", 1000)
    assert send(client, wav()).status_code == 413 and uploads(client) == []
