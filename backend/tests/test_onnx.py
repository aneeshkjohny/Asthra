"""ONNX models run in a process of their own: a bad file, or a crash, does not stop the app."""
import asyncio
import subprocess
import sys
import tempfile
import time

import onnx_files as onnx
import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("onnxruntime")
X, Y = onnx.value("x", [1, 2]), onnx.value("y", [1, 2])
MISSING = "needs something that ONNX Runtime 1.32.0 does not have"


@pytest.fixture()
def isolated(client, monkeypatch, tmp_path):
    """The module, with a folder for temporary files in which nothing may be left."""
    from app.onnx import isolated

    folder = tmp_path / "temporary"
    folder.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(folder))
    yield isolated
    assert list(folder.iterdir()) == []


@pytest.fixture()
def save(tmp_path):
    def save(data):
        path = tmp_path / "model.onnx"
        path.write_bytes(data)
        return str(path)
    return save


def why_not(work):
    from app.onnx import Unusable

    with pytest.raises(Unusable) as refused:
        asyncio.run(work)
    return str(refused.value)


def test_what_a_file_says_about_itself(isolated, save):
    about = asyncio.run(isolated.about(save(onnx.double())))
    assert [(v.name, v.shape, v.type) for v in about.inputs] == [("x", [1, "n"], "tensor(float)")]
    assert [(v.name, v.shape, v.type) for v in about.outputs] == [("y", [1, "n"], "tensor(float)")]
    assert about.metadata == {"names": "{0: 'cat'}"}


def test_a_model_is_run_with_an_input(isolated, save):
    nodes = [onnx.node("Add", ["x", "x"], ["y"]), onnx.node("Neg", ["x"], ["z"])]
    path = save(onnx.model(onnx.graph(nodes, [X], [Y, onnx.value("z", [1, 2])])))
    twice, negative = asyncio.run(isolated.run(path, np.array([[1.5, 2]], np.float32)))
    assert (twice.tolist(), negative.tolist(), twice.dtype) == ([[3, 4]], [[-1.5, -2]], np.float32)


@pytest.mark.parametrize("data, says", [
    (b"", "is damaged, or is no ONNX model"), (b"This is a text.", "is damaged, or is no ONNX model"),
    (onnx.double()[:-9], "is damaged, or is no ONNX model"),
    (onnx.model(onnx.graph([onnx.node("Magic", ["x"], ["y"])], [X], [Y])), MISSING),
    (onnx.model(onnx.graph([onnx.node("Add", ["x", "x"], ["y"], (7, "acme"))], [X], [Y]),
                (8, onnx.message((1, "acme"), (2, 1)))), MISSING),  # an operator of its own
    (onnx.model(onnx.graph([onnx.node("Add", ["x", "x"], ["y"])], [X], [Y]), version=99), MISSING)])
def test_a_file_that_cannot_be_used_says_why(isolated, save, data, says):
    assert says in why_not(isolated.about(save(data)))
    assert says in why_not(isolated.run(save(data), np.ones((1, 2), np.float32)))


@pytest.mark.parametrize("place", ["other.bin", "../secret.bin", "absolute"])
@pytest.mark.parametrize("inside", [False, True])
def test_a_model_cannot_read_a_second_file(isolated, save, tmp_path, monkeypatch, place, inside):
    for name in ("other.bin", "../secret.bin"):
        (tmp_path / name).write_bytes(bytes(8))
    monkeypatch.chdir(tmp_path)
    data = onnx.elsewhere("w", str(tmp_path / "other.bin") if place == "absolute" else place)
    add = onnx.node("Add", ["x", "w"], ["y"])
    if inside:  # in a node instead of among the numbers of the model
        constant = onnx.node("Constant", [], ["w"], (5, onnx.message((1, "value"), (5, data), (20, 4))))
        path = save(onnx.model(onnx.graph([constant, add], [X], [Y])))
    else:
        path = save(onnx.model(onnx.graph([add], [X], [Y], (data,))))
    for work in (isolated.about(path), isolated.run(path, np.ones((1, 2), np.float32))):
        assert "one file" in why_not(work)


def test_an_input_that_does_not_fit_says_so(isolated, save):
    path = save(onnx.model(onnx.graph([onnx.node("Add", ["x", "x"], ["y"])], [X], [Y])))
    assert "with this input" in why_not(isolated.run(path, np.ones((1, 3), np.float32)))
    assert "with this input" in why_not(isolated.run(path, np.ones((1, 2), np.int64)))
    two = [X, onnx.value("z", [1, 2])]
    path = save(onnx.model(onnx.graph([onnx.node("Add", ["x", "z"], ["y"])], two, [Y])))
    assert "needs 2 inputs" in why_not(isolated.run(path, np.ones((1, 2), np.float32)))


def test_a_model_that_is_gone_is_not_called_damaged(isolated, tmp_path):
    with pytest.raises(OSError, match="FileNotFoundError"):
        asyncio.run(isolated.about(str(tmp_path / "gone.onnx")))


@pytest.mark.parametrize("code", ["import os; os.abort()", "raise SystemExit(3)", "print('not an answer')"])
def test_a_crash_is_reported(isolated, save, monkeypatch, code):
    monkeypatch.setattr(isolated, "COMMAND", [sys.executable, "-c", code])
    assert "stopped unexpectedly" in why_not(isolated.run(save(b""), np.ones(1)))


def test_a_model_that_takes_too_long_is_ended(isolated, save, monkeypatch, tmp_path):
    marker = tmp_path / "pid"
    code = f"import os, time; open({str(marker)!r}, 'w').write(str(os.getpid())); time.sleep(60)"
    monkeypatch.setattr(isolated, "COMMAND", [sys.executable, "-c", code])
    monkeypatch.setattr(isolated, "KILL_AFTER", 1)
    begin = time.monotonic()
    assert "took too long" in why_not(isolated.run(save(b""), np.ones(1)))
    assert time.monotonic() - begin < 10


def test_stopping_ends_the_process_and_leaves_nothing(isolated, save, monkeypatch, tmp_path):
    marker = tmp_path / "started"
    code = f"import time; open({str(marker)!r}, 'w').close(); time.sleep(60)"
    monkeypatch.setattr(isolated, "COMMAND", [sys.executable, "-c", code])

    async def stop():
        work = asyncio.create_task(isolated.run(save(b""), np.ones(1)))
        while not marker.exists():
            await asyncio.sleep(0.02)
        work.cancel()
        await asyncio.gather(work, return_exceptions=True)

    begin = time.monotonic()
    asyncio.run(stop())
    assert time.monotonic() - begin < 10


def test_a_computer_without_the_packages_says_so(client, monkeypatch):
    from app.onnx import worker

    monkeypatch.setitem(sys.modules, "onnxruntime", None)
    assert "no ONNX Runtime for this computer" in worker.answer({"want": "about", "model": "m"})["unusable"]


@pytest.mark.skipif(sys.platform != "linux", reason="other systems do not enforce this limit")
def test_a_model_that_needs_too_much_memory_says_so(isolated, save):
    nodes = [onnx.constant("size", [2 ** 33, 2]), onnx.node("Expand", ["x", "size"], ["y"])]  # 64 GB
    path = save(onnx.model(onnx.graph(nodes, [X], [onnx.value("y", ["n", 2])])))
    assert "too much memory" in why_not(isolated.run(path, np.ones((1, 2), np.float32)))


@pytest.mark.skipif(sys.platform != "linux", reason="other systems do not enforce this limit")
def test_a_process_cannot_use_all_the_memory(client):
    from app import isolation

    code = "from app.isolation import limit_resources; limit_resources(60, 2 ** 30); bytearray(2 ** 31)"
    result = subprocess.run([sys.executable, "-c", code], cwd=isolation.BACKEND,  # noqa: S603 - our own code
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 1 and "MemoryError" in result.stderr
