"""Depth: from the numbers of a model to a grey picture in which what is near is bright."""
import base64
import io
import json

import onnx_files as onnx
import pytest
from PIL import Image
from test_detect import add, run, upload

np = pytest.importorskip("numpy")
pytest.importorskip("onnxruntime")


def points(png):
    with Image.open(io.BytesIO(base64.b64decode(png))) as file:
        assert (file.format, file.mode) == ("PNG", "L")
        return np.asarray(file).astype(int)


@pytest.fixture()
def grey(client):
    from app.onnx import depth, detect

    def grey(numbers, metres=False, picture=(200, 100)):
        return points(depth.picture({"y": numbers}, metres, detect.Placed(0, 0, 1, 1, picture)))
    return grey


@pytest.mark.parametrize("form", [(1, 8, 16), (1, 1, 8, 16)])
@pytest.mark.parametrize("numbers", [np.float32, np.float16, np.float64])
def test_what_is_near_is_bright(grey, form, numbers):
    rising = np.linspace(-3, 9, 128).reshape(8, 16)
    near = rising.copy()
    near[2, 3] = 20
    seen = grey(near.reshape(form).astype(numbers))
    assert seen.shape == (320, 640) and seen.min() == 0 and seen.max() > 245
    assert np.unravel_index(seen.argmax(), seen.shape) == pytest.approx((100, 140), abs=20)
    steps = grey(rising.reshape(form).astype(numbers))[:, 320]
    assert (np.diff(steps) >= 0).all() and steps[160] == pytest.approx(127, abs=20)


def test_metres_are_small_where_it_is_near(grey):
    metres = np.repeat([[1.0, 2, 4, 1000]], 4, axis=0)[None].astype(np.float32)
    across = grey(metres, metres=True)[160]
    assert [across[80], across[560]] == [255, 0]
    assert across[240] == pytest.approx(127, abs=2) and across[400] == pytest.approx(63, abs=2)


def test_odd_numbers_do_no_harm(grey):
    assert set(np.unique(grey(np.full((1, 4, 4), 7, np.float32)))) == {0}  # all at the same distance
    nan, inf = float("nan"), float("inf")
    assert set(np.unique(grey(np.full((1, 4, 4), nan, np.float32)))) == {0}
    some = np.array([[[1, nan, inf, -inf], [2, 2, 3, 3]]], np.float32)
    for metres in (False, True):
        assert grey(some, metres).max() > 250
    assert grey(np.array([[[0, -1, 2, 4]]], np.float32), metres=True).max() > 250  # 0 stands for "unknown"


@pytest.mark.parametrize("sizes", [
    [], [(1, 1000)], [(2, 8, 8)], [(1, 3, 8, 8)], [(1, 0, 8)], [(1, 8, 8), (1, 8, 8)]])
def test_an_unknown_form_is_named(client, sizes):
    from app.onnx import Unusable, depth, detect

    outputs = {f"y{i}": np.zeros(size, np.float32) for i, size in enumerate(sizes)}
    with pytest.raises(Unusable, match="does not know") as refused:
        depth.picture(outputs, False, detect.Placed(0, 0, 1, 1, (8, 8)))
    assert all(str(list(size)) in str(refused.value) for size in sizes)


# From here on with a model of its own, and the way that the browser goes.

def brightness(size=("h", "w"), metadata=None, only=None):
    """A model that takes what is bright for near. It can be one that works with `only` one size."""
    nodes = [onnx.node("ReduceMean", ["x"], ["y"], (5, onnx.message((1, "axes"), (8, 1), (20, 7))))]
    if only:
        nodes = [onnx.constant("form", [1, 3, only, only]), onnx.node("Reshape", ["x", "form"], ["z"]),
                 onnx.node("ReduceMean", ["z"], ["y"], (5, onnx.message((1, "axes"), (8, 1), (20, 7))))]
    return onnx.model(onnx.graph(nodes, [onnx.value("x", [1, 3, *size])], [onnx.value("y", [1, 1, *size])]),
                      metadata=metadata)


def half_white(size=(400, 100)):
    """A wide picture, of which the left half is white and the other one is dark."""
    picture, file = Image.new("RGB", size, (40, 40, 40)), io.BytesIO()
    picture.paste("white", (0, 0, size[0] // 2, size[1]))
    picture.save(file, "PNG")
    return file.getvalue()


def test_the_depth_of_each_picture_is_told_and_saved(client, tmp_path):
    assert client.post("/api/models/onnx?name=far", content=brightness()).json()["capabilities"] == ["depth"]
    pictures = [upload(client, tmp_path, "a.png", half_white()) for _ in range(2)]
    *_, first, second, done = run(client, pictures, "far", task="depth")
    assert (first["type"], first["picture"], second["picture"]) == ("depth", *pictures)
    seen = points(first["map"])
    assert seen.shape == (160, 640), "in the shape of the picture"
    assert (seen[:, :310] == 255).all() and (seen[:, 330:] == 0).all(), "and nothing beside it"

    saved = client.get(f"/api/playground/runs/{done['run']}").json()
    assert (saved["task"], saved["title"]) == ("depth", "Depth of 2 pictures")
    assert [json.loads(line) for line in saved["results"][0]["content"].splitlines()] == [
        {"picture": e["picture"], "map": e["map"]} for e in (first, second)]
    assert client.delete(f"/api/playground/runs/{done['run']}").is_success
    assert [client.get(f"/api/uploads/{p}").status_code for p in pictures] == [404, 404]


def test_a_file_from_ultralytics_counts_in_metres(client, tmp_path):
    client.post("/api/models/onnx?name=yolo", content=brightness(metadata={"imgsz": "[64, 64]"}))
    picture = upload(client, tmp_path, "a.png", half_white())
    *_, found, done = run(client, [picture], "yolo", task="depth")
    seen = points(found["map"])
    assert seen[80, 600] > seen[80, 40]
    assert client.get(f"/api/playground/runs/{done['run']}").json()["title"] == "Depth of a picture"


def test_a_model_can_have_one_size_without_saying_so(client, tmp_path):
    """As MiDaS does. The usual sizes are tried."""
    pictures = [upload(client, tmp_path, "a.png", half_white()) for _ in range(2)]
    for only, works in ((384, True), (518, True), (100, False)):
        add(client, brightness(only=only), f"only-{only}", "depth", [])
        last = run(client, pictures, f"only-{only}", task="depth")[-1]
        assert last["type"] == ("done" if works else "error"), last
    assert last["text"] == "only-100 cannot be run with a picture."


def test_only_a_model_for_depth_is_taken(client, tmp_path):
    add(client, brightness(), "far", "detect", [])
    last = run(client, [upload(client, tmp_path)], "far", task="depth")[-1]
    assert last["text"] == "far is not one of your models that estimate depth."
