"""Generating pictures in the playground, with a small script in place of stable-diffusion.cpp."""
import json
import os
import time
import zipfile
from io import BytesIO

import drawing_program
import pytest
from conftest import running_app, sse_events, texts, until, visit_until

RUNS, TESTS = "/api/playground/runs", "/api/playground/tests"
ONE = "hf.co/painter/One:one.gguf"


@pytest.fixture()
def program(client, tmp_path, monkeypatch):
    """A folder with the script. `client` can make pictures with the model ONE."""
    from app import config
    monkeypatch.setitem(config.OWN_PROGRAMS, "stable-diffusion.cpp", drawing_program.write(tmp_path))
    drawing_program.add_model(config.PICTURE_MODELS_DIR)
    return tmp_path


def body(text="a red fox", model=ONE, **draw):
    return {"task": "draw", "model": model, "text": text, "draw": {"seed": 7, **draw}}


def draw(client, *args, **settings):
    response = client.post(RUNS, json=body(*args, **settings))
    assert response.status_code == 200, response.text
    return sse_events(response.text)


def uploads(client):
    from app import config
    return sorted(e.name for e in os.scandir(config.UPLOAD_DIR) if e.is_file())


def is_there(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def options_of(asked):
    given = [part for part in asked["given"] if part != "--disable-image-metadata"]
    return dict(zip(given[::2], given[1::2], strict=True))


def test_a_description_becomes_a_picture_that_is_kept(client, program):
    events = draw(client)
    [made] = [e for e in events if e["type"] == "made"]
    assert events[-1]["type"] == "done" and events[-1]["reason"] == "stop"
    assert events[-1]["stats"]["steps"] == 8 and events[-1]["stats"]["duration_s"] >= 0
    picture = client.get(f"/api/uploads/{made['file']}")
    assert picture.headers["content-type"] == "image/png" and picture.content.startswith(b"\x89PNG")

    run = client.get(f"{RUNS}/{events[-1]['run']}").json()
    assert (run["task"], run["title"], run["input"]) == ("draw", "a red fox", {"text": "a red fox"})
    assert run["settings"]["draw"] == {"shape": "square", "count": 1, "seed": 7}
    [result] = run["results"]
    assert json.loads(result["content"]) == {"file": made["file"]}


def test_the_program_gets_the_files_and_the_usual_options_of_the_kind(client, program):
    draw(client)
    [asked] = drawing_program.asked(program)
    options = options_of(asked)
    assert options.keys() >= {"--diffusion-model", "--llm", "--vae"}
    assert all(os.path.isfile(options[name]) for name in ("--diffusion-model", "--llm", "--vae"))
    assert (options["-W"], options["-H"], options["--steps"], options["-b"]) == ("1024", "1024", "8", "1")
    assert (options["-s"], options["--cfg-scale"]) == ("7", "1")
    assert "--disable-image-metadata" in asked["given"]  # whoever gets the picture does not get the words


@pytest.mark.parametrize("shape, size", [("landscape", ("1280", "832")), ("portrait", ("832", "1280"))])
def test_shape_number_and_steps_can_be_chosen(client, program, shape, size):
    events = draw(client, shape=shape, count=3, steps=5)
    options = options_of(drawing_program.asked(program)[0])
    assert ((options["-W"], options["-H"]), options["-b"], options["--steps"]) == (size, "3", "5")
    assert len({e["file"] for e in events if e["type"] == "made"}) == 3
    said = texts(events, "status")
    assert "Picture 1 of 3, step 5 of 5" in said and "Picture 3 of 3, step 1 of 5" in said


def test_the_progress_is_told_and_what_is_not_understood_is_ignored(client, program):
    said = texts(draw(client, steps=3), "status")
    assert said[-3:] == ["Step 1 of 3", "Step 2 of 3", "Step 3 of 3"]
    assert "Loading the model…" in said


@pytest.mark.parametrize("words", ["--steps 99", 'a sign: "it\'s $HOME; `ls`"', "%d%s\n<lora:x:1> \r\n 狐"])
def test_any_description_arrives_as_it_is_and_is_not_an_argument(client, program, words):
    assert draw(client, words)[-1]["type"] == "done"
    [asked] = drawing_program.asked(program)
    assert asked["words"] == words
    assert words not in asked["given"]  # others on this computer can see the arguments
    assert not os.path.exists(asked["folder"])


def test_without_a_seed_there_is_a_random_one_which_is_kept(client, program):
    seeds = set()
    for _ in range(2):
        events = sse_events(client.post(RUNS, json={"task": "draw", "model": ONE, "text": "a fox"}).text)
        seeds.add(client.get(f"{RUNS}/{events[-1]['run']}").json()["settings"]["draw"]["seed"])
    assert len(seeds) == 2 and all(isinstance(seed, int) for seed in seeds)


XL, SD, KLEIN = "Stable Diffusion XL", "Stable Diffusion 1.5", "FLUX.2 Klein 4B"


@pytest.mark.parametrize("name, kind, steps, scale", [
    ("ByteDance/SDXL-Lightning:sdxl_lightning_8step.safetensors", XL, 8, "1"),
    ("ByteDance/SDXL-Lightning:sdxl_lightning.safetensors", XL, 4, "1"),
    ("stabilityai/sdxl-turbo:sd_xl_turbo_1.0_fp16.safetensors", XL, 4, "1"),
    ("a/DreamShaperTurbo:one.gguf", XL, 4, "1"), ("a/some-LCM:one.gguf", SD, 4, "1"),
    ("a/Hyperrealistic:one-50steps.gguf", XL, 25, "7"), ("a/sdxl:base.gguf", XL, 25, "7"),
    ("a/Klein-Turbo-2steps:one.gguf", KLEIN, 4, "1")])
def test_fast_variants_are_known_by_their_name(client, program, name, kind, steps, scale):
    from app import config
    name = drawing_program.add_model(config.PICTURE_MODELS_DIR, f"hf.co/{name}", kind)
    listed = client.get("/api/models/pictures").json()["models"]
    assert next(m["steps"] for m in listed if m["name"] == name) == steps
    assert draw(client, model=name)[-1]["stats"]["steps"] == steps
    [asked] = drawing_program.asked(program)
    assert options_of(asked)["--cfg-scale"] == scale


def test_another_model_gets_the_same_seed_and_settings(client, program):
    from app import config
    two = drawing_program.add_model(config.PICTURE_MODELS_DIR, "hf.co/painter/Two:two.gguf",
                                    "Stable Diffusion XL")
    run = draw(client, count=2, shape="portrait")[-1]["run"]
    events = sse_events(client.post(f"{RUNS}/{run}/results", json={"model": two}).text)
    assert events[-1]["run"] == run
    first, second = map(options_of, drawing_program.asked(program))
    assert (first["-s"], first["-b"], first["-H"]) == (second["-s"], second["-b"], second["-H"])
    assert second["--steps"] == "25" and "--model" in second  # what is usual for that one
    assert len(client.get(f"{RUNS}/{run}").json()["results"]) == 2


def test_a_picture_is_finished_when_the_window_is_closed(client, program):
    visit_until(client, RUNS, body("wait for it"), "Step 2 of")
    [test] = client.get(TESTS).json()
    assert (test["task"], test["title"], test["model"]) == ("draw", "wait for it", ONE)
    assert test["about"] == "Step 2 of 8"
    (program / "go").touch()
    until(lambda: not client.get(TESTS).json())
    [run] = client.get(RUNS).json()
    assert run["title"] == "wait for it" and len(uploads(client)) == 1


def test_it_can_be_stopped_and_then_nothing_is_left(client, program, background):
    going = background(draw, client, "wait for it")
    until(lambda: client.get(TESTS).json() and drawing_program.asked(program))
    [test] = client.get(TESTS).json()
    assert client.post(f"{TESTS}/{test['id']}/stop").status_code == 200
    events = going.result(10)
    assert events[0] == {"type": "started", "test": test["id"], "protocol": 1}
    assert events[-1] == {"type": "done", "reason": "stopped"}
    [asked] = drawing_program.asked(program)
    assert not is_there(asked["pid"]) and not os.path.exists(asked["folder"])
    assert client.get(TESTS).json() == client.get(RUNS).json() == uploads(client) == []
    assert client.post(f"{TESTS}/{test['id']}/stop").status_code == 404


def test_when_asthra_ends_the_program_ends_too(client, program):
    from app.services import playground
    visit_until(client, RUNS, body("wait for it"), "Step 2 of")
    client.portal.call(playground.stop_all)
    assert not is_there(drawing_program.asked(program)[0]["pid"])


def test_the_end_of_the_app_stops_it(dirs, tmp_path, monkeypatch):
    """Before it lets go of the data, which a restore may be waiting for."""
    there = []
    with running_app() as client:
        from app import config
        from app.services import turns
        monkeypatch.setitem(config.OWN_PROGRAMS, "stable-diffusion.cpp", drawing_program.write(tmp_path))
        drawing_program.add_model(config.PICTURE_MODELS_DIR)
        visit_until(client, RUNS, body("wait for it"), "Step 2 of")
        [asked] = drawing_program.asked(tmp_path)
        there.append(is_there(asked["pid"]))

        async def next_to_stop(how):
            there.append(is_there(asked["pid"]))
        monkeypatch.setattr(turns, "stop_all", next_to_stop)
    assert there == [True, False]


def test_other_tests_still_end_with_their_window(client, slow):
    visit_until(client, RUNS, {"task": "make", "model": "m1", "text": "a page"}, "first")
    assert client.get(TESTS).json() == [] == client.get(RUNS).json()


def test_a_failure_says_why_and_nothing_is_kept(client, program, caplog):
    events = draw(client, "break my secret")
    assert events[-1]["type"] == "error" and events[-1]["code"] == "model_error"
    assert "not enough memory for this" in events[-1]["text"] and "ggml.cpp" not in events[-1]["text"]
    assert client.get(RUNS).json() == uploads(client) == []
    assert "secret" not in caplog.text


def test_a_program_that_makes_nothing_has_failed(client, program):
    events = draw(client, "nothing")
    assert events[-1]["type"] == "error" and uploads(client) == []


def test_a_program_that_says_nothing_for_long_is_ended(client, program, monkeypatch):
    from app.services import drawing
    monkeypatch.setattr(drawing, "_SILENT", 0.5)
    events = draw(client, "wait for ever")
    assert events[-1]["code"] == "timeout"
    assert not is_there(drawing_program.asked(program)[0]["pid"])


def test_without_the_program_it_says_where_to_get_it(client, program, monkeypatch):
    from app import config
    monkeypatch.setitem(config.OWN_PROGRAMS, "stable-diffusion.cpp", "")
    assert client.get("/api/models/pictures").json()["ready"] is False
    events = draw(client)
    assert events[-1]["code"] == "no_program" and "Settings → Models" in events[-1]["text"]


def test_the_downloaded_program_is_used(client, program, monkeypatch, tmp_path):
    from app import config, programs
    monkeypatch.setitem(config.OWN_PROGRAMS, "stable-diffusion.cpp", "")
    build = {"starts": "sd-cli", "oldest": "", "libraries": {}, "size": 1, "unpacked": 1}
    monkeypatch.setattr(programs, "_build", lambda name: build)
    folder = os.path.join(config.PROGRAMS_DIR, "stable-diffusion.cpp", "v1")
    os.makedirs(folder)
    drawing_program.write(folder)
    assert client.get("/api/models/pictures").json()["ready"] is True
    assert draw(client)[-1]["type"] == "done"
    assert drawing_program.asked(folder)


@pytest.mark.parametrize("name, kind, without", [
    ("hf.co/painter/Gone:gone.gguf", "", ""), ("hf.co/painter/Film:film.gguf", "Wan 2.1 1.3B", ""),
    ("hf.co/painter/Half:half.gguf", "Z-Image", "--vae")])
def test_only_a_whole_model_that_makes_pictures_is_used(client, program, name, kind, without):
    from app import config
    if kind:
        drawing_program.add_model(config.PICTURE_MODELS_DIR, name, kind, without)
    events = draw(client, model=name)
    assert events[-1]["code"] == "model_error" and drawing_program.asked(program) == []


def test_pictures_go_with_their_run_and_not_before(client, program):
    from app.models import upload
    run = draw(client, count=2)[-1]["run"]
    assert upload.in_use() == set(uploads(client)) and len(uploads(client)) == 2
    with zipfile.ZipFile(BytesIO(client.get("/api/export").content)) as archive:
        assert {f"files/{name}" for name in uploads(client)} <= set(archive.namelist())
    assert client.delete(f"{RUNS}/{run}").status_code == 200
    assert uploads(client) == []


def test_pictures_of_a_run_that_was_deleted_meanwhile_are_not_kept(client, program, background):
    run = draw(client)[-1]["run"]
    from app import config
    two = drawing_program.add_model(config.PICTURE_MODELS_DIR, "hf.co/painter/Two:two.gguf")
    with client.portal.wrap_async_context_manager(_card()):  # so that the second one waits
        going = background(client.post, f"{RUNS}/{run}/results", json={"model": two})
        until(lambda: client.get(TESTS).json())
        client.delete(f"{RUNS}/{run}")
    assert sse_events(going.result(10).text)[-1]["code"] == "not_saved"
    assert uploads(client) == []


def _card():
    from app.services import card
    return card.shared(lambda event: None)


def test_it_waits_for_replies_and_their_model_leaves_the_card(client, program, ollama, background):
    client.post(RUNS, json={"task": "make", "model": "m1", "text": "a page"})  # uses m1
    ollama.loaded = [{"name": "m1:latest", "size": 1, "size_vram": 1}]
    with client.portal.wrap_async_context_manager(_card()):
        going = background(draw, client)
        until(lambda: client.get(TESTS).json())
        time.sleep(0.2)
        assert drawing_program.asked(program) == []
    assert any("Waiting for another" in said for said in texts(going.result(10), "status"))
    assert ollama.unloads == ["m1:latest"]


@pytest.mark.parametrize("changes", [
    {"draw": {"count": 5}}, {"draw": {"count": 0}}, {"draw": {"steps": 0}}, {"draw": {"shape": "round"}},
    {"draw": {"seed": -1}}, {"text": " "}, {"task": "make"}, {"draw": {"more": 1}}])
def test_impossible_settings_are_refused(client, changes):
    assert client.post(RUNS, json={**body(), **changes}).status_code == 422
