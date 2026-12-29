"""Optional: chats and test runs not used for a set number of days are removed at startup."""
from . import database as db
from . import timestamps
from .logging_setup import log, where
from .models import conversation, run


def remove_older_than(days: int) -> None:
    limit = timestamps.days_ago(days)
    old = conversation.not_updated_since(limit)
    if old:
        log.warning("Removing %d chat(s) not updated for %d days", len(old), days)
        conversation.delete_many(old)
    runs = run.delete_not_used_since(limit)
    if runs:
        log.warning("Removed %d test run(s) not used for %d days", runs, days)
    if old or runs:
        try:
            db.compact()
        except db.Error as e:  # a full disk, or a backup reading it: no reason not to start
            log.warning("The database was not compacted, so removed text may remain in it: %s", where(e))
