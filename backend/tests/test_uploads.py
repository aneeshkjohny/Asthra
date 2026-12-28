import pytest


def _upload(client, name, mime, data=b"<script>alert(1)</script>"):
    return client.post("/api/upload", files={"file": (name, data, mime)}).json()


@pytest.mark.parametrize("name,mime", [
    ("x.html", "text/html"), ("x.svg", "image/svg+xml"), ("x.xml", "text/xml"), ("x", "text/html"),
])
def test_active_content_is_downloaded_not_displayed(client, name, mime):
    reply = client.get(_upload(client, name, mime)["url"])
    assert reply.headers["content-type"] == "application/octet-stream"
    assert reply.headers["content-disposition"].startswith("attachment")
    assert reply.headers["x-content-type-options"] == "nosniff"
    assert reply.headers["content-security-policy"] == "sandbox"


def test_images_still_display(client):
    reply = client.get(_upload(client, "p.png", "image/png", b"\x89PNG\r\n")["url"])
    assert reply.headers["content-type"] == "image/png"
    assert "content-disposition" not in reply.headers


def test_project_file_download_is_safe(client):
    pid = client.post("/api/projects", json={"name": "p"}).json()["id"]
    row = client.post(f"/api/projects/{pid}/files",
                      files={"file": ("x.html", b"<b>", "text/html")}).json()
    reply = client.get(row["url"])
    assert reply.headers["content-disposition"].startswith("attachment")
    assert reply.headers["x-content-type-options"] == "nosniff"


def test_directory_name_is_404_not_500(client):
    assert client.get("/api/uploads/projects").status_code == 404
