"""How far away everything in a picture is: from the numbers of a model to a grey picture.

This runs in the process of the model, see worker.py.
"""
import base64
import io

import numpy as np
from PIL import Image

from .detect import Array, Placed, unknown

USUAL = (518, 384)  # points, for the height and width of the input: Depth Anything, and older ones
_LONGEST = 640  # points, for the grey picture. Few models give more


def picture(outputs: dict[str, Array], metres: bool, placed: Placed) -> str:
    """A PNG in the shape of the picture, in which the nearest point is white and the farthest is black.

    Most models give high numbers for what is near. Those that give `metres` do the opposite, and their
    reciprocal is the same as what the others give.
    """
    [numbers] = outputs.values() if len(outputs) == 1 else [np.zeros(0)]
    if not numbers.size or numbers.ndim not in (3, 4) or numbers.size != np.prod(numbers.shape[-2:]):
        raise unknown(outputs, "models that give one number for each point of the picture")
    numbers = numbers.reshape(numbers.shape[-2:]).astype(np.float32)
    known = np.isfinite(numbers) & ((numbers > 0) | (not metres))
    if metres:
        numbers = 1 / np.where(known, numbers, 1)
    low, high = (numbers[known].min(), numbers[known].max()) if known.any() else (0, 0)
    near = np.where(known, (numbers - low) / (high - low), 0) if high > low else np.zeros_like(numbers)

    scale = _LONGEST / max(placed.points)
    size = max(round(placed.points[0] * scale), 1), max(round(placed.points[1] * scale), 1)
    grey = Image.fromarray(near.astype(np.float32) * 255).resize(size, Image.Resampling.BILINEAR)
    file = io.BytesIO()
    Image.fromarray(np.asarray(grey).round().astype(np.uint8)).save(file, "PNG")
    return base64.b64encode(file.getvalue()).decode()
