"""What a model is for. Nothing in an ONNX file says so, but the shapes of its outputs give it away."""
from .base import About

# The objects of the COCO pictures, in their order. Most public models that tell 80 kinds apart know these.
COCO = """person, bicycle, car, motorcycle, airplane, bus, train, truck, boat, traffic light, fire hydrant,
stop sign, parking meter, bench, bird, cat, dog, horse, sheep, cow, elephant, bear, zebra,
giraffe, backpack, umbrella, handbag, tie, suitcase, frisbee, skis, snowboard, sports ball, kite,
baseball bat, baseball glove, skateboard, surfboard, tennis racket, bottle, wine glass, cup, fork,
knife, spoon, bowl, banana, apple, sandwich, orange, broccoli, carrot, hot dog, pizza, donut,
cake, chair, couch, potted plant, bed, dining table, toilet, tv, laptop, mouse, remote, keyboard,
cell phone, microwave, oven, toaster, sink, refrigerator, book, clock, vase, scissors, teddy bear,
hair drier, toothbrush""".replace("\n", " ").split(", ")

_MASKS = 32  # a YOLO model that outlines objects gives so many numbers for each, and as many pictures
_WIDEST = 5  # no picture is so many times wider than high, but a list of boxes is longer than that


def _count(size: int | str | None, others: int = 0) -> int:
    """0 if it is not known."""
    return max(size - others, 0) if isinstance(size, int) else 0


def _of_a_list(rows: int | str | None, columns: int | str | None) -> tuple[str, int]:
    """One output with two sizes: a list of boxes, or a picture with the depth of each point."""
    if columns == 6:  # a box, its certainty and its kind
        return "detect", 0
    if isinstance(rows, int) and rows > 4 and (not isinstance(columns, int) or columns > _WIDEST * rows):
        return "detect", rows - 4  # YOLO since version 8
    if isinstance(rows, int) and isinstance(columns, int) and columns > 5 and rows > _WIDEST * columns:
        return "detect", columns - 5  # older ones
    return "depth", 0


def guess(about: About) -> tuple[str, int]:
    """`detect`, `outline` or `depth`, or nothing, and how many kinds of objects it knows, or 0."""
    shapes = [output.shape for output in about.outputs]
    lists = [shape for shape in shapes if len(shape) == 3]
    pictures = [shape for shape in shapes if len(shape) == 4]
    for boxes in lists:
        beside = [shape for shape in lists if shape is not boxes and shape[1] == boxes[1]]
        if boxes[2] == 4 and beside:  # DETR and its successors
            return "outline" if pictures else "detect", _count(beside[0][2])
    if len(lists) == 1 and len(pictures) == 1 and pictures[0][1] == _MASKS:
        return "outline", 0 if lists[0][2] == 6 + _MASKS else _count(lists[0][1], 4 + _MASKS)
    if len(shapes) == 1 and "int" in about.outputs[0].type and (lists or pictures and pictures[0][1] == 1):
        return "outline", 0  # for each point the number of its kind
    if len(shapes) == 1 and pictures:
        return ("depth", 0) if pictures[0][1] == 1 else ("outline", _count(pictures[0][1]))
    if len(shapes) == 1 and lists:
        return _of_a_list(lists[0][1], lists[0][2])
    return "", 0
