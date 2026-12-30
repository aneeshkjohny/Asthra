"""The shapes of objects: how the numbers of each kind of model become one, at the right place."""
import base64
import io
import json

import onnx_files as onnx
import pytest
from PIL import Image, ImageDraw
from test_detect import EXIF_TURN, PLACE, add, run, upload

np = pytest.importorskip("numpy")
pytest.importorskip("onnxruntime")


def ellipse(size, fill, ground):
    """A picture with an ellipse in it, which fills the box PLACE."""
    picture = Image.new("RGB", size, ground)
    left, top, width, height = (share * size[i % 2] for i, share in enumerate(PLACE))
    ImageDraw.Draw(picture).ellipse((left, top, left + width, top + height), fill)
    return picture


def photo(path, size=(400, 200), turned=False):
    picture, note = ellipse(size, (255, 0, 0), (90, 90, 90)), Image.Exif()
    if turned:
        picture = picture.transpose(Image.Transpose.ROTATE_90)
        note[EXIF_TURN] = 6
    picture.save(path, exif=note, quality=95)
    return str(path)


def seen(values, by=4):
    """A model that knows red: a number for each point, above 0 where it is, in a smaller size."""
    near = np.where((values[0, 0] > 0.8) & (values[0, 1] < 0.3), 4, -4).astype(np.float32)
    return near.reshape(near.shape[0] // by, by, near.shape[1] // by, by).mean((1, 3))


def as_each_kind(values):  # such as SegFormer
    near = seen(values)
    return {"logits": np.stack([np.zeros_like(near), near, near - 9])[None]}


def as_map(values):  # YOLO "sem"
    return {"output0": (seen(values, 1) > 0).astype(np.uint8)[None]}


def as_map_beside_one(values):
    return {"output0": (seen(values, 1) > 0).astype(np.int64)[None, None]}


def _boxed(values):
    """The box around it and a number for each of 32 pictures, of which the third one shows it."""
    rows, columns = np.nonzero((values[0, 0] > 0.8) & (values[0, 1] < 0.3))
    pictures = np.random.default_rng(1).normal(size=(32, values.shape[2] // 4, values.shape[3] // 4))
    pictures[2] = seen(values)
    numbers = [0.0] * 32
    numbers[2] = 0.5
    box = columns.min(), rows.min(), columns.max() + 1, rows.max() + 1
    return box, numbers, pictures[None].astype(np.float32)


def as_yolo(values):
    (x, y, right, bottom), numbers, pictures = _boxed(values)
    out = np.zeros((1, 39, 50), np.float32)
    out[0, :, 7] = [(x + right) / 2, (y + bottom) / 2, right - x, bottom - y, 0.1, 0.9, 0.2, *numbers]
    out[0, :, 8] = [(x + right) / 2 + 1, (y + bottom) / 2, right - x, bottom - y, 0.1, 0.8, 0.2, *numbers]
    return {"output0": out, "output1": pictures}


def as_yolo_without_doubles(values):
    box, numbers, pictures = _boxed(values)
    out = np.zeros((1, 300, 38), np.float32)
    out[0, 0] = [*box, 0.9, 1, *numbers]
    return {"output0": out, "output1": pictures}


def covered(item, size):
    """The points of a picture of this size that a shape covers."""
    with Image.open(io.BytesIO(base64.b64decode(item["shape"]))) as file:
        assert file.format == "PNG"
        shape = file.convert("RGBA").getchannel("A")
    left, top, width, height = (round(share * size[i % 2]) for i, share in enumerate(item["box"]))
    whole = Image.new("L", size)
    whole.paste(shape.resize((max(width, 1), max(height, 1))), (left, top))
    return np.asarray(whole) > 127


def same(one, other):
    """How much of two shapes is in both, from 0 to 1."""
    return (one & other).sum() / (one | other).sum()


@pytest.fixture()
def outline(client):
    from app.onnx import outline
    return outline


@pytest.mark.parametrize("model", [
    as_each_kind, as_map, as_map_beside_one, as_yolo, as_yolo_without_doubles])
@pytest.mark.parametrize("size, turned", [((400, 200), False), ((150, 500), False), ((400, 200), True)])
@pytest.mark.parametrize("stretch", [False, True])
def test_a_shape_is_where_the_object_is(outline, tmp_path, model, size, turned, stretch):
    from app.onnx import detect

    given = (320, 640)
    values, placed = detect.prepare(photo(tmp_path / "a.jpg", size, turned), *given, stretch)
    found = {o["kind"]: o for o in outline.shapes(model(values), *given, 3, placed)}
    truth = np.asarray(ellipse(size, "white", "black").convert("L")) > 127
    assert same(covered(found[1], size), truth) > 0.93
    assert found[1]["box"] == pytest.approx(PLACE, abs=0.015)
    if "yolo" in model.__name__:
        assert list(found) == [1] and found[1]["score"] == pytest.approx(0.9) and "share" not in found[1]
    else:
        assert list(found) == [0, 1] and "score" not in found[1], "the largest first, and no grey beside it"
        assert found[1]["share"] == pytest.approx(truth.mean(), abs=0.006)
        assert found[0]["share"] + found[1]["share"] == pytest.approx(1, abs=0.001)
        assert found[0]["box"] == [0, 0, 1, 1] and same(covered(found[0], size), ~truth) > 0.98


def shapes(outline, *outputs, kinds=0):
    from app.onnx import detect

    whole = detect.Placed(0, 0, 1, 1, (100, 100))
    return outline.shapes({f"y{i}": o for i, o in enumerate(outputs)}, 64, 64, kinds, whole)


def test_a_model_of_one_kind_says_only_where_it_is(outline):
    """There, the highest of all numbers would be everywhere."""
    near = np.full((1, 1, 16, 16), -3, np.float32)
    near[..., :8] = 3
    shares, whole = 1 / (1 + np.exp(-near)), (near > 0).astype(np.uint8)
    for output, kinds in ((near, 0), (shares, 1), (whole, 1)):
        [left] = shapes(outline, output, kinds=kinds)
        assert (left["kind"], left["box"]) == (0, [0, 0, 0.5, 1])
        assert left["share"] == pytest.approx(0.5, abs=0.001)
    assert shapes(outline, near - 9) == []


def test_specks_and_odd_numbers_do_no_harm(outline):
    points = np.zeros((1, 100, 100), np.int64)
    points[0, 0, :3], points[0, 5:15, 5:15], points[0, 90:, 90:] = 7, -1, 2 ** 40
    assert [o["kind"] for o in shapes(outline, points)] == [0]
    points[0, 30:50, 30:50] = 255  # stands for "unknown" in many trainings
    assert [o["kind"] for o in shapes(outline, points)] == [0, 255]
    assert [o["kind"] for o in shapes(outline, points, kinds=19)] == [0]
    nan = np.full((1, 3, 16, 16), np.nan, np.float32)
    nan[0, 2, 8:] = 1
    assert 2 in [o["kind"] for o in shapes(outline, nan)]


def test_an_object_without_a_shape_is_left_out(outline):
    rows = np.zeros((1, 300, 38), np.float32)
    rows[0, :2] = [[8, 8, 40, 40, 0.9, 1, *[0] * 32], [8, 8, 40, 40, 0.8, 1, 1, *[0] * 31]]
    pictures = np.ones((1, 32, 16, 16), np.float32)
    assert [round(o["score"], 1) for o in shapes(outline, rows, pictures)] == [0.8]
    rows[0, :] = [8, 8, 40, 40, 0.9, 1, *[1] * 32]
    assert len(shapes(outline, rows, pictures)) == 100


@pytest.mark.parametrize("sizes", [
    [], [(1, 1000)], [(2, 3, 16, 16)], [(1, 39, 50)], [(1, 30, 30), (1, 32, 16, 16)],
    [(1, 9, 4), (1, 9, 3), (1, 9, 16, 16)]])
def test_an_unknown_form_is_named(outline, sizes):
    from app.onnx import Unusable

    with pytest.raises(Unusable, match="does not know") as refused:
        shapes(outline, *(np.zeros(size, np.float32) for size in sizes))
    assert all(str(list(size)) in str(refused.value) for size in sizes)


# From here on with a model of its own, and the way that the browser goes.

def coast():
    """A model for which the left side of each picture is of the second kind."""
    rows = [[0.0] * 16 for _ in range(16)], [[1.0] * 10 + [-1.0] * 6 for _ in range(16)]
    size = [1, 2, 16, 16]
    return onnx.model(onnx.graph([onnx.numbers("y", rows[0] + rows[1], size)],
                                 [onnx.value("x", [1, 3, "h", "w"])], [onnx.value("y", size)]))


def test_the_shapes_are_told_and_saved(client, tmp_path):
    add(client, coast(), "land", "outline", ["sea", "forest"])
    picture = upload(client, tmp_path)
    *_, found, done = run(client, [picture], "land", task="outline")
    assert found["type"] == "objects" and [o["name"] for o in found["items"]] == ["forest", "sea"]
    assert set(found["items"][0]) == {"name", "share", "box", "shape"} and done["stats"]["picture_s"] > 0

    saved = client.get(f"/api/playground/runs/{done['run']}").json()
    assert (saved["task"], saved["title"]) == ("outline", "forest, sea")
    assert json.loads(saved["results"][0]["content"])["items"] == found["items"]
    again = client.post(f"/api/playground/runs/{done['run']}/results", json={"model": "land"})
    assert again.is_success and "forest" in again.text
    assert client.delete(f"/api/playground/runs/{done['run']}").is_success
    assert client.get(f"/api/uploads/{picture}").status_code == 404


def test_each_test_wants_a_model_that_does_it(client, tmp_path):
    add(client, coast(), "land", "outline", ["sea", "forest"])
    picture = upload(client, tmp_path)
    assert run(client, [picture], "land")[-1]["text"] == "land is not one of your models that detect objects."
    client.put("/api/models/onnx?name=land", json={"does": "detect", "names": []})
    assert run(client, [picture], "land", task="outline")[-1]["text"] == (
        "land is not one of your models that outline objects.")


def test_a_model_gets_the_picture_as_in_its_training(client, tmp_path):
    """Files from Ultralytics have notes. For all others, the usual way is taken."""
    size = [1, 3, "h", "w"]
    echo = onnx.graph([onnx.node("Identity", ["x"], ["y"])], [onnx.value("x", size)], [onnx.value("y", size)])
    grey = io.BytesIO()
    Image.new("RGB", (40, 20), (114, 114, 114)).save(grey, "PNG")
    picture = client.post("/api/upload", files={"file": ("a.png", grey.getvalue(), "image/png")}).json()["id"]
    names = ["red", "green", "blue"]
    for name, notes, first in (("usual", None, "blue"), ("noted", {"imgsz": "[64, 64]"}, "red")):
        add(client, onnx.model(echo, metadata=notes), name, "outline", names)
        # Pictures have less blue than this grey on average. Without that, all are equal and the first counts.
        [item] = run(client, [picture], name, task="outline")[-2]["items"]
        assert (item["name"], item["share"], item["box"]) == (first, 1, [0, 0, 1, 1])
