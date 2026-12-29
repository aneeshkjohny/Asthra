"""Scanned pages. fixtures/ocr/ has what the model really answered for the pages in evals/pages/."""
import asyncio
import pathlib

import pytest

from evals import judge

ANSWERS = pathlib.Path(__file__).parent / "fixtures" / "ocr"
FORM = ["Library Card Application", "Full name: Mira Testwell", "Card number: LC-58213",
        "Date of birth: 14 / 07 / 1991", "Street: 12 Example Lane", "City: Sampleford",
        "Membership: □ Child ☒ Adult □ Senior", "Pick-up branch: Riverside",
        "Signed on 2 June. The card is valid for 24 months."]


def clean(text):
    from app.providers.ollama import _clean_ocr
    return _clean_ocr(text)


def answer(page):
    return (ANSWERS / f"{page}.txt").read_text(encoding="utf-8")


@pytest.mark.parametrize("page", ["table", "form", "columns", "photo"])
def test_real_answers_are_kept(client, page):
    [case] = [c for c in judge.load() if c["id"] == f"scan-{page}"]
    assert clean(answer(page)) == answer(page).strip()
    assert judge.contains(answer(page), case["all"])


def test_real_markers_are_removed(client):
    """Unlimited-OCR, which the app used before, puts the place of each part in front of it."""
    assert "text [60, 181, 332, 217]Full name" in answer("form-with-markers")
    assert clean(answer("form-with-markers")).splitlines() == FORM
    assert [line for line in clean(answer("form")).splitlines() if line] == FORM


def test_markers_are_removed(client):
    raw = "title [10, 20, 30, 40]\nAnnual Report\ntext[[1, 2, 3, 4]] Body line"
    assert clean(raw) == "Annual Report\nBody line"


def test_real_content_is_kept(client):
    raw = "Vector v = [1, 2, 3, 4] per the table [5, 6, 7, 8]"
    assert clean(raw) == raw


def ocr(url):
    from app.providers.ollama import Ollama
    return asyncio.run(Ollama(url).ocr("cGljdHVyZQ=="))


def test_the_model_is_asked_in_its_own_words(client, ollama):
    ollama.ocr_text = "Hello"
    assert ocr(ollama.url) == "Hello"
    request = ollama.requests[-1]
    assert request["model"] == "glm-ocr:latest"
    assert [m["content"] for m in request["messages"]] == ["Text Recognition:"]


def test_an_answer_without_end_is_not_text(client, ollama):
    """In a script that it does not know, a model can repeat itself for ever."""
    ollama.ocr_text, ollama.ocr_done = answer("endless"), "length"
    assert ocr(ollama.url) == ""
    assert 1000 < ollama.requests[-1]["options"]["num_predict"] < 8192
