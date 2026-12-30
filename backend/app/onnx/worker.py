"""The process that runs one model file: python -m app.onnx.worker

It uses only the processor, and never loads operators from other libraries.
"""
import ast
import os
from typing import Any

from ..isolation import serve
from .base import NONE_HERE, Unusable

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


def _run(np: Any, session: Any) -> dict[str, Any]:
    inputs = session.get_inputs()
    if len(inputs) != 1:
        raise Unusable(f"needs {len(inputs)} inputs, and Asthra can give it only one.")
    values = np.load("input.npy", allow_pickle=False)
    try:
        outputs = session.run(None, {inputs[0].name: values})
    except Exception as e:
        if _out_of_memory(e):
            raise MemoryError from e
        raise Unusable("cannot be run with this input.") from e
    names = [f"{i}.npy" for i in range(len(outputs))]
    for name, output in zip(names, outputs, strict=True):
        if not isinstance(output, np.ndarray) or output.dtype == object:
            raise Unusable("gives something other than numbers.")
        np.save(name, output, allow_pickle=False)
    return {"outputs": names}


def answer(request: dict[str, Any]) -> dict[str, Any]:
    os.putenv("OPENBLAS_NUM_THREADS", "1")  # for NumPy, which only reads and writes files here
    try:
        import numpy as np
        import onnxruntime as ort
    except ImportError as e:
        return {"unusable": NONE_HERE, "cause": type(e).__name__}
    ort.disable_telemetry_events()  # there are some on Windows
    os.chdir(request["folder"])
    try:
        session = _load(ort, request["model"])
        return _about(session) if request["want"] == "about" else _run(np, session)
    except Unusable as e:
        return {"unusable": str(e), "cause": type(e.__cause__ or e).__name__}
    except MemoryError:
        return {"unusable": "needs too much memory.", "cause": "MemoryError"}
    except OSError as e:
        return {"failed": type(e).__name__}


if __name__ == "__main__":
    serve(answer, MEMORY)
