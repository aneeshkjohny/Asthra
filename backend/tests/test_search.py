import pytest

from conftest import new_chat


@pytest.mark.parametrize("query,expected", [("%", 1), ("_", 1), ("\\", 1), ("100%", 1), ("plain", 1)])
def test_wildcards_are_literal(client, query, expected):
    conv = new_chat(client)
    for text in ("plain words", "100% of a_b c\\d"):
        client.post(f"/api/conversations/{conv}/messages", json={"role": "user", "content": text})
    assert len(client.get("/api/search", params={"q": query}).json()) == expected
