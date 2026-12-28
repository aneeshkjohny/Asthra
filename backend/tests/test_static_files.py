import pytest

SECRET = "TOP-SECRET-CANARY"  # noqa: S105 - a marker the tests look for, not a credential


@pytest.fixture()
def secret(dirs):
    path = dirs["root"] / "secret.txt"  # one level above dist/
    path.write_text(SECRET)
    return path


@pytest.mark.parametrize("template", [
    "/{abs}",                # //abs/path
    "/%2e%2e/secret.txt",    # encoded ..
    "/..%2fsecret.txt",      # encoded slash
    "/assets/%2e%2e/%2e%2e/secret.txt",
])
def test_cannot_read_outside_dist(client, secret, template):
    url = "http://localhost:8787" + template.format(abs=str(secret))
    assert SECRET not in client.get(url).text


def test_nul_byte_is_not_a_server_error(client):
    assert client.get("/a%00b").status_code == 200


def test_real_files_and_spa_routes_still_work(client, dirs):
    (dirs["dist"] / "robots.txt").write_text("hello robots")
    assert client.get("/robots.txt").text == "hello robots"
    assert "Asthra" in client.get("/some/deep/link").text
