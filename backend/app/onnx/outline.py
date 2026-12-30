"""The shapes of objects: from the numbers of a model to small pictures that show where something is.

This runs in the process of the model, see worker.py.
"""
import base64
import io
from typing import Any

import numpy as np
from PIL import Image

from .detect import Array, Placed, best, certainties, certainty, of_yolo, unknown

USUAL = 512  # points, for the height and width of the input of a model that gives each point its kind
_MEAN = np.array([0.485, 0.456, 0.406], np.float32)[:, None, None]  # of the colours in ImageNet, with which
_DEVIATION = np.array([0.229, 0.224, 0.225], np.float32)[:, None, None]  # nearly all of these begin
_LONGEST = 1024  # points, for the shapes in one picture
_MOST = 100  # single objects in one picture
_LEAST = 0.001  # of the picture, for a kind that is more than specks
_MOST_KINDS = 10_000  # if a model does not say how many it knows
_NOTHING = -1

Region = tuple[float, float, float, float]  # left, top, right and bottom


def normalised(values: Array) -> Array:
    return (values - _MEAN) / _DEVIATION


def _scaled(numbers: Array, size: tuple[int, int], region: Region, how: Image.Resampling) -> Array:
    """A part of a picture made of numbers, in another size (width and height)."""
    return np.asarray(Image.fromarray(numbers).resize(size, how, region))


def _region(numbers: Array, placed: Placed, box: Region = (0, 0, 1, 1)) -> Region:
    """Where a part of the picture, given in shares of it, is in what a model made of its input."""
    down, across = numbers.shape[-2:]
    left, right = ((placed.left + share * placed.width) * across for share in (box[0], box[2]))
    top, bottom = ((placed.top + share * placed.height) * down for share in (box[1], box[3]))
    return left, top, min(right, across), min(bottom, down)


def _is_whole(numbers: Array) -> bool:
    return numbers.dtype.kind in "iu"


def _shape(points: Array) -> tuple[list[float], str]:
    """The box around these points, as shares of all, and a PNG of the box in which only they can be seen."""
    height, width = points.shape
    rows, columns = np.flatnonzero(points.any(axis=1)), np.flatnonzero(points.any(axis=0))
    top, bottom, left, right = int(rows[0]), int(rows[-1]) + 1, int(columns[0]), int(columns[-1]) + 1
    file = io.BytesIO()
    Image.fromarray(points[top:bottom, left:right]).save(file, "PNG", transparency=0)
    box = [round(n, 4) for n in (left / width, top / height, (right - left) / width, (bottom - top) / height)]
    return box, base64.b64encode(file.getvalue()).decode()


def _kinds(numbers: Array, region: Region, size: tuple[int, int]) -> Array:
    """For each point the kind with the highest number."""
    numbers = np.nan_to_num(numbers.astype(np.float32))
    highest = np.full(size[::-1], -np.inf, np.float32)
    kinds = np.full(size[::-1], _NOTHING)
    for kind in np.unique(numbers.argmax(axis=0)):  # there can be hundreds, but few of them in one picture
        here = _scaled(numbers[kind], size, region, Image.Resampling.BILINEAR)
        kinds[here > highest] = kind
        highest = np.maximum(here, highest)
    return kinds


def _of_each_point(output: Array, known: int, placed: Placed, size: tuple[int, int]) -> list[dict[str, Any]]:
    """Each kind with all of its points, the largest first."""
    region = _region(output, placed)
    if _is_whole(output):  # the kinds themselves. A model of one kind says 1 where it is
        numbers = output[0].astype(np.int64) - (known == 1)
        numbers[(numbers < 0) | (numbers >= (known or _MOST_KINDS))] = _NOTHING  # often 255 for "unknown"
        kinds = _scaled(numbers.astype(np.int32), size, region, Image.Resampling.NEAREST)
    elif len(output) == 1:
        here = _scaled(certainties(np.nan_to_num(output[0].astype(np.float32))), size, region,
                       Image.Resampling.BILINEAR)
        kinds = np.where(here >= 0.5, 0, _NOTHING)
    else:
        kinds = _kinds(output, region, size)
    found = []
    for kind, points in zip(*np.unique(kinds, return_counts=True), strict=True):
        share = float(points / kinds.size)
        if kind > _NOTHING and share >= _LEAST:
            box, shape = _shape(kinds == kind)
            found.append({"kind": int(kind), "share": round(share, 4), "box": box, "shape": shape})
    return sorted(found, key=lambda item: -item["share"])


def _of_each_object(rows: Array, pictures: Array, height: int, width: int, known: int, placed: Placed,
                    size: tuple[int, int]) -> list[dict[str, Any]] | None:
    """The shape of an object is a mix of all the pictures, and its last numbers say how much of each."""
    more = len(pictures)
    boxes = of_yolo(rows, known, more)
    if not boxes:
        return None
    corners, scores, kinds, doubles = boxes
    corners, shown = best((corners / [width, height, width, height], scores, kinds, doubles), placed, _MOST)
    numbers = (rows if len(rows) == len(scores) else rows.T)[:, -more:]
    found = []
    for i in shown:
        left, top = (min(round(float(corners[i, side]) * size[side]), size[side] - 1) for side in (0, 1))
        right, bottom = (max(round(float(corners[i, 2 + side]) * size[side]), start + 1)
                         for side, start in ((0, left), (1, top)))
        mix = np.nan_to_num(np.tensordot(numbers[i], pictures, 1)).astype(np.float32)
        part = _region(mix, placed, (left / size[0], top / size[1], right / size[0], bottom / size[1]))
        points = np.zeros(size[::-1], bool)
        points[top:bottom, left:right] = _scaled(mix, (right - left, bottom - top), part,
                                                 Image.Resampling.BILINEAR) > 0
        if points.any():
            box, shape = _shape(points)
            found.append({"kind": int(kinds[i]), "score": certainty(scores[i]), "box": box, "shape": shape})
    return found


def shapes(outputs: dict[str, Array], height: int, width: int, known: int,
           placed: Placed) -> list[dict[str, Any]]:
    """What a model has found, each with its shape: single objects, the most certain first, or kinds with
    all of their points. `known` is the number of kinds that it knows, or 0."""
    scale = _LONGEST / max(placed.points)
    size = max(round(placed.points[0] * scale), 1), max(round(placed.points[1] * scale), 1)
    first = [output[0] for output in outputs.values() if output.ndim > 2 and len(output) == 1 and output.size]
    pictures, lists = ([numbers for numbers in first if numbers.ndim == n] for n in (3, 2))
    found = None
    with np.errstate(invalid="ignore", over="ignore"):  # odd numbers are left out
        if len(outputs) == 2 and pictures and lists:
            rows, mixed = (numbers[0].astype(np.float32) for numbers in (lists, pictures))
            found = _of_each_object(rows, mixed, height, width, known, placed, size)
        elif len(outputs) == 1 and pictures and (len(pictures[0]) == 1 or not _is_whole(pictures[0])):
            found = _of_each_point(pictures[0], known, placed, size)
        elif len(outputs) == 1 and lists and _is_whole(lists[0]):
            found = _of_each_point(lists[0][None], known, placed, size)
    if found is None:
        raise unknown(outputs, "YOLO, and of models that give each point its kind")
    return found
