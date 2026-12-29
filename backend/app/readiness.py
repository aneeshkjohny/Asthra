"""Whether a chat could be answered right now. Says only which part is not ready."""
import tempfile

from fastapi.concurrency import run_in_threadpool

from . import config, providers
from . import database as db
from .providers.base import Unavailable


def _database() -> bool:
    try:
        db.get_one("SELECT count(*) FROM conversations")
        return True
    except db.Error:
        return False


async def _models() -> list | None:
    """The models that may be used, or None if Ollama does not answer."""
    try:
        return await providers.current().list_models(timeout=3)
    except (Unavailable, db.Error):
        return None


def _writable(folder: str) -> bool:
    try:
        with tempfile.TemporaryFile(dir=folder):
            return True
    except OSError:
        return False


def _data_folder() -> bool:
    return _writable(config.DATA_DIR) and _writable(config.UPLOAD_DIR)


async def check() -> dict[str, bool]:
    models = await _models()
    return {
        "database": await run_in_threadpool(_database),
        "ollama": models is not None,
        "model": bool(models),
        "data_folder": await run_in_threadpool(_data_folder),
    }
