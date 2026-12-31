def test_pages_and_api_send_security_headers(client):
    for path in ("/", "/api/conversations"):
        headers = client.get(path).headers
        csp = headers["content-security-policy"]
        assert "img-src 'self' data: blob:" in csp
        assert "media-src 'self' data: blob:" in csp
        assert "frame-src 'self'" in csp
        assert headers["x-content-type-options"] == "nosniff"
        assert headers["referrer-policy"] == "no-referrer"


def test_upload_keeps_its_stricter_policy(client):
    url = client.post("/api/upload", files={"file": ("a.txt", b"x", "text/plain")}).json()["url"]
    assert client.get(url).headers["content-security-policy"] == "sandbox"
