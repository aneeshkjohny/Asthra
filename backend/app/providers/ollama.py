"""Ollama: its addresses, and the form of its requests and answers. Nothing else in the app knows them."""
import json
import re
from collections.abc import AsyncGenerator
from contextlib import aclosing
from typing import Any

import httpx

from .. import config, manifest
from ..logging_setup import log
from ..model_server import shown
from .base import Delta, Details, Done, Event, Failed, Model, Request, ToolCalls, TooLong, Unavailable, Usage

_CANNOT_SEE = ("This model cannot see pictures. That includes scanned pages that nothing could read as text. "
               "Choose a model with vision.")
_TOO_LONG = re.compile(r"request \((\d+) tokens\) exceeds the available context size")


def _is_cloud(name: str, info: dict[str, Any]) -> bool:
    tag = name.rsplit(":", 1)[-1]
    return bool(info.get("remote_host") or info.get("remote_model")
                or tag == "cloud" or tag.endswith("-cloud"))


_warned: set[str] = set()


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

    def is_cloud_model(self, name: str) -> bool:
        return _is_cloud(name, {})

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
