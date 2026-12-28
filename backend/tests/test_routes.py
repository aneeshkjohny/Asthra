def test_health_is_json_when_the_ui_is_built(client):
    health = client.get("/api/health").json()
    assert (health["status"], health["frontend_built"]) == ("ok", True)


def test_unknown_api_path_is_404_json(client):
    reply = client.get("/api/nope")
    assert reply.status_code == 404
    assert reply.json() == {"detail": "Not found"}
