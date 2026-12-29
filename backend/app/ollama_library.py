"""What the Ollama library says about a model. Asked only when somebody enters its name."""
from typing import Any

import httpx

from . import manifest
from .providers.base import Unavailable

ADDRESS = "https://registry.ollama.ai"


async def about(name: str) -> dict[str, Any]:
    """Its size and what it can do, as far as that is known: Ollama can try even if this cannot be asked."""
    path, _, tag = name.partition(":")
    base = f"{ADDRESS}/v2/{path if '/' in path else f'library/{path}'}"
    known = manifest.find(name)
    found: dict[str, Any] = {"name": name, "size": 0, "parameter_size": "",
                             "capabilities": known.abilities() if known else [],
                             "tests": known.tests if known else ""}
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            answer = await client.get(f"{base}/manifests/{tag or 'latest'}")
            if answer.status_code == 404:
                raise Unavailable("The Ollama library has no model of this name.")
            model = answer.json()
            layers = {layer["mediaType"].rsplit(".", 1)[-1]: layer for layer in model["layers"]}
            size = sum(int(layer["size"]) for layer in model["layers"])
            config = (await client.get(f"{base}/blobs/{model['config']['digest']}")).json()
            if not known and "parser" not in config:  # else that is part of Ollama
                template = (await client.get(f"{base}/blobs/{layers['template']['digest']}")).text
                found["capabilities"] = ["completion", *(["vision"] if "projector" in layers else []),
                                         *(["tools"] if ".Tools" in template else []),
                                         *(["thinking"] if ".Think" in template else [])]
            found |= {"size": size, "parameter_size": str(config.get("model_type") or "")}
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return found
