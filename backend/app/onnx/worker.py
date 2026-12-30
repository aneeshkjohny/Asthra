"""The process that runs one model file: python -m app.onnx.worker

It uses only the processor, and never loads operators from other libraries.
"""
import ast
import os
import time
from typing import Any

from ..isolation import serve
from .base import NONE_HERE, BadPicture, Unusable

MEMORY = 8 * 1024 ** 3  # bytes, of which each thread reserves some
THREADS = 16  # more hardly make one picture faster
MOST_NAMES = 10_000


def _out_of_memory(error: Exception) -> bool:
    says = ("allocate memory", "bad_alloc", "bad allocation")
    return isinstance(error, MemoryError) or any(words in str(error) for words in says)


def _load(ort: Any, path: str) -> Any:
    with open(path, "rb") as f:
        data = f.read()
    options = ort.SessionOptions()
    options.log_severity_level = 4  # its messages can quote the file
    if (os.cpu_count() or 1) > THREADS:
        options.intra_op_num_threads = THREADS
    try:
        # Given as bytes in an empty folder, a model cannot have numbers in other files. It could
        # name any file of this computer. The tests make sure that ONNX Runtime refuses them.
        return ort.InferenceSession(data, options, providers=["CPUExecutionProvider"])
    except Exception as e:  # its errors have no class in common
        if _out_of_memory(e):
            raise MemoryError from e
        if "xternal data" in str(e):
            why = "keeps its numbers in a second file. Asthra can use only models that are in one file."
        elif type(e).__name__ == "InvalidProtobuf" or "No graph was found" in str(e):
            why = "is damaged, or is no ONNX model."
        else:
            why = (f"needs something that ONNX Runtime {ort.__version__} does not have, such as operators of "
                   "its own or a newer version of ONNX.")
        raise Unusable(why) from e


def _names(text: str) -> list[str]:
    """The names of the objects, as Ultralytics writes them: {0: 'cat', 1: 'dog'}.

    They are only read, never run. That happens in this process, because text that was made to do harm
    can also crash the reader.
    """
    try:
        found = ast.literal_eval(text)
        if isinstance(found, dict):
            found = [found.get(i, "") for i in range(max(found) + 1)] if max(found) < MOST_NAMES else []
        if not isinstance(found, (list, tuple)):
            return []
        names = [" ".join(str(name).split())[:100] for name in found[:MOST_NAMES]]
        return [name.encode("utf-8", "replace").decode() for name in names]  # half characters cannot be saved
    except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError):
        return []  # then the user gives them


def _about(session: Any) -> dict[str, Any]:
    metadata = session.get_modelmeta().custom_metadata_map
    return {**{side: [{"name": v.name, "shape": v.shape, "type": v.type} for v in values]
               for side, values in (("inputs", session.get_inputs()), ("outputs", session.get_outputs()))},
            "metadata": metadata, "names": _names(metadata.get("names", ""))}


def _run(session: Any, values: Any) -> dict[str, Any]:
    """The outputs of a model for its one input, by their names."""
    try:
        outputs = session.run(None, {session.get_inputs()[0].name: values})
    except Exception as e:
        if _out_of_memory(e):
            raise MemoryError from e
        raise Unusable("cannot be run with a picture.") from e
    if not all(hasattr(output, "dtype") and output.dtype.kind in "fiu" for output in outputs):
        raise Unusable("gives something other than numbers.")
    return {about.name: output for about, output in zip(session.get_outputs(), outputs, strict=True)}


def _detect(session: Any, pictures: list[str], known: int, shapes: bool) -> dict[str, Any]:
    """The objects in each of the pictures, and how many seconds the model took."""
    from . import detect, outline  # they need NumPy, which is not everywhere

    inputs = session.get_inputs()
    if len(inputs) != 1:
        raise Unusable(f"needs {len(inputs)} inputs, and Asthra can give it only one.")
    metadata = session.get_modelmeta().custom_metadata_map
    forms = [output.shape for output in session.get_outputs()]
    # Models that give each point its kind, and not from Ultralytics, whose files have notes.
    normal = shapes and len(forms) == 1 and "imgsz" not in metadata
    height, width = detect.input_size(inputs[0].shape, inputs[0].type, metadata,
                                      outline.USUAL if normal else detect.USUAL)
    # These and the DETR family were trained with stretched pictures, and YOLO with grey beside them.
    stretch = normal or len(forms) > 1 and any(form[2:] == [4] for form in forms)
    found = []
    for i, path in enumerate(pictures):
        try:
            values, placed = detect.prepare(path, height, width, stretch)
        except BadPicture as e:
            raise BadPicture(i) from e
        if normal:
            values = outline.normalised(values)
        if inputs[0].type == "tensor(float16)":
            values = values.astype("float16")
        begin = time.perf_counter()
        outputs = _run(session, values)
        seconds = time.perf_counter() - begin
        read = outline.shapes if shapes else detect.objects
        found.append({"seconds": seconds, "items": read(outputs, height, width, known, placed)})
    return {"pictures": found}


def answer(request: dict[str, Any]) -> dict[str, Any]:
    os.putenv("OPENBLAS_NUM_THREADS", "1")  # for NumPy, which does little here
    try:
        import onnxruntime as ort
    except ImportError as e:
        return {"unusable": NONE_HERE, "cause": type(e).__name__}
    ort.disable_telemetry_events()  # there are some on Windows
    os.chdir(request["folder"])
    try:
        session = _load(ort, request["model"])
        if request["want"] == "about":
            return _about(session)
        return _detect(session, request["pictures"], request["known"], request["want"] == "outline")
    except Unusable as e:
        return {"unusable": str(e), "cause": type(e.__cause__ or e).__name__}
    except BadPicture as e:
        return {"bad_picture": e.args[0]}
    except MemoryError:
        return {"unusable": "needs too much memory.", "cause": "MemoryError"}
    except OSError as e:
        return {"failed": type(e).__name__}


if __name__ == "__main__":
    serve(answer, MEMORY)
