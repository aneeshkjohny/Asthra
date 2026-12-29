import pytest


def test_health_is_json_when_the_ui_is_built(client):
    health = client.get("/api/health").json()
    assert (health["status"], health["frontend_built"]) == ("ok", True)


def test_unknown_api_path_is_404_json(client):
    reply = client.get("/api/nope")
    assert reply.status_code == 404
    assert reply.json() == {"detail": "Not found"}


@pytest.mark.parametrize("path", ["/docs", "/docs/oauth2-redirect", "/redoc"])
def test_there_are_no_pages_about_the_api(client, path):
    """FastAPI adds them unless told not to, and they load scripts from the internet."""
    assert client.get(path).text == client.get("/").text  # the app, as for every unknown address
