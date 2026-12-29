"""Times are UTC and say so. Rows saved before the zone was stored are UTC as well."""
from datetime import UTC, datetime, timedelta


def now() -> str:
    return datetime.now(UTC).isoformat()


def days_ago(days: int) -> str:
    return (datetime.now(UTC) - timedelta(days=days)).isoformat()


def with_zone(stored: str) -> str:
    """A stored time as the API sends it. Without a zone, readers would take it as local time."""
    return stored if stored.endswith("+00:00") else f"{stored}+00:00"
