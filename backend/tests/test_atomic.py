import sqlite3

import pytest
from conftest import new_chat


def _block_delete(table):
    from app import database
    database.execute(f"CREATE TRIGGER boom BEFORE DELETE ON {table} BEGIN SELECT RAISE(ABORT, 'boom'); END")


def test_failed_chat_delete_keeps_its_messages(client):
    from app.models import conversation, message
    conv = new_chat(client)
    message.add(conv, "user", "keep me")
    _block_delete("conversations")
    with pytest.raises(sqlite3.IntegrityError):
        conversation.delete(conv)
    assert len(message.list_for(conv)) == 1


def test_failed_project_delete_keeps_files_and_links(client, dirs):
    from app.models import project
    pid = client.post("/api/projects", json={"name": "p"}).json()["id"]
    client.post(f"/api/projects/{pid}/files", files={"file": ("a.txt", b"x", "text/plain")})
    conv = new_chat(client, project_id=pid)
    _block_delete("projects")
    with pytest.raises(sqlite3.IntegrityError):
        project.delete(pid)
    assert len(project.file_paths(pid)) == 1
    assert client.get(f"/api/conversations/{conv}").json()["project_id"] == pid


def test_failed_regenerate_save_keeps_the_old_reply(client):
    from app import database
    from app.models import message
    conv = new_chat(client)
    message.add(conv, "user", "question")
    message.add(conv, "assistant", "old answer")
    database.execute("CREATE TRIGGER boom BEFORE INSERT ON messages BEGIN SELECT RAISE(ABORT, 'boom'); END")
    response = client.post("/api/chat/persist",
                           json={"conversation_id": conv, "content": "new answer", "replace_last": True})
    assert response.status_code == 500
    assert [m["content"] for m in message.list_for(conv)] == ["question", "old answer"]
