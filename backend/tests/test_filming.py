"""Generating video in the playground, with a small script in place of stable-diffusion.cpp."""
import json
import os
import time

import drawing_program
import pytest
from conftest import sse_events, texts, until, visit_until
from drawing_program import options_of

RUNS, TIMES = "/api/playground/runs", "/api/playground/times"
FILM = "hf.co/painter/Film:film.gguf"


@pytest.fixture()
def program(client, tmp_path, monkeypatch):
    """A folder with the script. `client` can make videos with the model FILM."""
    from app import config
    monkeypatch.setitem(config.OWN_PROGRAMS, "stable-diffusion.cpp", drawing_program.write(tmp_path))
    drawing_program.add_model(config.PICTURE_MODELS_DIR, FILM, "Wan 2.1 1.3B")
    return tmp_path


def body(text="a red fox runs", model=FILM, **film):
    return {"task": "film", "model": model, "text": text, "film": {"seed": 7, **film}}


def make(client, *args, **settings):
    response = client.post(RUNS, json=body(*args, **settings))
    assert response.status_code == 200, response.text
    return sse_events(response.text)


def uploads(client):
    from app import config
    return sorted(e.name for e in os.scandir(config.UPLOAD_DIR) if e.is_file())


def test_a_description_becomes_a_video_that_is_kept(client, program):
    events = make(client)
    [made] = [e for e in events if e["type"] == "made"]
    assert (events[0]["type"], events[-1]["reason"]) == ("started", "stop")
    assert events[-1]["stats"]["steps"] == 20
    assert texts(events, "status")[-2:] == ["Step 20 of 20", "Putting the frames together…"]

    run = client.get(f"{RUNS}/{events[-1]['run']}").json()
    assert (run["task"], run["title"]) == ("film", "a red fox runs")
    assert run["settings"]["film"] == {"shape": "landscape", "seconds": 2, "seed": 7}
    assert json.loads(run["results"][0]["content"]) == {"file": made["file"]}
    assert uploads(client) == [made["file"]]
    client.delete(f"{RUNS}/{run['id']}")
    assert uploads(client) == []


def test_the_program_gets_what_it_needs_for_a_video(client, program):
    make(client)
    [asked] = drawing_program.asked(program)
    options = options_of(asked)
    assert (options["-M"], options["-o"][-5:], options["--fps"]) == ("vid_gen", ".webm", "16")
    assert (options["-W"], options["-H"], options["--steps"]) == ("832", "480", "20")
    assert options.keys() >= {"--diffusion-model", "--t5xxl", "--vae", "--flow-shift"}
    assert "--vae-tiling" in asked["given"]  # without it, 2 seconds need 13 GB
    assert asked["words"] == "a red fox runs" and "--disable-image-metadata" in asked["given"]


@pytest.mark.parametrize("shape, size", [("portrait", ("480", "832")), ("square", ("624", "624"))])
@pytest.mark.parametrize("seconds, frames", [(1, "17"), (5, "81")])
def test_shape_length_and_steps_can_be_chosen(client, program, shape, size, seconds, frames):
    make(client, shape=shape, seconds=seconds, steps=3)
    options = options_of(drawing_program.asked(program)[0])
    assert (options["-W"], options["-H"]) == size
    assert (options["--video-frames"], options["--steps"]) == (frames, "3")


def test_the_browser_can_ask_for_a_part_of_the_video(client, program):
    [made] = [e for e in make(client) if e["type"] == "made"]
    url = f"/api/uploads/{made['file']}"
    whole = client.get(url)
    assert whole.headers["content-type"] == "video/webm" and whole.headers["accept-ranges"] == "bytes"
    assert "content-disposition" not in whole.headers
    part = client.get(url, headers={"Range": "bytes=10-19"})
    assert part.status_code == 206 and part.content == whole.content[10:20]


def test_a_video_is_finished_when_the_window_is_closed(client, program):
    visit_until(client, RUNS, body("wait for it"), "Step 2 of")
    (program / "go").touch()
    until(lambda: client.get(RUNS).json())
    assert len(uploads(client)) == 1


@pytest.mark.parametrize("task, kind", [("film", "Z-Image"), ("draw", "Wan 2.1 1.3B")])
def test_a_model_for_pictures_makes_no_video_and_the_other_way_round(client, program, task, kind):
    from app import config
    name = drawing_program.add_model(config.PICTURE_MODELS_DIR, "hf.co/painter/Other:other.gguf", kind)
    events = sse_events(client.post(RUNS, json={"task": task, "model": name, "text": "a fox"}).text)
    assert events[-1]["code"] == "model_error" and drawing_program.asked(program) == []


@pytest.mark.parametrize("changes", [
    {"film": {"seconds": 0}}, {"film": {"seconds": 6}}, {"film": {"count": 2}}, {"task": "draw"},
    {"text": ""}])
def test_impossible_settings_are_refused(client, changes):
    assert client.post(RUNS, json={**body(), **changes}).status_code == 422


def test_it_tells_how_long_earlier_videos_took(client, program):
    assert client.get(TIMES).json() == []
    make(client, seconds=1, steps=2)
    make(client, seconds=3)
    new, old = client.get(TIMES).json()
    assert (new["model"], new["seconds"], new["steps"]) == (FILM, 3, 20) and new["duration_s"] >= 0
    assert (old["seconds"], old["steps"]) == (1, 2)


@pytest.fixture()
def heat(program, background, monkeypatch):
    """How hot the graphics card is, as a list with one number. The limit is 80.

    It is cool at the end: `background` waits for the tests, also after a failure."""
    from app import config, device
    from app.services import drawing
    degrees = [50]
    monkeypatch.setattr(config, "MAX_GPU_TEMPERATURE", 80)
    monkeypatch.setattr(drawing, "_LOOK", 0.02)
    monkeypatch.setattr(device, "temperature", lambda: degrees[0])
    yield degrees
    degrees[0] = 50
    (program / "go").touch()


def state_of(asked):
    """T: it is halted."""
    with open(f"/proc/{asked['pid']}/stat", encoding="ascii") as file:
        return file.read().rpartition(")")[2].split()[0]


needs_proc = pytest.mark.skipif(not os.path.isdir("/proc/self"), reason="needs Linux")


@needs_proc
def test_the_program_is_halted_while_the_card_is_too_hot(client, program, heat, background):
    going = background(make, client, "wait for it")
    until(lambda: drawing_program.asked(program))
    [asked] = drawing_program.asked(program)
    time.sleep(0.1)
    assert state_of(asked) != "T"
    heat[0] = 80
    until(lambda: state_of(asked) == "T")
    (program / "go").touch()
    heat[0] = 71  # cooler, but it would be too hot again at once
    time.sleep(0.1)
    assert state_of(asked) == "T"
    heat[0] = 70
    events = going.result(10)
    hot = "The graphics card is at {} °C. Waiting until it is cooler…"
    said = texts(events, "status")
    at = said.index(hot.format(80))
    assert said[at:at + 3] == [hot.format(80), hot.format(71), "Step 2 of 20"]
    assert events[-1]["type"] == "done" and events[-1]["stats"]["cooling_s"] > 0


def test_waiting_for_the_card_to_cool_down_is_not_silence(client, program, heat, background, monkeypatch):
    from app.services import drawing
    monkeypatch.setattr(drawing, "_SILENT", 0.5)
    (program / "go").touch()
    heat[0] = 90
    going = background(make, client)
    time.sleep(1)
    heat[0] = 60
    assert going.result(10)[-1]["type"] == "done"


@needs_proc
def test_it_goes_on_if_the_card_does_not_get_much_cooler(client, program, heat, background, monkeypatch):
    """A halted program keeps the card awake, so it stays warm."""
    from app.services import drawing
    monkeypatch.setattr(drawing, "_LONG_ENOUGH", 0.5)
    going = background(make, client, "wait for it")
    until(lambda: drawing_program.asked(program))
    [asked] = drawing_program.asked(program)
    heat[0] = 80
    until(lambda: state_of(asked) == "T")
    (program / "go").touch()
    time.sleep(1)
    assert state_of(asked) == "T"  # still at the limit
    heat[0] = 79
    assert going.result(10)[-1]["type"] == "done"


@needs_proc
def test_a_halted_program_can_be_stopped(client, program, heat, background):
    going = background(make, client, "wait for it")
    until(lambda: drawing_program.asked(program))
    heat[0] = 90
    [asked] = drawing_program.asked(program)
    until(lambda: state_of(asked) == "T")
    [test] = client.get("/api/playground/tests").json()
    client.post(f"/api/playground/tests/{test['id']}/stop")
    assert going.result(10)[-1]["reason"] == "stopped"
    assert not os.path.exists(f"/proc/{asked['pid']}")


@needs_proc
def test_it_stays_halted_if_the_temperature_cannot_be_read_any_more(client, program, heat, background):
    going = background(make, client, "wait for it")
    until(lambda: drawing_program.asked(program))
    heat[0] = 90
    [asked] = drawing_program.asked(program)
    until(lambda: state_of(asked) == "T")
    heat[0] = None
    time.sleep(0.1)
    assert state_of(asked) == "T"
    heat[0] = 60
    (program / "go").touch()
    assert going.result(10)[-1]["type"] == "done"


@pytest.mark.parametrize("limit, degrees", [(0, 99), (80, None)])
def test_without_a_limit_or_a_temperature_it_just_runs(client, program, heat, monkeypatch, limit, degrees):
    from app import config
    monkeypatch.setattr(config, "MAX_GPU_TEMPERATURE", limit)
    heat[0] = degrees
    events = make(client)
    assert events[-1]["type"] == "done" and "cooling_s" not in events[-1]["stats"]
