"""A tiny model for speech for the tests, in the files of a real one: it "hears" what it was told to.

Its decoder looks up what comes next by how many words there were before. It knows that only from the
memory that it gets back, as real ones do.
"""
import json

import onnx_files as onnx
from onnx_files import INT64, constant, graph, message, model, node, value

WORDS = ["ĠHello", "Ġworld", ".", "ĠGood", "bye", "ĠÃ¼ber", "Ġyou"]  # as in the files: Ġ is a space, Ã¼ is ü
SPECIAL = ["<|endoftext|>", "<|startoftranscript|>", "<|en|>", "<|de|>", "<|translate|>", "<|transcribe|>",
           "<|nospeech|>", "<|notimestamps|>"]
IDS = {word: i for i, word in enumerate(WORDS + SPECIAL)}
BEGIN = len(IDS)  # the token for the time 0
SIZE = BEGIN + 1501
BOOL, FLOAT = 9, 1
USUAL = (0.0, "ĠHello", "Ġworld", ".", 2.0, 2.0, "ĠGood", "bye", ".", 4.0)


def _scalar(name: str, number: int) -> bytes:
    data = message((2, INT64), (9, number.to_bytes(8, "little")))
    return node("Constant", [], [name], (5, message((1, "value"), (5, data), (20, 4))))


def _attribute(name: str, number: int) -> tuple[int, bytes]:
    return 5, message((1, name), (3, number), (20, 2))


def encoder(bands: int = 80) -> bytes:
    return model(graph([node("ReduceMean", ["input_features"], ["last_hidden_state"])],
                       [value("input_features", [1, bands, 3000])], [value("last_hidden_state", [1, 1, 1])]))


def decoder(says: tuple[float | str, ...], language: str = "en") -> bytes:
    """Times are in seconds. After what it says, it ends. Without a language, it is not asked for one."""
    tokens = [IDS[s] if isinstance(s, str) else BEGIN + round(s * 50) for s in says]
    script = [*([IDS[f"<|{language}|>"], 0] if language else []), *tokens, IDS["<|endoftext|>"]]
    past, present = "past_key_values.0", "present.0"
    return model(graph(
        [constant("script", script), constant("depth", [SIZE]), constant("form", [1, 1, -1, 1]),
         constant("whole", [1, -1, SIZE]), _scalar("two", 2), _scalar("one", 1),
         onnx.numbers("chance", [[0.0, 50.0]], [2]),
         node("Cast", ["input_ids"], ["seen"], _attribute("to", FLOAT)),
         node("Reshape", ["seen", "form"], ["new"]),
         node("Concat", [f"{past}.decoder.key", "new"], [f"{present}.decoder.key"], _attribute("axis", 2)),
         node("Shape", [f"{past}.decoder.key"], ["old_size"]), node("Gather", ["old_size", "two"], ["from"]),
         node("Shape", [f"{present}.decoder.key"], ["size"]), node("Gather", ["size", "two"], ["to"]),
         node("Range", ["from", "to", "one"], ["at"]), node("Gather", ["script", "at"], ["next"]),
         node("OneHot", ["next", "depth", "chance"], ["rows"]),
         node("Reshape", ["rows", "whole"], ["logits"]),
         node("Identity", ["encoder_hidden_states"], ["heard"]),
         constant("four", [1, 1, 1, 1]), node("Reshape", ["heard", "four"], [f"{present}.encoder.key"])],
        [value("input_ids", [1, "n"], INT64), value("encoder_hidden_states", [1, 1, 1]),
         value("use_cache_branch", [1], BOOL), value(f"{past}.decoder.key", [1, 1, "p", 1]),
         value(f"{past}.encoder.key", [1, 1, "e", 1])],
        [value("logits", [1, "n", SIZE]), value(f"{present}.decoder.key", [1, 1, "t", 1]),
         value(f"{present}.encoder.key", [1, 1, 1, 1])]))


def files(says: tuple[float | str, ...] = USUAL, language_of_model: str = "en",
          only_english: bool = False) -> dict[str, bytes]:
    """The content of each file, by its name on Hugging Face."""
    codes = {f"<|{code}|>": IDS[f"<|{code}|>"] for code in ("en", "de")}
    settings = {"suppress_tokens": [IDS["<|translate|>"]]} | ({} if only_english else {"lang_to_id": codes})
    tokenizer = {"model": {"vocab": {word: IDS[word] for word in WORDS}},
                 "added_tokens": [{"id": IDS[word], "content": word} for word in SPECIAL]}
    script = decoder(says, "" if only_english else language_of_model)
    return {"onnx/encoder_model_int8.onnx": encoder(), "onnx/decoder_model_merged_int8.onnx": script,
            "config.json": json.dumps({"model_type": "whisper", "num_mel_bins": 80, "d_model": 1,
                                       "decoder_attention_heads": 1}).encode(),
            "generation_config.json": json.dumps(settings).encode(),
            "tokenizer.json": json.dumps(tokenizer).encode()}


def keep(folder: str, name: str, **how: object) -> None:
    """Put such a model where Asthra keeps those that it downloaded."""
    import hashlib
    import os

    os.makedirs(folder, exist_ok=True)
    sources = {}
    for file, data in files(**how).items():  # type: ignore[arg-type]
        file = file.split("/")[-1]
        sha256 = hashlib.sha256(data).hexdigest()
        sources[file.split("_model")[0].split(".")[0]] = {
            "url": f"https://example.invalid/{file}", "size": len(data), "sha256": sha256}
        with open(os.path.join(folder, f"{sha256[:12]}-{file}"), "wb") as f:
            f.write(data)
    note = {"name": name, "kind": "Whisper", "licence": "mit", "files": sources}
    with open(os.path.join(folder, name.replace("/", "--").replace(":", "--") + ".json"), "w") as f:
        json.dump(note, f)
