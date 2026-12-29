"""Keep the data folder readable by its owner only. Windows has no such modes, and is left alone."""
import os
import stat
from collections.abc import Iterator

from . import config
from .logging_setup import log


def _data() -> Iterator[tuple[str, int]]:
    """Each folder and file of the app's data, with the mode it should have."""
    yield config.DATA_DIR, 0o700
    database = os.path.basename(config.DB_PATH)
    files = [os.path.join(config.DATA_DIR, name) for name in os.listdir(config.DATA_DIR)
             if name.startswith(database)]  # not the rest: by default this folder also holds the code
    for folder, _, names in os.walk(config.UPLOAD_DIR):
        yield folder, 0o700
        files += [os.path.join(folder, name) for name in names]
    for path in files:
        if not os.path.islink(path):  # it could lead to a file that is not the app's
            yield path, 0o600


def protect() -> None:
    if os.name == "nt":
        return
    refused = 0
    for path, mode in _data():
        try:
            if stat.S_IMODE(os.stat(path).st_mode) != mode:
                os.chmod(path, mode)
        except OSError:
            refused += 1
    if refused:
        log.warning("Could not make %d data file(s) or folder(s) private to you: "
                    "other accounts on this computer may be able to read them.", refused)


def for_new_files() -> None:
    """Files and folders this process makes from now on are private too."""
    os.umask(0o077)
