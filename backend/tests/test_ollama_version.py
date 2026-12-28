"""An Ollama with known flaws is pointed out, without stopping the app."""
import logging

import pytest


@pytest.mark.parametrize("version, old", [
    ("0.35.0", False),
    ("0.35.1", False),
    ("v0.40.2", False),
    ("0.34.9", True),
    ("0.9.9", True),
    ("0.35.0-rc1", True),  # a release candidate comes before its release
    ("1.0.0-rc1", False),
    ("", False),           # no version: nothing is known
    (None, False),
    ("main-1234abc", False),
])
def test_which_versions_are_old(client, version, old):
    from app import ollama_version

    assert ollama_version.is_older(version) is old


def test_health_says_when_ollama_is_old(client, ollama, caplog):
    ollama.version = "0.9.9"
    caplog.set_level(logging.WARNING)
    for _ in range(2):
        health = client.get("/api/health").json()
    assert health["status"] == "ok"
    assert health["ollama"] == {"version": "0.9.9", "outdated": True, "minimum": "0.35.0"}
    warnings = [r.getMessage() for r in caplog.records if "out of date" in r.getMessage()]
    assert len(warnings) == 1 and "0.9.9" in warnings[0]  # said once, not at every check


@pytest.mark.parametrize("version, shown", [("0.40.0", "0.40.0"), (None, None)])
def test_health_is_quiet_otherwise(client, ollama, version, shown):
    ollama.version = version
    health = client.get("/api/health").json()
    assert health["ollama"] == {"version": shown, "outdated": False, "minimum": "0.35.0"}


def test_health_still_answers_when_ollama_is_down(client, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "OLLAMA_URL", "http://127.0.0.1:1")
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["ollama"]["version"] is None


def test_an_old_ollama_is_logged_at_startup(ollama, request, caplog):
    ollama.version = "0.1.0"
    caplog.set_level(logging.WARNING)
    request.getfixturevalue("client")  # starts the app
    assert any("Ollama 0.1.0 is out of date" in r.getMessage() for r in caplog.records)
