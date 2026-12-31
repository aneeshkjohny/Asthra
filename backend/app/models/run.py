"""Test runs of the playground: an input, and what one or more models made of it."""
import json
import uuid
from collections.abc import Iterator
from typing import Any

from .. import database as db
from .. import timestamps
from ..timestamps import with_zone
from . import upload

LATEST = 50


def add(task: str, title: str, given: dict[str, Any], settings: dict[str, Any]) -> str:
    run_id = uuid.uuid4().hex
    db.execute("INSERT INTO runs (id, task, title, input, settings, created_at) VALUES (?,?,?,?,?,?)",
               (run_id, task, title, json.dumps(given), json.dumps(settings), timestamps.now()))
    return run_id


def add_result(run_id: str, model: str, content: str, stats: dict[str, Any]) -> None:
    """LookupError if the run is gone."""
    with db.transaction() as t:
        if not t.execute("SELECT 1 FROM runs WHERE id=?", (run_id,)).fetchone():
            raise LookupError("Run not found")
        t.execute("INSERT INTO run_results (id, run_id, model, content, stats, created_at)"
                  " VALUES (?,?,?,?,?,?)",
                  (uuid.uuid4().hex, run_id, model, content, json.dumps(stats), timestamps.now()))


def latest() -> list[dict[str, Any]]:
    """The newest runs without their input and results, for a list."""
    newest = "FROM runs ORDER BY created_at DESC, rowid DESC LIMIT ?"
    rows = db.get_all(f"SELECT id, task, title, created_at {newest}", (LATEST,))  # noqa: S608 - fixed text
    models: dict[str, list[str]] = {r["id"]: [] for r in rows}
    for r in db.get_all("SELECT run_id, model FROM run_results"  # noqa: S608 - fixed text
                        f" WHERE run_id IN (SELECT id {newest}) ORDER BY created_at, rowid", (LATEST,)):
        if r["model"] not in models.setdefault(r["run_id"], []):
            models[r["run_id"]].append(r["model"])
    return [{"id": r["id"], "task": r["task"], "title": r["title"], "models": models[r["id"]],
             "created_at": with_zone(r["created_at"])} for r in rows]


def times() -> list[dict[str, Any]]:
    """How long the latest videos took, the newest first."""
    rows = db.get_all("SELECT model, settings, stats FROM run_results JOIN runs ON runs.id = run_id"
                      " WHERE task = 'film' ORDER BY run_results.created_at DESC, run_results.rowid DESC"
                      " LIMIT ?", (LATEST,))
    return [{"model": r["model"], "seconds": json.loads(r["settings"])["film"]["seconds"],
             "steps": stats["steps"], "duration_s": stats["duration_s"]}
            for r in rows if (stats := json.loads(r["stats"]))]


def get(run_id: str) -> dict[str, Any] | None:
    run = db.get_one("SELECT * FROM runs WHERE id=?", (run_id,))
    if not run:
        return None
    rows = db.get_all("SELECT * FROM run_results WHERE run_id=? ORDER BY created_at, rowid", (run_id,))
    results = [{"id": r["id"], "model": r["model"], "content": r["content"], "stats": json.loads(r["stats"]),
                "created_at": with_zone(r["created_at"])} for r in rows]
    return {
        "id": run["id"], "task": run["task"], "title": run["title"],
        "input": json.loads(run["input"]), "settings": json.loads(run["settings"]),
        "created_at": with_zone(run["created_at"]), "results": results,
    }


def each() -> Iterator[dict[str, Any]]:
    """Every run with its results, one at a time: together they can be large."""
    for row in db.get_all("SELECT id FROM runs ORDER BY created_at, rowid"):
        if run := get(row["id"]):
            yield run


def delete(run_id: str) -> bool:
    return _delete("id=?", (run_id,)) > 0


def delete_not_used_since(time: str) -> int:
    """Remove the runs that no model was given since then, and say how many."""
    return _delete("created_at < ? AND id NOT IN (SELECT run_id FROM run_results WHERE created_at >= ?)",
                   (time, time))


def _delete(which: str, params: tuple) -> int:
    pictures = upload.of_runs(which, params)
    deleted = db.execute(f"DELETE FROM runs WHERE {which}", params)  # noqa: S608 - callers pass fixed text
    upload.remove_unused(pictures)
    return deleted
