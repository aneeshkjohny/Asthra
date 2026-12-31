"""Speech becomes text in a process of its own. The model is a tiny one, whose answer is known."""
import asyncio
import math
import os
import sys
import tempfile
import wave

import pytest
import whisper_files

pytest.importorskip("onnxruntime")
np = pytest.importorskip("numpy")
RATE = 16_000
USUAL = [{"from": 0.0, "to": 2.0, "text": "Hello world."}, {"from": 2.0, "to": 4.0, "text": "Goodbye."}]


def talk(seconds):
    """Something as loud and as quiet as speech: four "syllables" a second."""
    t = np.arange(round(seconds * RATE)) / RATE
    return 0.3 * np.sin(2 * math.pi * 200 * t) * np.maximum(0, np.sin(2 * math.pi * 2 * t)) ** 2


@pytest.fixture()
def listen(client, monkeypatch, tmp_path):
    """Give a sound to a model. Nothing may be left of it."""
    from app.onnx import isolated

    folder = tmp_path / "temporary"
    folder.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(folder))

    def listen(values, language=None, files=None, **model):
        paths = {}
        for name, content in ({**whisper_files.files(**model), **(files or {})}).items():
            path = tmp_path / name.split("/")[-1]
            paths[path.name.split("_model")[0].split(".")[0]] = path
            path.write_bytes(content)
        with wave.open(str(tmp_path / "sound.wav"), "wb") as file:
            file.setparams((1, 2, RATE, 0, "NONE", ""))
            file.writeframes((np.asarray(values) * 32767).astype("<i2").tobytes())

        async def work():
            sound = str(tmp_path / "sound.wav")
            return [part async for part in isolated.transcribe(
                {role: str(path) for role, path in paths.items()}, sound, language)]
        return asyncio.run(work())
    yield listen
    assert list(folder.iterdir()) == []


def heard(parts):
    return [part for part in parts if "text" in part]


def test_the_sentences_come_with_their_times(listen):
    parts = listen(talk(4))
    assert parts[0] == {"language": "en"}
    assert heard(parts) == USUAL
    assert parts[-1] == {"at": 4.0}


def test_a_long_sound_is_heard_in_pieces_that_begin_where_the_last_sentence_ended(listen):
    says = (0.0, "ĠHello", 20.0, 20.0, "ĠGood", "bye", 28.0, 28.0)
    assert [(part["from"], part["to"]) for part in heard(listen(talk(58), says=says))] == [
        (0, 20), (20, 28), (28, 48), (48, 56), (56, 58)], "and none after the end of the sound"


def test_a_sentence_that_a_piece_cuts_off_is_heard_again_from_its_start(listen):
    says = (0.0, "ĠHello", 20.0, 20.0, "ĠGood", "bye")
    assert [(part["from"], part["to"], part["text"]) for part in heard(listen(talk(38), says=says))] == [
        (0, 20, "Hello"), (20, 38, "Hello")], "and no half of it before"


def test_a_model_that_gets_nowhere_does_not_go_on_for_ever(listen):
    parts = listen(talk(40), says=(0.0, "ĠHello", 0.02, 0.02, "ĠGood"))
    assert len(heard(parts)) < 10 and parts[-1]["at"] == 40


def test_a_sentence_without_an_end_goes_to_the_end_of_the_piece(listen):
    assert heard(listen(talk(5), says=(1.0, "ĠHello", "Ġworld"))) == [
        {"from": 1.0, "to": 5.0, "text": "Hello world"}]


@pytest.mark.parametrize("values", [
    np.zeros(40 * RATE), np.random.default_rng(1).normal(0, 0.01, 40 * RATE),
    0.1 * np.sin(np.arange(40 * RATE) / 20)], ids=["silence", "noise", "a tone"])
def test_a_sound_in_which_nobody_speaks_gives_no_text(listen, values):
    assert listen(values) == [{"at": 30.0}, {"at": 40.0}]


def test_silence_between_two_sentences_is_passed_over(listen):
    parts = heard(listen(np.concatenate([talk(4), np.zeros(56 * RATE), talk(4)])))
    assert [part["from"] for part in parts if part["text"] == "Hello world."] == [0, 60]


@pytest.mark.parametrize(("asked", "speaks", "told"), [(None, "de", "de"), ("de", "en", "de")])
def test_the_language_is_found_unless_it_is_given(listen, asked, speaks, told):
    assert listen(talk(4), asked, language_of_model=speaks)[0] == {"language": told}


def test_a_model_for_english_only(listen):
    assert heard(listen(talk(4), only_english=True)) == USUAL
    assert why_not(lambda: listen(talk(4), "de", only_english=True)) == "knows only English."


def test_a_language_that_the_model_does_not_know(listen):
    assert why_not(lambda: listen(talk(4), "fr")) == "does not know this language."


def test_words_in_other_alphabets(listen):
    assert heard(listen(talk(4), says=(0.0, "ĠÃ¼ber", 2.0)))[0]["text"] == "über"


def test_a_model_that_repeats_itself_is_stopped(listen):
    [sentence] = heard(listen(talk(4), says=(0.0, *["Ġyou"] * 400)))
    assert sentence["text"].count("you") <= 224


def why_not(work):
    from app.onnx import Unusable

    with pytest.raises(Unusable) as refused:
        work()
    return str(refused.value)


@pytest.mark.parametrize(("name", "content", "says"), [
    ("tokenizer.json", b"no JSON", "is damaged, or is no Whisper model"),
    ("tokenizer.json", b'{"model": {"vocab": {}}, "added_tokens": []}', "is damaged, or is no Whisper model"),
    ("config.json", b"[]", "is damaged, or is no Whisper model"),
    ("config.json", b'{"num_mel_bins": -5, "d_model": 1, "decoder_attention_heads": 1}', "is damaged"),
    ("onnx/encoder_model_int8.onnx", b"nothing", "is damaged, or is no ONNX model"),
    ("onnx/encoder_model_int8.onnx", whisper_files.encoder(bands=81), "cannot be run with a sound"),
    ("onnx/decoder_model_merged_int8.onnx", whisper_files.encoder(), "is damaged, or is no Whisper model"),
])
def test_files_that_do_not_fit_say_so(listen, name, content, says):
    assert says in why_not(lambda: listen(talk(4), files={name: content}))


def test_a_crash_in_the_middle_is_told(listen, monkeypatch):
    from app.onnx import isolated

    code = "print('{\"language\": \"en\"}', flush=True); import os; os.abort()"
    monkeypatch.setattr(isolated, "LISTEN", [sys.executable, "-c", code])
    assert "stopped unexpectedly" in why_not(lambda: listen(talk(4)))


def test_each_piece_has_its_time_limit(listen, monkeypatch):
    from app.onnx import isolated

    code = "import time\nfor _ in range(4): time.sleep(0.6); print('{\"at\": 1}', flush=True)\n"
    monkeypatch.setattr(isolated, "PIECE_AFTER", 2)
    monkeypatch.setattr(isolated, "LISTEN", [sys.executable, "-c", code])
    assert len(listen(talk(4))) == 4
    monkeypatch.setattr(isolated, "LISTEN", [sys.executable, "-c", code + "time.sleep(60)"])
    assert "took too long" in why_not(lambda: listen(talk(4)))


def test_whoever_stops_listening_ends_the_process(listen, monkeypatch, tmp_path):
    from app.onnx import isolated

    code = ("import os, time; open('" + str(tmp_path / "pid") + "', 'w').write(str(os.getpid())); "
            "print('{\"at\": 1}', flush=True); time.sleep(60)")
    monkeypatch.setattr(isolated, "LISTEN", [sys.executable, "-c", code])

    async def stop():
        parts = isolated.transcribe({}, "sound", None)
        assert await anext(parts) == {"at": 1}
        await parts.aclose()
    asyncio.run(stop())
    with pytest.raises(ProcessLookupError):
        os.kill(int((tmp_path / "pid").read_text()), 0)


def test_the_spectrogram_has_the_values_of_the_original(client):
    """Those of OpenAI's own filters, and of its spectrogram for this sound."""
    from app.onnx import listen

    for bands, highest, sums in ((80, 0.025880683, 1.9), (128, 0.04168175, 3.2)):
        filters = listen.filters(bands)
        assert filters.shape == (bands, 201) and abs(filters.max() - highest) < 1e-7
        assert abs(filters.sum() - sums) < 0.2
    sound = np.sin(np.arange(RATE) ** 2 / 40_000).astype(np.float32)  # from low to high
    found = listen.spectrogram(sound, 80)
    assert found.shape == (80, 100) and found.dtype == np.float32
    assert found.argmax(axis=0)[10] < found.argmax(axis=0)[50] < found.argmax(axis=0)[90]
