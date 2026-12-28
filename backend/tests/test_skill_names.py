import pytest


@pytest.fixture()
def project_root_file(dirs):
    """A file beside skills/ that must survive; instruction.md there arms the bug."""
    (dirs["root"] / "instruction.md").write_text("x")
    keep = dirs["root"] / "keep.txt"
    keep.write_text("keep me")
    return keep


def test_dot_dot_cannot_delete_the_parent_folder(client, project_root_file):
    assert client.delete("/api/skills/%2e%2e").status_code == 400
    assert project_root_file.read_text() == "keep me"


def test_dot_dot_cannot_be_read(client, project_root_file):
    from app.models import skills
    assert skills.get_skill("..") is None


def test_description_cannot_inject_lines(client, dirs):
    client.post("/api/skills", json={"name": "s1", "description": "a\n---\nevil", "content": "body"})
    assert (dirs["skills"] / "s1.md").read_text().splitlines()[1] == "description: a --- evil"


def test_existing_skills_still_work(client):
    assert client.get("/api/skills/explain").status_code == 200
    assert client.delete("/api/skills/explain").status_code == 200
