import pytest
from conftest import add_history, new_chat


def search(client, query):
    return client.get("/api/search", params={"q": query}).json()


@pytest.mark.parametrize("query,expected", [("%", 1), ("_", 1), ("\\", 1), ("100%", 1), ("plain", 1)])
def test_wildcards_are_literal(client, query, expected):
    add_history(new_chat(client), "plain words", "100% of a_b c\\d")
    assert len(search(client, query)) == expected


@pytest.mark.parametrize("query", [
    "lantern", "ANTER", "shelf lantern", "ÄRGER", "ärg", 'say "yes"', "la", "B4", "B4 lantern", "വിളക്ക്",
    "NOT shelf", "提灯", "lantern " * 1500, "la " * 1500])
def test_what_is_found(client, query):
    chat, text = new_chat(client), 'The Lantern is on shelf B4. Not "say "yes"". Viel Ärger. വിളക്ക് 提灯は棚に'
    add_history(chat, text, "Something else")
    [found] = search(client, query)
    assert found["conversation_id"] == chat and found["role"] == "user" and found["snippet"]


@pytest.mark.parametrize("query", ["lantern missing", "lanterns", "xq", "", "  "])
def test_what_is_not_found(client, query):
    add_history(new_chat(client), "The lantern is on the shelf.")
    assert search(client, query) == []


def test_the_newest_come_first_and_titles_count(client):
    old, titled = new_chat(client), new_chat(client, title="About the lantern")
    add_history(old, "lantern one", "lantern two")
    add_history(titled, "No match here")
    found = [r["snippet"] for r in search(client, "lantern")]
    assert found == ["No match here", "lantern two", "lantern one"]


def test_the_part_around_the_match_is_shown(client):
    add_history(new_chat(client), "start " * 100 + "the green lantern " + "end " * 100)
    [found] = search(client, "lantern green")
    assert "green lantern" in found["snippet"] and len(found["snippet"]) < 200


def test_deleted_messages_are_not_found(client):
    chat = new_chat(client)
    [first, _, third] = add_history(chat, "one lantern", "two lanterns", "three lanterns")
    client.delete(f"/api/conversations/{chat}/messages/{third}")
    assert len(search(client, "lantern")) == 2
    add_history(chat, "a fresh message")  # it may get the number of the one that is gone
    assert [r["snippet"] for r in search(client, "fresh")] == ["a fresh message"]
    client.delete(f"/api/conversations/{chat}")
    assert search(client, "lantern") == []


def test_rewriting_the_database_changes_nothing(client):
    """VACUUM can give the rows of a table other numbers."""
    from app import database

    chat = new_chat(client)
    ids = add_history(chat, "one", "two lanterns", "three", "four lanterns")
    database.execute("DELETE FROM messages WHERE id=?", (ids[0],))
    database.compact()
    assert [r["snippet"] for r in search(client, "lantern")] == ["four lanterns", "two lanterns"]
