import pytest

CODE = "Fix this:\n\ndef f(a, b):\n    // not python\n    return a / b\n"


@pytest.fixture()
def extract(client):
    from app.models import skills
    return skills.extract_invocations


@pytest.mark.parametrize("text", [CODE, "see http://x.io/explain", "C:/tmp  a\tb\n\n  c /nope"])
def test_text_without_a_skill_is_returned_unchanged(extract, text):
    assert extract(text) == (text, [])


def test_skill_is_removed_and_layout_is_kept(extract):
    assert extract("/explain\n    x = a / b\n\n    y") == ("    x = a / b\n\n    y", ["explain"])
    assert extract("please /explain this\n  now") == ("please this\n  now", ["explain"])


def test_a_second_mention_of_the_skill_is_kept(extract):
    assert extract("/explain what does /explain do?") == ("what does /explain do?", ["explain"])


def test_hand_made_skill_names_still_work(extract, dirs):
    (dirs["skills"] / "code.review.md").write_text("Review.")
    assert extract("/code.review\n  x = 1") == ("  x = 1", ["code.review"])
