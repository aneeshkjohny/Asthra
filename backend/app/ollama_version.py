"""Point out an Ollama with known security flaws. It is never refused."""
import re

import httpx

from . import database as db
from . import model_server
from .logging_setup import log

# The newest release that fixed a known flaw: CVE-2026-103663, writing files outside the model folder.
MINIMUM = "0.35.0"
_warned: set[str] = set()


def _order(version: str) -> tuple[int, int, int, int] | None:
    match = re.match(r"\s*v?(\d+)\.(\d+)\.(\d+)(-)?", version)
    if not match:
        return None
    major, minor, patch, candidate = match.groups()
    return int(major), int(minor), int(patch), 0 if candidate else 1  # 1.0.0-rc1 comes before 1.0.0


def is_older(version: str | None, minimum: str = MINIMUM) -> bool:
    """True when `version` is known to be older than `minimum`; an unreadable one is not."""
    this, floor = _order(version or ""), _order(minimum)
    return this is not None and floor is not None and this < floor


async def status() -> dict:
    """The version Ollama reports and whether it is too old. Warns once for each old one."""
    version = None
    try:
        async with httpx.AsyncClient(timeout=2) as client:
            response = await client.get(f"{model_server.url()}/api/version")
            response.raise_for_status()
            version = str(response.json().get("version") or "") or None
    except (httpx.HTTPError, db.Error, ValueError, AttributeError):
        pass  # not reachable or not Ollama: listing the models reports that
    outdated = is_older(version)
    if outdated and version not in _warned:
        _warned.add(str(version))
        log.warning("Ollama %s is out of date and has known security flaws. Update it to %s or newer.",
                    version, MINIMUM)
    return {"version": version, "outdated": outdated, "minimum": MINIMUM}
