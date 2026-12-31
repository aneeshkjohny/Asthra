"""models.json: what the app knows about the models it suggests or relies on."""
import json
import logging
import pathlib
import re

BACKEND = pathlib.Path(__file__).resolve().parent.parent
MANIFEST = json.loads((BACKEND / "models.json").read_text())
SMALL = MANIFEST["models"][0]


def test_every_entry_is_complete():
    names = [m["name"] for m in MANIFEST["models"]]
    assert MANIFEST["version"] == 1 and len(set(names)) == len(names)
    for m in MANIFEST["models"]:
        assert set(m) - {"ocr_prompt", "tests"} == {
            "name", "digest", "context", "capabilities", "licence", "evaluated", "suggested"}
        assert ("ocr_prompt" in m) == ("ocr" in m["capabilities"])
        assert re.fullmatch(r"[0-9a-f]{64}", m["digest"])
        assert ":" in m["name"]  # with its tag, as Ollama lists it
        assert m["context"] >= 4096 and m["licence"]
        assert set(m["capabilities"]) <= {"chat", "vision", "tools", "thinking", "ocr"}
    assert sum("ocr" in m["capabilities"] for m in MANIFEST["models"]) == 1
    sizes = [m["suggested"]["download_gb"] for m in MANIFEST["models"] if m["suggested"]]
    assert sizes == sorted(sizes)  # the launcher's default is the first, and the smallest


def test_the_results_shown_are_those_of_the_evaluation():
    shown = {m["name"]: m["tests"] for m in MANIFEST["models"] if "tests" in m}
    results = [json.loads(file.read_text()) for file in (BACKEND / "evals" / "results").glob("*.json")]
    passed = {r["model"]: [case["passed"] for case in r["cases"]] for r in results}
    assert shown == {model: f"{sum(cases)} of {len(cases)}" for model, cases in passed.items()}


def test_the_user_guide_gives_the_same_licences():
    guide = (BACKEND.parent / "docs" / "user-guide" / "models.md").read_text()
    for m in MANIFEST["models"]:
        shown = re.sub(r"^hf\.co/[^/]+/|:latest$|:Q4_K_M$", "", m["name"])
        row = next(line for line in guide.splitlines() if line.startswith("| [`" + shown))
        assert row.endswith(f"| {m['licence']} |"), row


def test_a_model_that_is_not_the_listed_build_is_pointed_out(client, ollama, caplog):
    caplog.set_level(logging.WARNING)
    ollama.models = [{"name": SMALL["name"], "digest": "f" * 64}, {"name": "gemma4:12b"},
                     {"name": "mine:1b", "digest": "e" * 64}]
    for _ in range(2):
        changed = {m["name"]: m["changed"] for m in client.get("/api/models").json()}
    assert changed == {SMALL["name"]: True, "gemma4:12b": False, "mine:1b": False}
    said = [r.getMessage() for r in caplog.records if SMALL["name"] in r.getMessage()]
    assert len(said) == 1  # once, not every time the models are listed


def test_the_listed_build_is_not(client, ollama):
    ollama.models = [{"name": SMALL["name"], "digest": SMALL["digest"]}]
    assert client.get("/api/models").json()[0]["changed"] is False


def test_what_is_used_for_models_that_are_not_listed(client):
    from app import manifest

    assert manifest.context(SMALL["name"]) == SMALL["context"]
    assert manifest.context("mine:1b") == MANIFEST["default_context"]
    assert manifest.find("qwen3.8") == manifest.find("qwen3.8:latest") is not None  # as Ollama does


def test_models_that_only_read_pages_say_so(client, ollama, monkeypatch):
    from app import config

    monkeypatch.setattr(config, "OCR_MODEL", "my-reader:1b")
    names = ["glm-ocr:latest", "hf.co/someone/Unlimited-OCR-GGUF:Q4_K_M", "my-reader:1b",
             "llama3.2:3b", "democracy:7b"]
    ollama.models = [{"name": name, "capabilities": ["completion"]} for name in names]
    listed = client.get("/api/models").json()
    assert [m["name"] for m in listed if "ocr" in m["capabilities"]] == names[:3]
    assert all("completion" in m["capabilities"] for m in listed)
