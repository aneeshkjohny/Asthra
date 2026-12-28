"""Who is using the data folder: servers share it, a restore needs it to itself."""
import os
from contextlib import contextmanager

from . import config

try:
    import fcntl
except ImportError:  # Windows: a restore still looks for a running server on the port
    fcntl = None  # type: ignore[assignment]


class DataInUse(RuntimeError):
    pass


@contextmanager
def hold(alone: bool = False):
    """Hold the data folder for the block. `alone` fails while anyone else holds it."""
    if fcntl is None:
        yield
        return
    with open(os.path.join(config.DATA_DIR, "asthra.lock"), "a") as f:
        try:
            fcntl.flock(f, (fcntl.LOCK_EX if alone else fcntl.LOCK_SH) | fcntl.LOCK_NB)
        except BlockingIOError:
            raise DataInUse("Asthra is running. Stop it first." if alone else
                            "The data is being restored. Start Asthra when that has finished.") from None
        yield
