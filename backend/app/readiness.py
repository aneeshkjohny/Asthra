"""Whether a chat could be answered right now. Says only which part is not ready."""
import tempfile

import httpx

from . import config, model_server
from . import database as db
from .controllers.chat import usable_models


def _database() -> bool:
    try:
        db.get_one("SELECT count(*) FROM conversations")
        return True
    except db.Error:
        return False


def _models() -> list | None:
    """The models that may be used, or None if Ollama does not answer."""
    try:
        response = httpx.get(f"{model_server.url()}/api/tags", timeout=3)
        response.raise_for_status()
        return usable_models(response.json().get("models", []))
    except (httpx.HTTPError, db.Error, ValueError, AttributeError, KeyError):
        return None


def _writable(folder: str) -> bool:
    try:
        with tempfile.TemporaryFile(dir=folder):
            return True
    except OSError:
        return False


def check() -> dict[str, bool]:
    models = _models()
    return {
        "database": _database(),
        "ollama": models is not None,
        "model": bool(models),
        "data_folder": _writable(config.DATA_DIR) and _writable(config.UPLOAD_DIR),
    }
