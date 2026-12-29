"""Times are sent with their zone, also for rows saved before the zone was stored."""
import json

from conftest import new_chat


def times(value):
    """Every created_at and updated_at in an API answer."""
    if isinstance(value, dict):
        for key, inner in value.items():
            yield from [inner] if key in ("created_at", "updated_at") else times(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from times(inner)


def test_every_time_says_utc_and_messages_keep_their_order(client):
    from app import database

    project = client.post("/api/projects", json={"name": "P"}).json()["id"]
    client.post(f"/api/projects/{project}/files", files={"file": ("n.txt", b"n", "text/plain")})
    chat = new_chat(client, project_id=project)
    for text in ("zebra one", "zebra two"):
        client.post(f"/api/conversations/{chat}/messages", json={"role": "user", "content": text})
    for table in ("conversations", "projects", "project_files", "messages"):  # as older versions saved them
        columns = ["created_at"] + (["updated_at"] if table in ("conversations", "projects") else [])
        changes = ", ".join(f"{c}=substr({c}, 1, 26)" for c in columns)
        assert database.execute(f"UPDATE {table} SET {changes}")  # noqa: S608 - fixed names
    added = client.post(f"/api/conversations/{chat}/messages",
                        json={"role": "user", "content": "zebra three"})

    answers = [client.get(path).json() for path in (
        "/api/conversations", f"/api/conversations/{chat}", "/api/projects", f"/api/projects/{project}",
        f"/api/projects/{project}/files", "/api/search?q=zebra")] + [added.json()]
    for answer in answers:
        found = list(times(answer))
        assert found and all(t.endswith("+00:00") and t.count("+") == 1 for t in found), json.dumps(answer)
    assert [m["content"] for m in answers[1]["messages"]] == ["zebra one", "zebra two", "zebra three"]
    assert [r["snippet"] for r in answers[5]] == ["zebra three", "zebra two", "zebra one"]


def test_stored_rows_are_not_rewritten(client):
    from app import database

    chat = new_chat(client)
    old = "2024-01-02T03:04:05.678901"
    database.execute("UPDATE conversations SET created_at=?, updated_at=? WHERE id=?", (old, old, chat))
    assert client.get(f"/api/conversations/{chat}").json()["created_at"] == f"{old}+00:00"
    assert database.get_one("SELECT created_at FROM conversations")[0] == old
