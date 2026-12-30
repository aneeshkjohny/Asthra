"""Old uploads that no chat refers to are listed, and removed only when asked."""
import os
import subprocess
import sys
import time

from conftest import new_chat

SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cleanup.py")


def run(*arguments):
    """backend/cleanup.py, as a person would run it."""
    return subprocess.run([sys.executable, SCRIPT, *arguments],  # noqa: S603 - our own script
                          capture_output=True, text=True, timeout=60)


def upload(client, dirs, name, hours_old=48):
    attachment = client.post("/api/upload", files={"file": (name, b"12345", "text/plain")}).json()
    path = dirs["data"] / "uploads" / attachment["id"]
    age(path, hours_old)
    return attachment, path


def age(path, hours):
    then = time.time() - hours * 3600
    os.utime(path, (then, then))


def test_only_old_files_that_nothing_refers_to(client, ollama, dirs):
    from app import database

    chat = new_chat(client)
    sent, sent_path = upload(client, dirs, "sent.txt")
    client.post(f"/api/conversations/{chat}/messages",
                json={"role": "user", "content": "see file", "attachments": [sent]})
    _, legacy_path = upload(client, dirs, "legacy.txt")
    database.execute("INSERT INTO messages (id, conversation_id, role, content, images, created_at)"
                     " VALUES ('old', ?, 'user', '', ?, '2025')", (chat, f'["{legacy_path.name}"]'))
    ollama.models[0]["capabilities"].append("vision")
    tested, tested_path = upload(client, dirs, "tested.png")
    client.post("/api/playground/runs", json={"task": "picture", "model": "m1", "text": "What is this?",
                                              "picture": tested["id"]})
    _, fresh_path = upload(client, dirs, "fresh.txt", hours_old=1)
    _, orphan_path = upload(client, dirs, "orphan.txt")
    project = client.post("/api/projects", json={"name": "p"}).json()["id"]
    client.post(f"/api/projects/{project}/files", files={"file": ("kept.txt", b"x", "text/plain")})
    [project_file] = (dirs["data"] / "uploads" / "projects" / project).iterdir()
    age(project_file, 48)

    result = run()
    assert result.returncode == 0, result.stderr
    assert str(orphan_path) in result.stdout and "1 file(s), 5 bytes" in result.stdout
    in_use = (sent_path, legacy_path, tested_path, fresh_path, project_file)
    for kept in in_use:
        assert kept.name not in result.stdout
    assert orphan_path.exists()  # listing removes nothing

    result = run("--delete")
    assert result.returncode == 0, result.stderr
    assert not orphan_path.exists()
    assert all(path.exists() for path in in_use)


def test_without_the_database_nothing_is_called_unused(dirs):
    (dirs["data"] / "uploads").mkdir(parents=True)
    stray = dirs["data"] / "uploads" / "stray.txt"
    stray.write_text("x")
    age(stray, 48)
    result = run("--delete")
    assert result.returncode == 1 and "no database" in result.stderr.lower()
    assert stray.exists()


def test_an_unknown_argument_removes_nothing(client, dirs):
    _, path = upload(client, dirs, "orphan.txt")
    result = run("--delet")
    assert result.returncode == 2 and path.exists()
