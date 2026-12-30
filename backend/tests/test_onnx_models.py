"""ONNX models are kept by Asthra itself: added from a file, listed, described and removed."""
import json

import onnx_files as onnx
import pytest
from conftest import running_app

pytest.importorskip("onnxruntime")
ONNX = "/api/models/onnx"


def add(client, data=None, name="shop"):
    return client.post(f"{ONNX}?name={name}", content=onnx.double() if data is None else data)


def files(dirs):
    return sorted(p.name for p in (dirs["data"] / "models").iterdir())


def test_a_model_is_added_and_listed_beside_those_of_ollama(client, ollama, dirs):
    added = add(client, name="Shop.v2")
    assert added.status_code == 200, added.text
    assert files(dirs) == ["shop.v2.json", "shop.v2.onnx"]
    assert (dirs["data"] / "models" / "shop.v2.onnx").read_bytes() == onnx.double()
    [model] = client.get(ONNX).json()
    assert (model["name"], model["program"], model["size"]) == ("shop.v2", "onnx", len(onnx.double()))
    assert model["names"] == ["cat"]
    assert [(m["name"], m["program"]) for m in client.get("/api/models").json()] == [
        ("m1", "ollama"), ("shop.v2", "onnx")]
    assert ollama.created == []


def test_the_models_are_there_without_ollama_and_after_a_restart(dirs, monkeypatch):
    with running_app() as client:
        add(client)
    (dirs["data"] / "models" / "half.part").write_bytes(b"from a crash")
    monkeypatch.setenv("OLLAMA_URL", "http://127.0.0.1:1")
    with running_app() as client:
        assert client.get("/api/models").status_code == 502
        assert [m["name"] for m in client.get(ONNX).json()] == ["shop"]
        assert files(dirs) == ["shop.json", "shop.onnx"]
        assert add(client, name="other").status_code == 200


def test_what_a_model_does_can_be_corrected(client):
    add(client)
    body = {"does": "outline", "names": [" cat ", "", "dog", " ", ""]}  # the place of a name counts
    assert client.put(f"{ONNX}?name=shop", json=body).status_code == 200
    [model] = client.get(ONNX).json()
    assert (model["capabilities"], model["names"]) == (["outline"], ["cat", "", "dog"])
    assert client.put(f"{ONNX}?name=gone", json=body).status_code == 404
    for wrong in ({"does": "completion"}, {"names": ["x" * 201]}, {"names": ["a\nb"]}, {"odd": 1}):
        assert client.put(f"{ONNX}?name=shop", json=body | wrong).status_code == 422


def test_half_a_character_is_not_a_name(client):
    add(client)
    body = b'{"does": "detect", "names": ["\\ud800"]}'  # as JSON can say it
    assert client.put(f"{ONNX}?name=shop", content=body).status_code == 422
    assert client.get(ONNX).json()[0]["names"] == ["cat"]


def test_a_model_can_be_removed(client, dirs):
    add(client)
    assert client.delete(f"{ONNX}?name=shop").json() == {"ok": True}
    assert files(dirs) == [] and client.get(ONNX).json() == []
    assert client.delete(f"{ONNX}?name=shop").status_code == 404


@pytest.mark.parametrize("name", ["../shop", "a/b", "..", ".hidden", "", "a b", "a:b", "a%00b", "x" * 81])
def test_a_name_cannot_lead_out_of_the_folder(client, dirs, name):
    assert add(client, name=name).status_code == 422
    assert client.put(f"{ONNX}?name={name}", json={"does": "depth", "names": []}).status_code == 404
    assert client.delete(f"{ONNX}?name={name}").status_code == 404
    assert not (dirs["data"] / "models").exists() or files(dirs) == []


@pytest.mark.parametrize("data, says", [
    (b"This is a text.", "This file is damaged, or is no ONNX model."), (b"", "no ONNX model"),
    (onnx.model(onnx.graph([onnx.node("Add", ["x", "w"], ["y"])], [onnx.value("x", [1, 2])],
                           [onnx.value("y", [1, 2])], (onnx.elsewhere("w", "w.bin"),))), "in one file")])
def test_a_file_that_cannot_be_used_leaves_nothing_behind(client, dirs, data, says):
    refused = add(client, data)
    assert refused.status_code == 415 and says in refused.json()["detail"]
    assert files(dirs) == []


def test_there_has_to_be_room_and_the_name_must_be_free(client, dirs, monkeypatch):
    import shutil

    assert add(client).status_code == 200
    assert add(client, b"another").status_code == 409
    assert (dirs["data"] / "models" / "shop.onnx").read_bytes() == onnx.double()
    big = client.post(f"{ONNX}?name=big", content=b"x", headers={"content-length": str(2 ** 31)})
    assert big.status_code == 413 and "2 GB" in big.json()["detail"]
    monkeypatch.setattr(shutil, "disk_usage", lambda path: shutil._ntuple_diskusage(1, 1, 1000))
    assert add(client, name="other").status_code == 507
    assert files(dirs) == ["shop.json", "shop.onnx"]


def test_a_damaged_description_does_not_hide_the_model(client, dirs):
    add(client)
    for text in ("{", "[]", '{"does": 5, "names": 3}'):
        (dirs["data"] / "models" / "shop.json").write_text(text)
        [model] = client.get(ONNX).json()
        assert (model["name"], model["capabilities"], model["names"]) == ("shop", [], [])


def test_the_names_of_the_coco_list_are_assumed_for_its_80_kinds(client, monkeypatch):
    from app.onnx import About, Value, isolated

    async def about(path):
        shapes = [[1, 300, 80], [1, 300, 4]]
        return About([], [Value("y", s, "tensor(float)") for s in shapes], {}, [])

    monkeypatch.setattr(isolated, "about", about)
    added = add(client).json()
    assert (added["capabilities"], added["kinds"], added["assumed"]) == (["detect"], 80, True)
    assert len(added["names"]) == 80 and (added["names"][15], added["names"][-1]) == ("cat", "toothbrush")


@pytest.mark.parametrize("text, names", [
    ("{0: 'cat', 2: 'dog'}", ["cat", "", "dog"]), ("['cat', 'dog']", ["cat", "dog"]), ("{}", []),
    ("__import__('os').abort()", []), ("{0: ", []), ("5", []), ("{'a': 'cat'}", []), ("{10**9: 'x'}", []),
    ("{1000000000: 'x'}", []), ("[" * 100_000, []), ("{0: 'c\\nat'}", ["c at"]),
    ("'cat'", []), ("{0: 'a\\ud800b'}", ["a?b"])])
def test_names_in_a_file_are_read_and_never_run(client, text, names):
    data = onnx.model(onnx.graph([onnx.node("Neg", ["x"], ["y"])], [onnx.value("x", [1])],
                                 [onnx.value("y", [1])]), metadata={"names": text})
    assert add(client, data).json()["names"] == names


@pytest.mark.parametrize("shapes, does, kinds", [
    ([[1, 84, 8400]], "detect", 80), ([["n", 5, "boxes"]], "detect", 1),  # YOLO, since version 8
    ([[1, 300, 6]], "detect", 0),  # with its own removal of doubles
    ([[1, 25200, 85]], "detect", 80),  # an older YOLO
    ([["n", 300, 80], ["n", 300, 4]], "detect", 80), ([[1, 100, 4], [1, 100, 3]], "detect", 3),  # DETR
    ([[1, 116, 8400], [1, 32, 160, 160]], "outline", 80), ([["n", 150, "h", "w"]], "outline", 150),
    ([[1, 1000, 38], [1, 32, 160, 160]], "outline", 0),  # with its own removal of doubles
    ([[1, 518, 518]], "depth", 0), ([["n", "h", "w"]], "depth", 0), ([["n", 1, "h", "w"]], "depth", 0),
    ([[1, 1000]], "", 0), ([], "", 0), ([[1, 5], [1, 7]], "", 0)])
def test_what_a_model_does_is_guessed_from_its_outputs(client, shapes, does, kinds):
    from app.onnx import About, Value
    from app.onnx.purpose import guess

    assert guess(About([], [Value("y", s, "tensor(float)") for s in shapes], {}, [])) == (does, kinds)


@pytest.mark.parametrize("shape", [[1, 1024, 1024], [1, 1, "h", "w"]])
@pytest.mark.parametrize("type_", ["tensor(uint8)", "tensor(int64)"])
def test_whole_numbers_are_kinds_and_no_depth(client, shape, type_):
    from app.onnx import About, Value
    from app.onnx.purpose import guess

    assert guess(About([], [Value("y", shape, type_)], {}, [])) == ("outline", 0)


def test_the_models_stay_when_everything_is_deleted_and_are_not_exported(client, dirs):
    add(client)
    export = client.get("/api/export").content
    assert client.request("DELETE", "/api/data", json={"confirm": "DELETE"}).status_code == 200
    assert files(dirs) == ["shop.json", "shop.onnx"]
    assert b"shop.onnx" not in export
    assert json.loads((dirs["data"] / "models" / "shop.json").read_text())["names"] == ["cat"]
