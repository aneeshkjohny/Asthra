"""The reference pages list what the code has: every setting, and every address of the API."""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
REFERENCE = ROOT / "docs" / "reference"


def test_every_setting_is_described():
    described = set(re.findall(r"^\| `(\w+)` \|", (REFERENCE / "configuration.md").read_text(), re.M))
    code = (ROOT / "backend" / "app" / "config.py").read_text()
    assert described == set(re.findall(r'(?:environ\.get|_number)\("(\w+)"', code))


def _requests(pairs):
    """Without the names of what can vary in a path."""
    return {(method.upper(), re.sub(r"\{\w+\}", "{}", path)) for method, path in pairs}


def test_every_address_of_the_api_is_described(client):
    rows = re.findall(r"^\| ((?:`?[A-Z]+`? )+)(/api/[^`?]*)", (REFERENCE / "api.md").read_text(), re.M)
    described = _requests((method, path) for methods, path in rows
                          for method in re.findall("[A-Z]+", methods))
    there = _requests((method, path) for path, methods in client.app.openapi()["paths"].items()
                      for method in methods if path.startswith("/api/"))
    for method in ("GET", "POST", "DELETE"):  # one address in the code, for two kinds of models
        there.remove((method, "/api/models/{}"))
        there |= {(method, "/api/models/pictures"), (method, "/api/models/speech")}
    assert described == there
