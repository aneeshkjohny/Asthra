"""/api/health says the process is up; /api/ready says whether it can answer a chat."""
import os

import pytest

ALL = {"database", "ollama", "model", "data_folder"}


def ready(client):
    response = client.get("/api/ready")
    body = response.json()
    assert set(body) == {"checks"} and set(body["checks"]) == ALL  # no paths, addresses or versions
    assert response.status_code == (200 if all(body["checks"].values()) else 503)
    return {name for name, passed in body["checks"].items() if not passed}


def test_ready_when_everything_is_in_place(client):
    assert ready(client) == set()


def test_a_broken_database(client):
    from app import database

    database.execute("ALTER TABLE conversations RENAME TO gone")
    assert ready(client) == {"database"}


def test_ollama_that_does_not_answer(client, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "OLLAMA_URL", "http://127.0.0.1:1")
    assert ready(client) == {"ollama", "model"}
    assert client.get("/api/health").status_code == 200  # still running


@pytest.mark.parametrize("models", [[], [{"name": "big:cloud"}]])
def test_no_model_that_may_be_used(client, ollama, models):
    ollama.models = models
    assert ready(client) == {"model"}


@pytest.mark.skipif(hasattr(os, "geteuid") and os.geteuid() == 0, reason="root can write anywhere")
def test_a_data_folder_that_cannot_be_written(client, dirs):
    (dirs["data"] / "uploads").chmod(0o500)
    try:
        assert ready(client) == {"data_folder"}
    finally:
        (dirs["data"] / "uploads").chmod(0o700)
