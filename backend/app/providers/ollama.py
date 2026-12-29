"""Ollama: its addresses, and the form of its requests and answers. Nothing else in the app knows them."""
from typing import Any

import httpx

from .. import config
from .base import Model, Unavailable


def _is_cloud(name: str, info: dict[str, Any]) -> bool:
    tag = name.rsplit(":", 1)[-1]
    return bool(info.get("remote_host") or info.get("remote_model")
                or tag == "cloud" or tag.endswith("-cloud"))


def _model(info: dict[str, Any]) -> Model:
    details = info.get("details") or {}
    return Model(
        name=info["name"],
        size=info.get("size", 0),
        family=details.get("family", ""),
        parameter_size=details.get("parameter_size", ""),
        quantization=details.get("quantization_level", ""),
        capabilities=info.get("capabilities") or [],
    )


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

    def is_cloud_model(self, name: str) -> bool:
        return _is_cloud(name, {})
