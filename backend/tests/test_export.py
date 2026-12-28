import pytest
from conftest import new_chat


@pytest.mark.parametrize("title", [
    "\u0d2e\u0d32\u0d2f\u0d3e\u0d33\u0d02 notes", "Ideas \U0001F4A1", 'a"b\r\nc'])
def test_any_title_can_be_exported(client, title):
    conv = new_chat(client, title=title)
    reply = client.get(f"/api/conversations/{conv}/export?format=md")
    assert reply.status_code == 200
    assert "filename*=UTF-8''" in reply.headers["content-disposition"]
    assert "\n" not in reply.headers["content-disposition"]
