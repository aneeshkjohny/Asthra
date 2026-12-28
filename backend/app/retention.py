"""Optional: chats not updated for a set number of days are removed at startup."""
from datetime import UTC, datetime, timedelta

from . import database as db
from .logging_setup import log, where
from .models import conversation


def remove_older_than(days: int) -> None:
    # Stored times are UTC, written without a zone.
    cutoff = (datetime.now(UTC) - timedelta(days=days)).replace(tzinfo=None).isoformat()
    old = conversation.not_updated_since(cutoff)
    if old:
        log.warning("Removing %d chat(s) not updated for %d days", len(old), days)
        conversation.delete_many(old)
        try:
            db.compact()
        except db.Error as e:  # a full disk, or a backup reading it: no reason not to start
            log.warning("The database was not compacted, so removed text may remain in it: %s", where(e))
