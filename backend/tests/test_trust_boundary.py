import pytest
from conftest import new_chat


@pytest.mark.parametrize("headers", [
    {"origin": "https://evil.example"},
    {"origin": "null"},                      # sandboxed iframe
    {"origin": "http://localhost:3000"},     # another local app
    {"host": "attacker.example"},            # DNS rebinding
    {"sec-fetch-site": "cross-site"},
    {"sec-fetch-site": "same-site"},
])
def test_foreign_requests_are_refused(client, headers):
    assert client.get("/api/conversations", headers=headers).status_code == 403


def test_foreign_post_changes_nothing(client):
    new_chat(client)
    client.post("/api/conversations", headers={"origin": "https://evil.example"},
                json={"title": "x", "model": "m1"})
    assert len(client.get("/api/conversations").json()) == 1


@pytest.mark.parametrize("headers", [
    {},
    {"origin": "http://localhost:8787", "sec-fetch-site": "same-origin"},
    {"sec-fetch-site": "none"},
    {"host": "127.0.0.1:8787", "origin": "http://127.0.0.1:8787"},
    {"host": "[::1]:8787"},
])
def test_own_requests_are_allowed(client, headers):
    assert client.get("/api/conversations", headers=headers).status_code == 200


def test_no_cors_headers(client):
    reply = client.options("/api/conversations", headers={
        "origin": "https://evil.example", "access-control-request-method": "DELETE"})
    assert "access-control-allow-origin" not in reply.headers


def test_refuses_non_loopback_bind(client, monkeypatch, no_real_server):
    from app import config, main
    monkeypatch.setattr(config, "HOST", "0.0.0.0")  # noqa: S104 - the test checks that this is refused
    with pytest.raises(SystemExit):
        main.run()
    assert no_real_server == []
