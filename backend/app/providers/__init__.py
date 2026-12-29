"""The model server, behind one interface (base.py). ollama.py is the only module that speaks to Ollama."""
from .. import model_server
from .base import Provider
from .ollama import Ollama


def current() -> Provider:
    """The chosen server. Ask once per reply, so that a reply stays on the server it started on."""
    return Ollama(model_server.url())
