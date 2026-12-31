"""Finding models on Hugging Face. Asked only when somebody searches.

Ollama downloads the models for text itself. Those for pictures and video are for picture_models.py, and
those for speech for speech_models.py.
"""
import asyncio
import contextlib
import hashlib
import re
from collections.abc import Awaitable
from typing import TYPE_CHECKING, Any
from urllib.parse import quote

import httpx

from . import model_names, picture_kinds, weights
from .providers.base import Unavailable

if TYPE_CHECKING:  # it needs the providers, which need this
    from .fetching import Source

ADDRESS = "https://huggingface.co"
_PART_OF_MANY = re.compile(r"-\d{5}-of-\d{5}\.gguf$")
_BALANCED = ("Q4_K_M", "Q4_K", "Q4_K_S", "Q5_K_M", "Q4_0", "Q8_0")  # small, and hardly worse. Best first

_SMALL = 1_000_000  # bytes

_MAKES = {"text-to-image": "pictures", "image-to-image": "pictures", "diffusion-single-file": "pictures",
          "text-to-video": "video", "image-to-video": "video"}
_DRAWS = {"flux": "pictures", "lumina2": "pictures", "qwen_image": "pictures", "sd1": "pictures",
          "sd3": "pictures", "sdxl": "pictures", "wan": "video"}  # what a GGUF file calls its architecture
# Files that only belong to a model for pictures, or change one.
_PART_OF_ONE = re.compile(r"mmproj|imatrix|lora|unet|encoder|-of-\d{5}"
                          r"|(?:^|[-_.])(?:vae|ae|clip|u?mt5|t5)(?:[-_.]|$)", re.I)
_LARGE = 300_000_000  # bytes: a whole model has more

_LISTENS = "automatic-speech-recognition"
# The versions of a model for speech that a processor can use, by the end of the names of their files.
_FOR_PROCESSORS = {"_int8": "int8", "_quantized": "quantized", "_q4": "q4", "": "fp32"}
_BESIDES = ("config", "generation_config", "tokenizer")  # small files that it needs as well

# Published results that say something about daily use. All are shares of 100, more is better.
_BENCHMARKS = {
    "Idavidrein/gpqa": ("GPQA Diamond", "difficult questions about science"),
    "TIGER-Lab/MMLU-Pro": ("MMLU-Pro", "knowledge of many subjects"),
    "cais/hle": ("Humanity's Last Exam", "questions that few experts can answer"),
    "allenai/IFBench_test": ("IFBench", "doing exactly what was asked"),
    "openai/gsm8k": ("GSM8K", "mathematics from school"),
    "MathArena/aime_2026": ("AIME 2026", "mathematics from a competition"),
    "MMMU/MMMU_Pro": ("MMMU-Pro", "understanding pictures"),
    "SWE-bench/SWE-bench_Verified": ("SWE-bench Verified", "repairing real programs"),
    "ScaleAI/SWE-bench_Pro": ("SWE-bench Pro", "repairing large programs"),
}


class NotPublic(Unavailable):
    """There is no such model, or it is private: Hugging Face does not say which."""


async def _ask(path: str, **parameters: str | int | list[str]) -> httpx.Response:
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:  # some were renamed
            response = await client.get(ADDRESS + path, params=parameters)
        if response.status_code in (401, 403, 404):
            raise NotPublic("Hugging Face has no such model, or it is not public.")
        if response.status_code == 429:
            raise Unavailable("Hugging Face has had too many questions from here. Try again later.")
        if response.status_code != 200:
            raise Unavailable(f"Hugging Face answered with an error (status {response.status_code}).")
        return response
    except httpx.HTTPError:
        raise Unavailable("Could not reach Hugging Face. "
                          "Is this computer connected to the internet?") from None


async def _get(path: str, **parameters: str | int | list[str]) -> Any:
    try:
        return (await _ask(path, **parameters)).json()
    except ValueError:
        raise Unavailable("Hugging Face answered with something unexpected.") from None


def _files(model: dict[str, Any]) -> dict[str, int]:
    """Their names and sizes. A search does not give the sizes."""
    return {str(f["rfilename"]): int(f.get("size") or 0) for f in model.get("siblings") or []}


def _makes(model: dict[str, Any]) -> str:
    """ "pictures" or "video", or nothing for a model that answers with text."""
    gguf = model.get("gguf")
    gguf = gguf if isinstance(gguf, dict) else {}
    if (drawn := gguf.get("architecture")) in _DRAWS:
        return _MAKES.get(str(model.get("pipeline_tag")), _DRAWS[drawn])
    if gguf.get("context_length"):  # a model for text
        return ""
    if kind := model.get("pipeline_tag"):
        return _MAKES.get(kind, "")
    return next((_MAKES[tag] for tag in model.get("tags") or [] if tag in _MAKES), "")


def _picture_files(model: dict[str, Any]) -> list[str]:
    """Those that can be a whole model, not in a folder."""
    return [file for file in _files(model) if file.endswith((".gguf", ".safetensors"))
            and "/" not in file and not _PART_OF_ONE.search(file)]


def _is_for_speech(model: dict[str, Any]) -> bool:
    return model.get("pipeline_tag") == _LISTENS and not any(f.endswith(".gguf") for f in _files(model))


def _speech_versions(model: dict[str, Any]) -> list[tuple[str, dict[str, str]]]:
    """The whole versions of a Whisper model, with their files by what they are for."""
    files, versions = _files(model), []
    if (model.get("config") or {}).get("model_type") != "whisper":
        return []
    for ending, label in _FOR_PROCESSORS.items():
        for folder in ("onnx/", ""):
            parts = {"encoder": f"{folder}encoder_model{ending}.onnx",
                     "decoder": f"{folder}decoder_model_merged{ending}.onnx",
                     **{name: f"{name}.json" for name in _BESIDES}}
            # A model with more than 2 GB has its numbers in another file, which Asthra never opens.
            if all(f in files and f"{f}_data" not in files for f in parts.values()):
                versions.append((label, parts))
                break
    labels = [label for label, _ in versions]
    return [v for v in versions if v[0] != "quantized" or "int8" not in labels]  # that is the same


def _about(model: dict[str, Any]) -> dict[str, Any]:
    """What a model is like. Its abilities are read from the same places as Ollama does later."""
    gguf = model.get("gguf")
    gguf = gguf if isinstance(gguf, dict) else {}
    template = str(gguf.get("chat_template") or "")
    can = ["completion"]
    if model.get("pipeline_tag") in ("feature-extraction", "sentence-similarity", "text-ranking"):
        can = ["embedding"]
    if any("mmproj" in file for file in _files(model)):
        can.append("vision")
    if re.search(r"\btools\b|tool_calls", template):
        can.append("tools")
    if "<think>" in template or "enable_thinking" in template:
        can.append("thinking")
    if makes := _makes(model):
        can = [makes]
    if _is_for_speech(model):
        can = ["transcribe"]
    return {"id": str(model["id"]), "downloads": int(model.get("downloads") or 0),
            "likes": int(model.get("likes") or 0), "restricted": bool(model.get("gated")),
            "capabilities": can,
            "parameters": int(gguf.get("total") or 0), "context": int(gguf.get("context_length") or 0)}


async def _scores(model: str) -> list[dict[str, Any]]:
    """Results that its publisher or others have reported, in the order of the list above."""
    try:
        found = await _get(f"/api/models/{model}", **{"expand[]": ["evalResults"]})
        results = found.get("evalResults") or []
    except (Unavailable, AttributeError):
        return []  # they are not needed to download it
    scores: dict[str, dict[str, Any]] = {}
    for result in results:
        with contextlib.suppress(KeyError, TypeError, ValueError):
            benchmark, value = result["data"]["dataset"]["id"], float(result["data"]["value"])
            source = str((result["data"].get("source") or {}).get("url") or "")
            if benchmark in _BENCHMARKS and benchmark not in scores and 1 < value <= 100:
                name, about = _BENCHMARKS[benchmark]
                scores[benchmark] = {"name": name, "about": about, "value": round(value, 1),
                                     "source": source if source.startswith("https://") else ""}
    return [scores[benchmark] for benchmark in _BENCHMARKS if benchmark in scores]


async def small_files(name: str) -> list[tuple[str, bytes]]:
    """Those that belong to a model besides the large ones: their digests and contents."""
    repo, _, tag = name.removeprefix(model_names.HUB).partition(":")
    found = await _get(f"/v2/{repo}/manifests/{tag or 'latest'}")
    try:
        digests = [str(layer["digest"]) for layer in found["layers"] if int(layer["size"]) < _SMALL
                   and re.fullmatch("sha256:[0-9a-f]{64}", str(layer["digest"]))]
    except (KeyError, TypeError, ValueError):
        return []
    return [(digest, (await _ask(f"/v2/{repo}/blobs/{digest}")).content) for digest in digests]


async def search(words: str) -> list[dict[str, Any]]:
    """The most downloaded models that Ollama can use, and those for pictures, video and speech."""
    fields = ["downloads", "likes", "gated", "gguf", "pipeline_tag", "siblings", "tags", "config"]

    def ask(limit: int, **which: str) -> Awaitable[Any]:
        return _get("/api/models", search=words, sort="downloads", limit=limit, **which,
                    **{"expand[]": fields})
    found = await asyncio.gather(ask(20, apps="ollama"), ask(10, filter="text-to-image"),
                                 ask(10, filter="text-to-video"), ask(10, filter=f"onnx,{_LISTENS}"))
    models = {}
    for model in [model for answer in found if isinstance(answer, list) for model in answer]:
        with contextlib.suppress(KeyError, TypeError, ValueError, AttributeError):
            usable = (_speech_versions(model) if _is_for_speech(model)
                      else not _makes(model) or _picture_files(model))
            if usable:
                about = _about(model)
                models[about["id"]] = about
    return sorted(models.values(), key=lambda about: -about["downloads"])


async def _start_of(address: str) -> bytes:
    """The first part of a file, which says what kind of model it is."""
    start = bytearray()
    headers = {"Range": f"bytes=0-{weights.START - 1}", "Accept-Encoding": "identity"}
    try:
        async with (httpx.AsyncClient(timeout=20, follow_redirects=True) as client,
                    client.stream("GET", address, headers=headers) as response):
            if response.status_code not in (200, 206):
                raise Unavailable(f"Hugging Face answered with an error (status {response.status_code}).")
            async for piece in response.aiter_bytes():
                start += piece
                if len(start) >= weights.START:  # also if it sends all of the file
                    break
    except httpx.HTTPError:
        raise Unavailable("Could not reach Hugging Face. "
                          "Is this computer connected to the internet?") from None
    return bytes(start[:weights.START])


def _picture_versions(model: dict[str, Any]) -> "list[tuple[dict[str, Any], Source]]":
    """The versions of a model for pictures or video, smallest first, each with its file."""
    repo, commit = model["id"], model.get("sha")
    versions: list[tuple[dict[str, Any], Source]] = []
    sums = {str(f["rfilename"]): str((f.get("lfs") or {}).get("sha256") or "") for f in model["siblings"]}
    for file in _picture_files(model):
        size = _files(model)[file]
        if size < _LARGE or not commit or not sums[file] or not model_names.PLAIN.fullmatch(file):
            continue
        source: Source = {"url": f"{ADDRESS}/{repo}/resolve/{commit}/{quote(file)}", "size": size,
                          "sha256": sums[file]}
        label = model_names.version(file)[0].removesuffix(".safetensors")
        versions.append(({"name": f"{model_names.HUB}{repo}:{file}", "label": label, "size": size}, source))
    versions.sort(key=lambda version: version[0]["size"])
    return versions


async def picture_model(name: str) -> "tuple[Source, str, str]":
    """The file of this name for pictures or video, its kind or nothing, and its licence."""
    found = await _get(f"/api/models/{name.removeprefix(model_names.HUB).split(':')[0]}", blobs="true")
    try:
        licence = (found.get("cardData") or {}).get("license")
        source = next((source for offer, source in _picture_versions(found)
                       if offer["name"].lower() == name.lower()), None)
    except (KeyError, TypeError, ValueError, AttributeError):
        raise Unavailable("Hugging Face answered with something unexpected.") from None
    if not source:
        raise NotPublic("Hugging Face has no such file, or it is not a whole model.")
    kind = picture_kinds.recognise(await _start_of(source["url"]))
    return source, kind, licence if isinstance(licence, str) else ""


async def speech_model(name: str) -> "tuple[dict[str, Source], str]":
    """The files of this version of a model for speech, by what they are for, and its licence."""
    repo, _, label = name.removeprefix(model_names.HUB).partition(":")
    found = await _get(f"/api/models/{repo}", blobs="true")
    try:
        files = dict(_speech_versions(found)).get(label.lower())
        if not files:
            raise NotPublic("Hugging Face has no such version of a Whisper model.")
        at = f"/{found['id']}/resolve/{found['sha']}/"
        about = {str(f["rfilename"]): f for f in found["siblings"]}
        sources: dict[str, Source] = {
            role: {"url": f"{ADDRESS}{at}{file}", "size": int(about[file]["size"]),
                   "sha256": str(about[file]["lfs"]["sha256"])}
            for role, file in files.items() if role not in _BESIDES}
        licence = (found.get("cardData") or {}).get("license")
    except (KeyError, TypeError, ValueError, AttributeError):
        raise Unavailable("Hugging Face answered with something unexpected.") from None
    for role in _BESIDES:  # it gives no checksum for small files, so they are read to know it
        content = (await _ask(at + files[role])).content
        sources[role] = {"url": f"{ADDRESS}{at}{files[role]}", "size": len(content),
                         "sha256": hashlib.sha256(content).hexdigest()}
    return sources, licence if isinstance(licence, str) else ""


def _balanced(labels: list[str]) -> int | None:
    """Which of these versions is small and hardly worse."""
    kinds = [label.upper().removeprefix("UD-") for label in labels]
    return next((kinds.index(kind) for kind in _BALANCED if kind in kinds), None)


async def versions(name: str) -> dict[str, Any]:
    """What a model is like, and its versions that can be downloaded, smallest first.

    `kind`: of a model for pictures or video, or nothing if Asthra does not know it. None if it is for text.
    `speech`: it is for speech. Then Asthra downloads it itself as well.
    """
    found = await _get(f"/api/models/{name.removeprefix(model_names.HUB).split(':')[0]}", blobs="true")
    try:
        about, every = _about(found), _files(found)
        repo, card = about["id"], found.get("cardData") or {}
        licence = card.get("license") if isinstance(card.get("license"), str) else ""
        paint = _picture_versions(found) if _makes(found) else []
        files = {file: size for file, size in every.items()
                 if file.endswith(".gguf") and not re.search("mmproj|imatrix", file)}
        # The original that this only makes smaller. One that was trained further has other scores.
        original = next((str(tag).split(":", 2)[2] for tag in found.get("tags") or []
                         if str(tag).startswith("base_model:quantized:")), "")
    except (KeyError, TypeError, ValueError, AttributeError):
        raise Unavailable("Hugging Face answered with something unexpected.") from None

    if _is_for_speech(found):
        sizes = {label: sum(every[file] for file in parts.values())
                 for label, parts in _speech_versions(found)}
        return {**about, "licence": licence, "split": 0, "scores": [], "scores_of": "", "kind": None,
                "speech": True, "versions": [
                    {"name": f"{model_names.HUB}{repo}:{label}", "label": label, "size": size,
                     "balanced": label in ("int8", "quantized")}
                    for label, size in sorted(sizes.items(), key=lambda version: version[1])]}

    if _makes(found):
        best = _balanced([offer["label"] for offer, _ in paint])
        asks = paint and not about["restricted"]
        kind = picture_kinds.recognise(await _start_of(paint[best or 0][1]["url"])) if asks else ""
        return {**about, "licence": licence, "split": 0, "scores": [], "scores_of": "", "kind": kind,
                "speech": False,
                "versions": [offer | {"balanced": i == best} for i, (offer, _) in enumerate(paint)]}

    # Ollama downloads the file for reading pictures as well.
    pictures = min((size for file, size in every.items() if "mmproj" in file), default=0)
    whole = {file: model_names.version(file) for file in files if not _PART_OF_MANY.search(file)}
    split = {_PART_OF_MANY.sub(".gguf", file) for file in files if _PART_OF_MANY.search(file)}
    tags = [tag for _, tag in whole.values()]
    # If a version is there both ways, its short name is for the parts, which Ollama cannot download.
    in_parts = {model_names.version(file)[1] for file in split}
    offers: list[dict[str, Any]] = []
    for file, (label, tag) in whole.items():
        if tags.count(tag) > 1:  # several models in one place
            label, tag = file.rsplit("/", 1)[-1].removesuffix(".gguf"), file
        elif tag in in_parts:
            tag = file
        if "/" in file and tag.endswith(".gguf"):
            continue  # in a folder: there is no name to ask for it
        offers.append({"name": f"{model_names.HUB}{repo}:{tag}", "label": label,
                       "size": files[file] + pictures})
    offers.sort(key=lambda offer: offer["size"])
    best = _balanced([offer["label"] for offer in offers])
    scores = await _scores(original) if original else []
    return {**about, "licence": licence, "kind": None, "speech": False,
            "split": len(split - whole.keys()), "scores": scores, "scores_of": original if scores else "",
            "versions": [offer | {"balanced": i == best} for i, offer in enumerate(offers)]}
