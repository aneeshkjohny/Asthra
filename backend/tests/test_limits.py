import time

import pytest


@pytest.mark.parametrize("path", ["upload", "project"])
def test_oversize_upload_is_413_and_leaves_no_file(client, dirs, monkeypatch, path):
    from app import config
    monkeypatch.setattr(config, "MAX_UPLOAD", 1024)
    url = "/api/upload"
    if path == "project":
        url = f"/api/projects/{client.post('/api/projects', json={'name': 'p'}).json()['id']}/files"
    reply = client.post(url, files={"file": ("a.txt", b"x" * 5000, "text/plain")})
    assert reply.status_code == 413
    assert [p for p in (dirs["data"] / "uploads").rglob("*") if p.is_file()] == []


@pytest.mark.parametrize("expr", ["9**9**7", "(10**3000)**3000", "1+" * 400 + "1"])
def test_calculator_refuses_huge_work_quickly(client, expr):
    from app import tools
    start = time.monotonic()
    assert tools.execute("calculator", {"expression": expr}).startswith("error")
    assert time.monotonic() - start < 1


def test_calculator_still_calculates(client):
    from app import tools
    assert tools.execute("calculator", {"expression": "(2+3)*4**2"}) == "80"
