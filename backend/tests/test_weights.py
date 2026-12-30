"""What a model file says about its parts. Such files come from strangers, so anything can be in them."""
import json
import struct

import pytest


def safetensors(shapes):
    head = json.dumps({"__metadata__": {"format": "pt"}} | {
        name: {"dtype": "F16", "shape": shape, "data_offsets": [0, 0]} for name, shape in shapes.items()})
    return struct.pack("<Q", len(head)) + head.encode()


def text(words):
    return struct.pack("<Q", len(words)) + words.encode()


def gguf(shapes):
    notes = (text("general.architecture") + struct.pack("<I", 8) + text("some")
             + text("a.number") + struct.pack("<If", 6, 1.5) + text("a.switch") + struct.pack("<IB", 7, 1)
             + text("some.words") + struct.pack("<IIQ", 9, 8, 2) + text("one") + text("two")
             + text("some.numbers") + struct.pack("<IIQ3i", 9, 5, 3, 1, 2, 3))
    parts = b"".join(text(name) + struct.pack(f"<I{len(shape)}QIQ", len(shape), *reversed(shape), 0, 0)
                     for name, shape in shapes.items())
    return b"GGUF" + struct.pack("<IQQ", 3, len(shapes), 5) + notes + parts


SHAPES = {"a.weight": [3840, 2560], "b.bias": [7], "c.weight": [320, 4, 3, 3]}


@pytest.mark.parametrize("form", [gguf, safetensors])
def test_the_shapes_are_read_from_the_start_of_a_file(form):
    from app import weights
    start = form(SHAPES)
    assert weights.shapes(start + b"numbers" * 1000) == SHAPES
    for length in range(0, len(start), 7):  # cut off anywhere
        assert weights.shapes(start[:length]) == {}


@pytest.mark.parametrize("start", [
    b"", b"PK\x03\x04 something else", b"\xff" * 5000, b"GGUF" + b"\xff" * 5000, b"GGUF" + b"\0" * 5000,
    b"GGUF" + struct.pack("<IQQ", 3, 1, 1) + text("deep") + struct.pack("<I", 9)
    + struct.pack("<IQ", 9, 1) * 50_000,
    struct.pack("<Q", 5000) + b"[" * 5000, struct.pack("<Q", 2) + b"[]", struct.pack("<Q", 8) + b'{"a": 1}'])
def test_anything_else_has_none(start):
    from app import weights
    assert weights.shapes(start) == {}


WHOLE = {"first_stage_model.decoder.conv_in.weight": [512, 4, 3, 3],
         "model.diffusion_model.input_blocks.0.0.weight": [320, 4, 3, 3]}
WORDS = "model.diffusion_model.input_blocks.1.1.transformer_blocks.0.attn2.to_k.weight"
EXTRA = "model.diffusion_model.label_emb.0.0.weight"
WAN = {"text_embedding.0.weight": [1536, 4096]}


@pytest.mark.parametrize("shapes, kind", [
    ({"cap_embedder.1.weight": [3840, 2560]}, "Z-Image"),
    ({"model.diffusion_model.cap_embedder.1.weight": [3840, 2560]}, "Z-Image"),
    ({"double_stream_modulation_img.lin.weight": [18432, 3072], "txt_in.weight": [3072, 7680]},
     "FLUX.2 Klein 4B"),
    ({"double_stream_modulation_img.lin.weight": [24576, 4096], "txt_in.weight": [4096, 12288]}, ""),  # 9B
    (WAN, "Wan 2.1 1.3B"), (WAN | {"vace_patch_embedding.weight": [1536, 96, 1, 2, 2]}, ""),
    ({"text_embedding.0.weight": [5120, 4096]}, ""),  # 14B
    (WHOLE | {WORDS: [320, 768]}, "Stable Diffusion 1.5"), (WHOLE | {WORDS: [320, 1024]}, ""),  # 2.1
    (WHOLE | {EXTRA: [1280, 2816]}, "Stable Diffusion XL"), (WHOLE | {EXTRA: [1280, 2560]}, ""),  # refiner
    ({}, "")])
def test_a_kind_is_recognised_by_its_shapes(shapes, kind):
    from app import picture_kinds
    assert picture_kinds.recognise(safetensors(shapes)) == picture_kinds.recognise(gguf(shapes)) == kind
