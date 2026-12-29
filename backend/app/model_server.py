"""Which model server Asthra uses: the address saved in the app, or else OLLAMA_URL.

Every chat and attached document is sent there. Asthra itself still listens on this computer only.
"""
import asyncio
from urllib.parse import urlsplit, urlunsplit

import httpx

from . import config
from .models import app_settings
from .security import LOOPBACK_HOSTS

SETTING = "model_server"  # start.sh reads it too


def saved() -> str | None:
    return app_settings.get(SETTING)


def url() -> str:
    """Fails if the saved address cannot be read: a chat must not go to another server than the chosen one."""
    return saved() or config.OLLAMA_URL.rstrip("/")


def host(address: str) -> str:
    try:
        return urlsplit(address).hostname or ""
    except ValueError:
        return ""


def on_this_computer(address: str) -> bool:
    return host(address) in LOOPBACK_HOSTS


def shown(address: str) -> str:
    """The address without a user name and password, which OLLAMA_URL can hold."""
    try:
        parts = urlsplit(address)
    except ValueError:
        return "the address in OLLAMA_URL"
    return urlunsplit(parts._replace(netloc=parts.netloc.rpartition("@")[2]))


def cleaned(address: str) -> str:
    """The address in the form it is saved, or a ValueError that says what is wrong with it."""
    address = address.strip()
    if not address.lower().startswith(("http://", "https://")):
        raise ValueError("The address must start with http:// or https://.")
    if any(c.isspace() or not c.isprintable() for c in address):
        raise ValueError("The address must not contain spaces.")
    try:
        parts = urlsplit(address)
        parts.port  # noqa: B018 - raises for a port that cannot be
        httpx.URL(address)
    except (ValueError, httpx.InvalidURL):
        raise ValueError("That is not a valid address.") from None
    if not parts.hostname:
        raise ValueError("The address has no host name.")
    if "@" in parts.netloc:
        raise ValueError("The address must not contain a user name or password.")
    if any(c in address for c in "?#\\"):
        raise ValueError("The address must not contain ?, # or a backslash.")
    return address.rstrip("/")


async def test(address: str) -> dict:
    """Whether Ollama answers there. Says nothing about what else might have answered."""
    def failed(why: str) -> dict:
        return {"ok": False, "error": why}

    answers = []
    try:
        async with asyncio.timeout(5), httpx.AsyncClient(timeout=None) as client:  # noqa: S113 - 5 s in all
            for path in ("/api/version", "/api/tags"):
                response = await client.get(address + path)  # redirects are not followed
                if response.is_redirect:
                    return failed("It answered with a redirect. Enter the address it leads to.")
                if response.status_code != 200:
                    return failed(f"It answered with an error (status {response.status_code}).")
                answers.append(response.json())
        version, models = answers[0].get("version"), answers[1]["models"]
        if not isinstance(models, list):
            raise TypeError
    except TimeoutError:
        return failed("It did not answer within 5 seconds.")
    except httpx.HTTPError:
        return failed("Could not connect to it. Is it running, and does it accept other computers?")
    except (ValueError, KeyError, TypeError, AttributeError):
        return failed("Something answered, but it is not Ollama.")
    return {"ok": True, "version": version if isinstance(version, str) else None, "models": len(models)}
