"""Ollama: its addresses, and the form of its requests and answers. Nothing else in the app knows them."""
import asyncio
import json
import re
from collections import defaultdict
from collections.abc import AsyncGenerator, Callable
from contextlib import aclosing
from functools import partial
from typing import Any, BinaryIO

import httpx
from fastapi.concurrency import run_in_threadpool

from .. import config, hugging_face, manifest, model_names
from ..logging_setup import log
from ..model_server import shown
from .base import (
    Delta,
    Details,
    Done,
    Event,
    Failed,
    Model,
    Report,
    Request,
    ToolCalls,
    TooLong,
    Unavailable,
    Usage,
)

_CANNOT_SEE = ("This model cannot see pictures. That includes scanned pages that nothing could read as text. "
               "Choose a model with vision.")
# What Ollama says when it cannot get a model, and what that means. The first that fits counts.
_NO_MODEL = [(re.compile(says, re.I), meaning) for says, meaning in (
    ("no Location header",
     "This Ollama cannot download all files of this model. A newer one may be able to."),
    ("sharded", "This version is split into several files, which Ollama cannot download. Choose another."),
    ("not a valid quantization", "There is no such version of this model."),
    (r"newer version|\b412\b", "This model needs a newer Ollama. Update it, then try again."),
    ("no space", "There is not enough space on the disk of the model server."),
    ("no such host|dial tcp|unreachable|i/o timeout|connection re",
     "The model server could not reach the internet, or lost the connection. Try again to go on from here."),
    (r"does not match original host|\b40[13]\b|restricted",
     "Hugging Face has no such model, or it is not public."),
)]
_PIECE = 4 * 1024 * 1024
_UNLOAD_SECONDS = 15  # for other models to leave the graphics card. One in use stays until it is done


class _Stuck(Unavailable):
    """At a small file that Hugging Face sends at once, instead of saying where it is."""


_TOO_LONG = re.compile(r"request \((\d+) tokens\) exceeds the available context size")


def _is_cloud(name: str, info: dict[str, Any]) -> bool:
    tag = name.rsplit(":", 1)[-1]
    return bool(info.get("remote_host") or info.get("remote_model")
                or tag == "cloud" or tag.endswith("-cloud"))


_warned: set[str] = set()
_used: defaultdict[str, set[str]] = defaultdict(set)  # by address: the models that Asthra has asked something


def _changed(name: str, digest: str | None) -> bool:
    if not manifest.differs(name, digest):
        return False
    if name not in _warned:
        _warned.add(name)
        log.warning("%s is not the build that models.json describes, so it may behave differently", name)
    return True


def _reads_pages(name: str) -> bool:
    """Whether a model only reads scanned pages. Asked anything else, it writes nonsense."""
    entry = manifest.find(name)
    return bool(name == config.OCR_MODEL or (entry and "ocr" in entry.capabilities)
                or re.search(r"ocr(?![a-z])", name, re.I))  # Ollama does not say, but their names do


def _model(info: dict[str, Any]) -> Model:
    details = info.get("details") or {}
    return Model(
        name=info["name"],
        size=info.get("size", 0),
        family=details.get("family", ""),
        parameter_size=details.get("parameter_size", ""),
        quantization=details.get("quantization_level", ""),
        capabilities=[*(info.get("capabilities") or []), *(["ocr"] if _reads_pages(info["name"]) else [])],
        changed=_changed(info["name"], info.get("digest")),
    )


# At most for a page. Without a graphics card, one with little text can take two minutes.
_OCR_TOKENS, _OCR_SECONDS = 4096, 600

# A layout marker at the start of a line: a known region label followed by 4 numbers.
_OCR_REGION = re.compile(
    r"^[ \t]*(?:text|title|sub_title|table|table_caption|image|image_caption|figure|"
    r"figure_caption|formula|header|footer|page_number)[ \t]*"
    r"\[+\s*\d+\s*,\s*\d+\s*,\s*\d+\s*,\s*\d+\s*\]+[ \t]*", re.M)


def _clean_ocr(text: str) -> str:
    """Strip the layout markers that some OCR models write. Numbers inside the document are kept."""
    text = _OCR_REGION.sub("", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _merge_tool_calls(merged: list[dict[str, Any]], incoming: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Accumulate Ollama/OpenAI-style tool calls, which may stream across chunks.

    Handles dict `arguments` (single chunk) as well as JSON-string fragments, and
    parallel calls keyed by `function.index`.
    """
    for tc in incoming:
        fn = tc.get("function", {})
        idx = fn.get("index", 0)
        while len(merged) <= idx:
            merged.append({"function": {"index": idx, "name": "", "arguments": {}}})
        target = merged[idx]
        if "id" in tc and "id" not in target:
            target["id"] = tc["id"]
        tfn = target["function"]
        if fn.get("name"):
            tfn["name"] = fn["name"]
        args = fn.get("arguments")
        if isinstance(args, dict):
            tfn["arguments"].update(args)
        elif isinstance(args, str) and args:
            target.setdefault("_raw_args", "")
            target["_raw_args"] += args
    return merged


def _finalize_tool_calls(tool_calls: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ensure every call has a dict `arguments`; parse any accumulated JSON string."""
    out: list[dict[str, Any]] = []
    for tc in tool_calls:
        t = dict(tc)
        raw = t.pop("_raw_args", None)
        fn = dict(t.get("function", {}))
        args = fn.get("arguments")
        if isinstance(args, str):
            try:
                fn["arguments"] = json.loads(args or "{}")
            except ValueError:
                fn["arguments"] = {}
        if raw:
            try:
                fn["arguments"] = json.loads(raw)
            except ValueError:
                pass
        fn.setdefault("arguments", {})
        t["function"] = fn
        out.append(t)
    return out


def _in_the_way(model: str, loaded: list[dict[str, Any]]) -> set[str]:
    """The loaded models that keep this one from having the graphics card to itself."""
    wanted = model_names.full(model)
    others = {m["name"] for m in loaded if m["name"] != wanted and m.get("size_vram")}
    # If it is there already, but got too little room beside them, it stays slow until it is loaded anew.
    squeezed = {m["name"] for m in loaded if m["name"] == wanted and m.get("size_vram", 0) < m.get("size", 0)}
    return others | squeezed if others else set()


def _why_not(name: str, says: str) -> Unavailable:
    for pattern, meaning in _NO_MODEL:
        if pattern.search(says):
            return (_Stuck if "no Location header" in says else Unavailable)(meaning)
    if "does not exist" in says and not name.startswith(model_names.HUB):
        return Unavailable("The Ollama library has no model of this name.")
    return Unavailable(f"Ollama says: {says[:300]}")


def _usage(chunk: dict[str, Any]) -> Usage:
    return Usage(total_ns=chunk.get("total_duration") or 0, reply_tokens=chunk.get("eval_count") or 0,
                 reply_ns=chunk.get("eval_duration") or 0, prompt_tokens=chunk.get("prompt_eval_count") or 0)


class Ollama:
    def __init__(self, address: str) -> None:
        self.address = address

    async def _get(self, path: str, timeout: float) -> dict[str, Any]:
        """Never repeats what the server sent: something other than Ollama may have answered."""
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.get(self.address + path)  # redirects are not followed
        except httpx.TimeoutException:
            raise Unavailable("It did not answer in time.") from None
        except httpx.HTTPError:
            raise Unavailable("Could not connect to it. Is it running, "
                              "and does it accept other computers?") from None
        if response.is_redirect:
            raise Unavailable("It answered with a redirect. Enter the address it leads to.")
        if response.status_code != 200:
            raise Unavailable(f"It answered with an error (status {response.status_code}).")
        try:
            body = response.json()
        except ValueError:
            body = None
        if not isinstance(body, dict):
            raise Unavailable("Something answered, but it is not Ollama.")
        return body

    async def version(self, timeout: float) -> str | None:
        version = (await self._get("/api/version", timeout)).get("version")
        return version if version and isinstance(version, str) else None

    async def list_models(self, timeout: float) -> list[Model]:
        """Without the cloud models, unless those are switched on."""
        body = await self._get("/api/tags", timeout)
        try:
            return [_model(info) for info in body["models"] or []
                    if config.ALLOW_CLOUD_MODELS or not _is_cloud(info["name"], info)]
        except (KeyError, TypeError, AttributeError):
            raise Unavailable("Something answered, but it is not Ollama.") from None

    async def details(self, model: str) -> Details:
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                response = await client.post(f"{self.address}/api/show", json={"model": model})
            shown = response.raise_for_status().json()
            info = shown.get("model_info") or {}
            length = info.get(f"{info.get('general.architecture')}.context_length")
            return Details(length if isinstance(length, int) and length > 0 else None,
                           shown.get("capabilities") or [])
        except (httpx.HTTPError, ValueError, AttributeError):
            return Details()  # the request itself will say what is wrong

    async def _loaded(self) -> list[dict[str, Any]]:
        return (await self._get("/api/ps", 5)).get("models") or []

    async def _unload(self, which: Callable[[list[dict[str, Any]]], set[str]]) -> bool:
        """Unload these of the loaded models, and wait until they are gone. False if that did not work."""
        try:
            async with asyncio.timeout(_UNLOAD_SECONDS), httpx.AsyncClient(timeout=5) as client:
                leaving = which(await self._loaded())
                for name in leaving:
                    unload = {"model": name, "keep_alive": 0}
                    (await client.post(f"{self.address}/api/generate", json=unload)).raise_for_status()
                while leaving & {m["name"] for m in await self._loaded()}:  # it answers before they are gone
                    await asyncio.sleep(0.1)
        except (TimeoutError, Unavailable, httpx.HTTPError, KeyError, TypeError, AttributeError):
            return False
        return True

    async def make_room(self, model: str) -> None:
        if not self.is_cloud_model(model) and not await self._unload(partial(_in_the_way, model)):
            log.warning("Other models may still be loaded, so %s may be slower than it could be", model)

    async def leave_the_card(self) -> None:
        used = _used[self.address]
        if used and not await self._unload(lambda loaded: used & {m["name"] for m in loaded}):
            log.warning("Models that Asthra used may still be in the graphics memory")

    def is_cloud_model(self, name: str) -> bool:
        return _is_cloud(name, {})

    async def _steps(self, path: str, body: dict[str, Any]) -> AsyncGenerator[dict[str, Any]]:
        """What Ollama reports while it gets a model, to its successful end."""
        name = body["model"]
        try:
            # It checks a file after the last byte of it, which can take minutes and is done silently.
            async with (httpx.AsyncClient(timeout=httpx.Timeout(900, connect=10)) as client,
                        client.stream("POST", self.address + path, json=body) as response):
                async for line in response.aiter_lines():
                    step = json.loads(line or "{}")
                    if step.get("error"):
                        raise _why_not(name, str(step["error"]))
                    if step.get("status") == "success":
                        return
                    yield step
        except httpx.HTTPError:
            raise Unavailable("Lost the connection to Ollama. Try again to go on from here.") from None
        except (ValueError, AttributeError):
            raise Unavailable("Something answered, but it is not Ollama.") from None
        raise Unavailable("Ollama stopped before the model was complete. Try again to go on from here.")

    async def pull(self, name: str, report: Report) -> None:
        try:
            await self._pull(name, report)
        except _Stuck as stuck:
            if not name.startswith(model_names.HUB):
                raise
            try:
                small = await hugging_face.small_files(name)
                async with httpx.AsyncClient(timeout=60) as client:
                    for digest, content in small:  # Ollama checks that they are the right ones
                        await client.post(f"{self.address}/api/blobs/{digest}", content=content)
            except (Unavailable, httpx.HTTPError):
                raise stuck from None
            await self._pull(name, report)  # it does not download what it has

    async def _pull(self, name: str, report: Report) -> None:
        files: dict[str, tuple[int, int]] = {}  # a model has several
        async with aclosing(self._steps("/api/pull", {"model": name})) as steps:
            async for step in steps:
                if step.get("digest") and step.get("total"):
                    files[step["digest"]] = step.get("completed") or 0, step["total"]
                    report(sum(done for done, _ in files.values()), sum(total for _, total in files.values()))

    async def add_file(self, name: str, file: BinaryIO, size: int, sha256: str, report: Report) -> None:
        async def pieces() -> AsyncGenerator[bytes]:
            sent = 0
            while piece := await run_in_threadpool(file.read, _PIECE):
                yield piece
                sent += len(piece)
                report(sent, size)

        blob = f"{self.address}/api/blobs/sha256:{sha256}"
        report(0, size)
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(900, connect=10)) as client:
                if (await client.head(blob)).status_code != 200:  # else it has the file already
                    length = {"Content-Length": str(size)}
                    response = await client.post(blob, content=pieces(), headers=length)
                    if response.status_code not in (200, 201):
                        raise _why_not(name, response.text)
        except httpx.HTTPError:
            raise Unavailable("Lost the connection to Ollama.") from None
        report(size, size)
        body = {"model": name, "files": {f"{name.split(':')[0]}.gguf": f"sha256:{sha256}"}}
        async with aclosing(self._steps("/api/create", body)) as steps:
            async for _ in steps:
                pass

    async def remove(self, name: str) -> bool:
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.request("DELETE", f"{self.address}/api/delete", json={"model": name})
        except httpx.HTTPError:
            raise Unavailable("Could not connect to Ollama.") from None
        if response.status_code not in (200, 404):
            raise Unavailable(f"Ollama answered with an error (status {response.status_code}).")
        return response.status_code == 200

    async def stream_chat(self, request: Request) -> AsyncGenerator[Event]:
        try:
            async with aclosing(self._chat(request)) as events:  # closes the connection at once
                async for event in events:
                    yield event
        except httpx.TimeoutException:
            yield Failed("The model took too long to respond.", "timeout")
        except httpx.HTTPError:
            yield Failed(f"Lost the connection to Ollama at {shown(self.address)}. Is it running?",
                         "runtime_unavailable")

    async def _chat(self, request: Request) -> AsyncGenerator[Event]:
        body: dict[str, Any] = {
            "model": request.model, "messages": request.messages, "stream": True,
            "truncate": request.truncate,
            "options": {"temperature": request.temperature, "num_ctx": request.context},
        }
        if request.max_tokens:
            body["options"]["num_predict"] = request.max_tokens
        if request.think:
            body["think"] = True
        if request.tools:
            body["tools"] = request.tools
        if request.form:
            body["format"] = request.form
            # Unless told otherwise, some models think first, and may then never come to such an answer.
            body["think"] = False

        _used[self.address].add(model_names.full(request.model))
        calls: list[dict[str, Any]] = []
        done: Done | None = None
        async with httpx.AsyncClient(timeout=httpx.Timeout(300, connect=10)) as client:
            async with client.stream("POST", f"{self.address}/api/chat", json=body) as response:
                if response.status_code != 200:
                    text = (await response.aread()).decode("utf-8", "replace")
                    if too_long := _TOO_LONG.search(text):
                        raise TooLong(int(too_long[1]))
                    if "does not support multimodal" in text:
                        text = _CANNOT_SEE
                    yield Failed(text, "model_error", response.status_code)
                    return
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if chunk.get("error"):  # Ollama reports mid-stream failures this way
                        yield Failed(str(chunk["error"]), "model_error")
                        return
                    message = chunk.get("message", {})
                    # Tool calls can arrive in any chunk, also before the final one.
                    if message.get("tool_calls"):
                        _merge_tool_calls(calls, message["tool_calls"])
                    if chunk.get("done"):
                        done = Done(chunk.get("done_reason") or "stop", _usage(chunk))
                    if message.get("content") or message.get("thinking"):
                        yield Delta(message.get("content") or "", message.get("thinking") or "")
        if not done:
            yield Failed("The model stopped before finishing its reply.", "interrupted")
            return
        if calls:
            yield ToolCalls(_finalize_tool_calls(calls))
        yield done

    async def ocr(self, image_b64: str) -> str:
        body = {
            "model": config.OCR_MODEL,
            "stream": False,
            "options": {"temperature": 0, "num_ctx": manifest.context(config.OCR_MODEL),
                        "num_predict": _OCR_TOKENS},
            "messages": [{"role": "user", "content": manifest.ocr_prompt(config.OCR_MODEL),
                          "images": [image_b64]}],
        }
        _used[self.address].add(model_names.full(config.OCR_MODEL))
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(_OCR_SECONDS, connect=15)) as client:
                response = await client.post(f"{self.address}/api/chat", json=body)
            response.raise_for_status()
            answer = response.json()
            if answer.get("done_reason") == "length":  # it repeats itself, as with a script it cannot read
                log.warning("The OCR model did not come to an end, so its answer was not used")
                return ""
            return _clean_ocr(answer["message"]["content"])
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:
            raise Unavailable(f"The page could not be read ({type(e).__name__}).") from None
