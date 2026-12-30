"""Objects in pictures: what a model gets, and how its numbers become boxes at the right place."""
import json

import onnx_files as onnx
import pytest
from conftest import sse_events
from PIL import Image

np = pytest.importorskip("numpy")
pytest.importorskip("onnxruntime")
RUNS = "/api/playground/runs"
PLACE = (0.5, 0.25, 0.25, 0.5)  # left, top, width and height of the object, as shares of the picture
EXIF_TURN = 274


def photo(path, size=(400, 200), turned=False):
    """A picture with a red object. A camera held sideways saves it turned, with a note about that."""
    picture = Image.new("RGB", size, (90, 90, 90))
    left, top, width, height = (round(share * size[i % 2]) for i, share in enumerate(PLACE))
    picture.paste((255, 0, 0), (left, top, left + width, top + height))
    note = Image.Exif()
    if turned:
        picture = picture.transpose(Image.Transpose.ROTATE_90)  # and 6 says: turn it back
        note[EXIF_TURN] = 6
    picture.save(path, exif=note, quality=95)
    return str(path)


def red(values):
    """The corners of the object in the input of the model, in points."""
    rows, columns = np.nonzero((values[0, 0] > 0.8) & (values[0, 1] < 0.3))
    return columns.min(), rows.min(), columns.max() + 1, rows.max() + 1


def as_yolo(x, y, right, bottom, size):  # since version 8: boxes, and a line for each of 3 kinds
    out = np.zeros((1, 7, 50), np.float32)
    out[0, :, 7] = [(x + right) / 2, (y + bottom) / 2, right - x, bottom - y, 0.1, 0.9, 0.2]
    return {"output0": out}


def as_old_yolo(x, y, right, bottom, size):  # the certainty that it is an object, and then of each kind
    out = np.zeros((1, 50, 8), np.float32)
    out[0, 7] = [(x + right) / 2, (y + bottom) / 2, right - x, bottom - y, 0.9, 0.1, 1, 0.2]
    return {"output0": out}


def as_yolo_without_doubles(x, y, right, bottom, size):
    out = np.zeros((1, 300, 6), np.float32)
    out[0, 0] = [x, y, right, bottom, 0.9, 1]
    return {"output0": out}


def as_detr(x, y, right, bottom, size):
    height, width = size
    logits, boxes = np.full((1, 30, 3), -9, np.float32), np.full((1, 30, 4), 0.5, np.float32)
    logits[0, 4, 1] = np.log(9)  # 90 %
    boxes[0, 4] = [(x + right) / 2 / width, (y + bottom) / 2 / height,
                   (right - x) / width, (bottom - y) / height]
    return {"logits": logits, "pred_boxes": boxes}


@pytest.fixture()
def detect(client):
    from app.onnx import detect
    return detect


@pytest.mark.parametrize("family", [as_yolo, as_old_yolo, as_yolo_without_doubles, as_detr])
@pytest.mark.parametrize("size, turned", [((400, 200), False), ((150, 500), False), ((400, 200), True)])
@pytest.mark.parametrize("stretch", [False, True])
def test_a_box_is_where_the_object_is(detect, tmp_path, family, size, turned, stretch):
    given = (320, 640)  # height and width, which a model can want to be different
    values, placed = detect.prepare(photo(tmp_path / "a.jpg", size, turned), *given, stretch)
    assert (values.shape, values.dtype) == ((1, 3, *given), np.float32)
    assert 0 <= values.min() and values.max() <= 1
    [found] = detect.objects(family(*red(values), given), *given, 3, placed)
    assert found["kind"] == 1 and found["score"] == pytest.approx(0.9, abs=0.001)
    assert found["box"] == pytest.approx(PLACE, abs=0.012)


def test_a_picture_keeps_its_shape_and_has_grey_beside_it(detect, tmp_path):
    values, placed = detect.prepare(photo(tmp_path / "a.jpg"), 640, 640, False)
    assert (placed.left, placed.top, placed.width, placed.height) == (0, 0.25, 1, 0.5)
    assert values[0, :, 0, 0] == pytest.approx([114 / 255] * 3)


def yolo(*found, kinds=3):
    """What YOLO gives for these objects: centre, size, kind and certainty."""
    out = np.zeros((1, 4 + kinds, max(len(found), 50)), np.float32)
    for i, (*box, kind, score) in enumerate(found):
        out[0, :4, i], out[0, 4 + kind, i] = box, score
    return {"output0": out}


def objects(detect, outputs, kinds=3):
    whole = detect.Placed(0, 0, 1, 1)
    return [(o["kind"], round(o["score"], 2)) for o in detect.objects(outputs, 100, 100, kinds, whole)]


def test_doubles_are_removed_but_not_other_kinds_or_neighbours(detect):
    found = yolo((50, 50, 40, 40, 0, 0.6), (52, 51, 40, 40, 0, 0.9), (50, 50, 40, 40, 1, 0.5),
                 (80, 50, 40, 40, 0, 0.7), (10, 10, 5, 5, 2, 0.04))
    assert objects(detect, found) == [(0, 0.9), (0, 0.7), (1, 0.5)]  # the least certain one is left out


def test_a_model_without_doubles_is_taken_at_its_word(detect):
    rows = np.zeros((1, 300, 6), np.float32)
    rows[0, :2] = [[10, 10, 50, 50, 0.9, 0], [11, 10, 50, 50, 0.8, 0]]
    assert objects(detect, {"output0": rows}) == [(0, 0.9), (0, 0.8)]


def test_one_box_can_have_two_names(detect):
    """As in the tool that such models are from: a vase that could also be a cup."""
    scores, boxes = np.zeros((1, 9, 3), np.float32), np.full((1, 9, 4), 0.5, np.float32)
    scores[0, 4] = [0.6, 0.01, 0.5]
    assert objects(detect, {"scores": scores, "boxes": boxes}) == [(0, 0.6), (2, 0.5)]


def test_the_number_of_names_tells_which_side_is_which(detect):
    few = yolo((50, 50, 40, 40, 59, 0.9), kinds=60)["output0"][:, :, :8]  # more kinds than boxes
    assert objects(detect, {"output0": few}, 60) == [(59, 0.9)]
    scores, boxes = np.full((1, 9, 4), 0.01, np.float32), np.full((1, 9, 4), 0.5, np.float32)
    scores[0, 0, 2] = 0.8  # these are certainties already, and as many kinds as a box has numbers
    assert objects(detect, {"scores": scores, "boxes": boxes}, 4) == [(2, 0.8)]


def test_odd_numbers_do_no_harm(detect):
    nan, inf = float("nan"), float("inf")
    out = yolo((50, 50, 40, 40, 0, 0.9), (50, 50, nan, 40, 1, 0.8), (50, 50, 40, 40, 2, nan),
               (50, 50, -4, 40, 1, 0.8), (500, 500, 40, 40, 1, 0.8), (50, inf, 40, 40, 1, 0.8))
    assert objects(detect, out) == [(0, 0.9)]
    many = yolo(*((i % 100, i // 100, 0.4, 0.4, 0, 0.9) for i in range(5000)))
    assert len(objects(detect, many)) == 300


@pytest.mark.parametrize("outputs", [
    {}, {"a": (1, 1000)}, {"a": (1, 3, 80, 80)}, {"a": (2, 7, 50)}, {"a": (1, 4, 50)},
    {"a": (1, 7, 50), "b": (1, 32, 16, 16)}, {"a": (1, 9, 4), "b": (1, 8, 3)}])
def test_an_unknown_form_is_named(detect, outputs):
    from app.onnx import Unusable

    with pytest.raises(Unusable, match="does not know") as refused:
        objects(detect, {name: np.zeros(shape, np.float32) for name, shape in outputs.items()})
    assert all(str(list(shape)) in str(refused.value) for shape in outputs.values())


# From here on with a model of its own, and the way that the browser goes.

HIT = [[n, *[0] * 59] for n in (32, 32, 16, 16, 0.75, 0.01)]  # YOLO, with 2 kinds


def add(client, data, name="shop", does="detect", names=("cat", "dog")):
    assert client.post(f"/api/models/onnx?name={name}", content=data).status_code == 200
    assert client.put(f"/api/models/onnx?name={name}", json={"does": does, "names": names}).status_code == 200


def upload(client, tmp_path, name="a.jpg", data=None):
    if data is None:
        data = open(photo(tmp_path / name), "rb").read()
    return client.post("/api/upload", files={"file": (name, data, "image/jpeg")}).json()["id"]


def run(client, pictures, model="shop", **more):
    reply = client.post(RUNS, json={"task": "detect", "model": model, "pictures": pictures, **more})
    assert reply.status_code == 200, reply.text
    return sse_events(reply.text)


def test_the_objects_of_each_picture_are_told_and_saved(client, ollama, tmp_path):
    add(client, onnx.finds({"y": HIT}))
    pictures = [upload(client, tmp_path), upload(client, tmp_path)]
    *_, first, second, done = run(client, pictures)
    box = [0.375, 0.25, 0.25, 0.5]  # in the middle; the picture is twice as wide as it is high
    assert first == {"type": "objects", "picture": pictures[0],
                     "items": [{"name": "cat", "score": 0.75, "box": box}]}
    assert (second["picture"], second["items"]) == (pictures[1], first["items"])
    assert done["reason"] == "stop" and 0 < done["stats"]["picture_s"] < done["stats"]["duration_s"]
    assert ollama.requests == []

    saved = client.get(f"{RUNS}/{done['run']}").json()
    assert (saved["task"], saved["title"], saved["input"]["pictures"]) == ("detect", "cat (2)", pictures)
    assert [json.loads(line) for line in saved["results"][0]["content"].splitlines()] == [
        {"picture": e["picture"], "items": e["items"]} for e in (first, second)]
    add(client, onnx.finds({"y": HIT}), name="other-cloud", names=())  # not a cloud model, whatever its name
    reply = client.post(f"{RUNS}/{done['run']}/results", json={"model": "other-cloud"})
    assert sse_events(reply.text)[-2]["items"][0]["name"] == "Kind 1"

    assert client.delete(f"{RUNS}/{done['run']}").is_success
    assert [client.get(f"/api/uploads/{p}").status_code for p in pictures] == [404, 404]


def test_a_picture_with_nothing_in_it_is_a_result_too(client, tmp_path):
    add(client, onnx.finds({"y": [[0, 0, 0]] * 6}))
    *_, found, done = run(client, [upload(client, tmp_path)])
    assert found["items"] == [] and client.get(f"{RUNS}/{done['run']}").json()["title"] == "Nothing found"


def test_ollama_is_not_needed(client, monkeypatch, tmp_path):
    from app import model_server

    monkeypatch.setattr(model_server, "url", lambda: "http://127.0.0.1:9")
    add(client, onnx.finds({"y": HIT}))
    assert run(client, [upload(client, tmp_path)])[-1]["reason"] == "stop"


def test_what_goes_wrong_is_said(client, tmp_path):
    good, bad = upload(client, tmp_path), upload(client, tmp_path, "b.jpg", b"\xff\xd8\xff and so on")

    def last(pictures, model="shop"):
        event = run(client, pictures, model)[-1]
        assert event["type"] == "error", event
        return event["code"], event["text"]

    assert last([good]) == ("model_error", "shop is not one of your models that detect objects.")
    add(client, onnx.finds({"y": HIT}))
    assert last(["0" * 32 + ".png"]) == ("no_picture", "A picture is no longer there. Choose it again.")
    assert last([good, bad]) == ("bad_picture", "Picture 2 cannot be read. It may be damaged.")
    add(client, onnx.finds({"y": HIT}), "far", "depth")
    assert last([good], "far")[0] == "model_error"
    add(client, onnx.finds({"y": [[0.0] * 3] * 3}), "odd")
    code, text = last([good], "odd")
    assert code == "model_error" and text.startswith("odd gives") and "[1, 3, 3]" in text
    add(client, onnx.double(), "text")
    assert "text does not take a picture" in last([good], "text")[1]
    two = onnx.graph([onnx.numbers("y", HIT)], [onnx.value(n, [1, 3, 64, 64]) for n in "ab"],
                     [onnx.value("y", [1, 6, 60])])
    add(client, onnx.model(two), "two")
    assert "two needs 2 inputs" in last([good], "two")[1]


def test_the_size_of_the_input_can_be_open(client, tmp_path):
    """Such a model gets what its maker wrote down, or else what is usual."""
    from app.onnx import detect

    def size(shape, **metadata):
        return detect.input_size(shape, "tensor(float)", metadata)

    assert size([1, 3, 480, 640]) == (480, 640) and size(["batch", 3, "h", "w"]) == (640, 640)
    assert size([1, 3, "h", "w"], imgsz="[320, 416]") == (320, 416)
    for odd in ("[", "[1]", "['a', 'b']", "[10000000, 10000000]", "[0, 0]", "5"):
        assert size([1, 3, "h", "w"], imgsz=odd) == (640, 640)
    add(client, onnx.finds({"y": HIT}, size=["h", "w"]))
    assert run(client, [upload(client, tmp_path)])[-1]["reason"] == "stop"


@pytest.mark.parametrize("wrong", [
    {"pictures": []}, {"pictures": None}, {"pictures": ["0" * 32 + ".png"] * 21},
    {"pictures": ["../asthra.db"]}, {"pictures": ["0" * 32 + ".svg"]}, {"text": "what is it?"},
    {"picture": "0" * 32 + ".png"}, {"review": {}},
    {"task": "picture", "text": "x"}, {"task": "make", "text": "x"}])
def test_a_wrong_request_is_refused(client, wrong):
    body = {"task": "detect", "model": "shop", "pictures": ["0" * 32 + ".png"]}
    assert client.post(RUNS, json=body | wrong).status_code == 422
