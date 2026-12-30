"""Objects in a picture: from the file to what a model takes, and from its numbers to boxes.

This runs in the process of the model, see worker.py: a picture can also be made to do harm.
"""
import ast
from dataclasses import dataclass
from typing import Any

import numpy as np
from PIL import Image, ImageOps

from .base import BadPicture, Unusable

LEAST = 0.05  # objects that are less certain are left out
_MOST = 300  # objects in one picture
_OVERLAP = 0.45  # boxes of one kind that share more than this are the same object
USUAL = 640  # points, for the height and width of the input
_GREY = (114, 114, 114)  # what YOLO models know as "nothing here" from their training

Array = np.ndarray[Any, Any]


@dataclass(frozen=True)
class Placed:
    """Where the picture is in the input of the model, as shares of that."""
    left: float
    top: float
    width: float
    height: float
    points: tuple[int, int] = (1, 1)  # its own width and height


def input_size(shape: list[int | str | None], kind: str, metadata: dict[str, str],
               usual: int = USUAL) -> tuple[int, int]:
    """The height and width of the picture that a model takes."""
    colours = shape[1] if len(shape) == 4 else 0
    if colours != 3 and isinstance(colours, int) or kind not in ("tensor(float)", "tensor(float16)"):
        raise Unusable(f"does not take a picture in the usual form, but {shape} as {kind}.")
    height, width = shape[2:]
    if isinstance(height, int) and isinstance(width, int):
        return height, width
    try:
        size = ast.literal_eval(metadata.get("imgsz", ""))  # as Ultralytics writes it
        height, width = (size, size) if isinstance(size, int) else size
        if 32 <= height <= 4096 and 32 <= width <= 4096:
            return int(height), int(width)
    except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError):
        pass
    return usual, usual


def prepare(path: str, height: int, width: int, stretch: bool) -> tuple[Array, Placed]:
    """A picture as the input of a model: stretched to its size, or as it is with grey beside it."""
    try:
        with Image.open(path, formats=("PNG", "JPEG", "WEBP")) as file:
            picture = ImageOps.exif_transpose(file).convert("RGB")
    except MemoryError:
        raise
    except Exception as e:  # the readers of the formats have many kinds of errors
        raise BadPicture from e
    size = (width, height)
    if not stretch:
        scale = min(width / picture.width, height / picture.height)
        size = max(round(picture.width * scale), 1), max(round(picture.height * scale), 1)
    left, top = (width - size[0]) // 2, (height - size[1]) // 2
    whole = Image.new("RGB", (width, height), _GREY)
    whole.paste(picture.resize(size, Image.Resampling.BILINEAR), (left, top))
    values = np.asarray(whole, np.float32).transpose(2, 0, 1)[None] / 255
    return values, Placed(left / width, top / height, size[0] / width, size[1] / height, picture.size)


def _corners(centred: Array) -> Array:
    """From centre, width and height to left, top, right and bottom."""
    half = centred[:, 2:] / 2
    return np.concatenate([centred[:, :2] - half, centred[:, :2] + half], axis=1)


def certainties(values: Array) -> Array:
    """From 0 to 1. Most models of the DETR family leave the last step to the reader."""
    if values.size and values.min() >= 0 and values.max() <= 1:
        return values
    return 1 / (1 + np.exp(-np.clip(values, -50, 50)))


def _without_doubles(corners: Array, scores: Array, kinds: Array, most: int) -> Array:
    """Which boxes to keep: of those of one kind that overlap much, only the most certain."""
    left = np.argsort(-scores, kind="stable")
    areas = np.prod(corners[:, 2:] - corners[:, :2], axis=1)
    kept: list[int] = []
    while left.size and len(kept) < most:
        best, left = left[0], left[1:]
        kept.append(int(best))
        shared = np.clip(np.minimum(corners[best, 2:], corners[left, 2:])
                         - np.maximum(corners[best, :2], corners[left, :2]), 0, None).prod(axis=1)
        same = (kinds[left] == kinds[best]) & (shared > _OVERLAP * (areas[best] + areas[left] - shared))
        left = left[~same]
    return np.array(kept, int)


Boxes = tuple[Array, Array, Array, bool]  # corners, certainties, kinds, and whether there can be doubles


def of_yolo(rows: Array, known: int, more: int = 0) -> Boxes | None:
    """The boxes in the points of the input. After each can be `more` numbers, which are not read here."""
    a, b = rows.shape
    if b == 6 + more and a != 4 + known + more:  # YOLO that removes doubles itself
        return rows[:, :4], rows[:, 4], rows[:, 5].astype(int), False
    if a > 4 + more and (a == 4 + known + more or (b != 5 + known + more and a < b)):  # since version 8
        rows = rows.T
        scores = rows[:, 4:a - more]
    elif b > 5 + more and (b == 5 + known + more or a > b):  # older ones
        scores = rows[:, 5:b - more] * rows[:, 4:5]
    else:
        return None
    return _corners(rows[:, :4]), scores.max(axis=1), scores.argmax(axis=1), True


def unknown(outputs: dict[str, Array], known: str) -> Unusable:
    shapes = ", ".join(str(list(o.shape)) for o in outputs.values()) or "nothing"
    return Unusable(f"gives its results in a form that Asthra does not know: {shapes}. "
                    f"It knows those of {known}.")


def _read(outputs: dict[str, Array], height: int, width: int, known: int) -> Boxes:
    """The boxes as shares of the input."""
    lists = {name: o[0].astype(np.float32) for name, o in outputs.items() if o.ndim == 3 and len(o) == 1}
    for name in sorted(lists, key=lambda name: "box" not in name.lower()):
        boxes = lists[name]
        beside = [o for other, o in lists.items() if other != name and len(o) == len(boxes)]
        if boxes.shape[1] == 4 and beside:  # DETR and its successors
            scores = certainties(beside[0])
            which, kinds = np.nonzero(scores >= LEAST)  # one box can have several names
            return _corners(boxes[which]), scores[which, kinds], kinds, False

    boxes_of_yolo = of_yolo(next(iter(lists.values())), known) if len(outputs) == len(lists) == 1 else None
    if not boxes_of_yolo:
        raise unknown(outputs, "YOLO and of DETR")
    corners, scores, kinds, doubles = boxes_of_yolo
    return corners / [width, height, width, height], scores, kinds, doubles


def best(boxes: Boxes, placed: Placed, most: int) -> tuple[Array, Array]:
    """From boxes as shares of the input to shares of the picture, and which of them to show: the
    most certain first, without doubles."""
    corners, scores, kinds, doubles = boxes
    corners = (corners - [placed.left, placed.top] * 2) / ([placed.width, placed.height] * 2)
    corners = np.where(np.isfinite(corners), np.clip(corners, 0, 1), np.nan)
    boxed = (corners[:, 2] > corners[:, 0]) & (corners[:, 3] > corners[:, 1])
    good = np.flatnonzero((scores >= LEAST) & boxed)
    if doubles:
        return corners, good[_without_doubles(corners[good], scores[good], kinds[good], most)]
    return corners, good[np.argsort(-scores[good], kind="stable")[:most]]


def certainty(score: Any) -> float:
    return round(min(float(score), 1), 4)


def objects(outputs: dict[str, Array], height: int, width: int, known: int,
            placed: Placed) -> list[dict[str, Any]]:
    """What a model has found, the most certain first, with each box as shares of the picture:
    left, top, width and height. `known` is the number of kinds that it knows, or 0."""
    with np.errstate(invalid="ignore", over="ignore"):  # odd numbers are left out below
        boxes = _read(outputs, height, width, known)
        corners, shown = best(boxes, placed, _MOST)
    _, scores, kinds, _ = boxes
    return [{"kind": int(kinds[i]), "score": certainty(scores[i]),
             "box": [round(float(n), 4) for n in (*corners[i, :2], *(corners[i, 2:] - corners[i, :2]))]}
            for i in shown]
