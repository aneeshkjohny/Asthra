"""The evaluation: its cases, its judge and its runner. No model is needed here."""
import asyncio
import json
import os
import re
import subprocess
import sys

import pytest
from conftest import forget_app

from evals import documents, judge

CASES = judge.load()
KINDS = {"pdf", "sheet", "scan", "absent", "hidden", "tool", "recall", "long"}


def files_of(case):
    return case.get("files") or case.get("project", {}).get("files") or []


def test_the_cases_are_complete():
    assert 30 <= len(CASES) <= 50 and len({c["id"] for c in CASES}) == len(CASES)
    assert {judge.kind(c) for c in CASES} == KINDS
    for c in CASES:
        assert set(c) <= {"id", "ask", "all", "none", "given", "files", "project", "history", "tools",
                          "uses"}, c["id"]
        assert c["ask"] and c["all"] and all(c["all"]), c["id"]


FILE_CASES = [c for c in CASES if judge.kind(c) in ("pdf", "long")]


@pytest.mark.parametrize("case", FILE_CASES, ids=lambda c: c["id"])
def test_the_answer_is_in_the_file(case, tmp_path):
    from app import extractors

    text = ""
    for spec in files_of(case):
        path = documents.make(spec, str(tmp_path))
        text += "\n".join(extractors.read(path, spec["name"], extractors.Limits(chars=10**7, scans=0)).pages)
    assert judge.contains(text, case.get("given", case["all"]))


@pytest.mark.parametrize("answer, good", [
    ("The product is 1,909,432.", True), ("1 909 432", True), ("It is 1909432", True),
    ("About 1.9 million", False), ("", False)])
def test_numbers_can_be_written_in_several_ways(answer, good):
    assert judge.passed({"all": [["1909432"]]}, answer, []) is good


def test_the_judge():
    case = {"all": [["river"], ["3 km", "three"]], "none": ["ridge route is shorter"]}
    assert judge.passed(case, "The River route, by THREE kilometres.", [])
    assert not judge.passed(case, "The river route.", [])
    assert not judge.passed(case, "The ridge route is shorter than the river, by 3 km.", [])
    assert judge.passed({"all": [["42"]], "uses": ["calculator"]}, "42", ["calculator", "calculator"])
    assert not judge.passed({"all": [["42"]], "uses": ["calculator"]}, "42", [])
    assert not judge.passed({"all": [["salut"]], "uses": []}, "Salut", ["now"])  # it was not needed
    assert judge.passed({"all": [["don't"]]}, "I don’t know", [])


def test_a_kind_may_not_become_worse():
    before = {"pdf": [6, 7], "hidden": [5, 6], "tool": [3, 5]}
    assert judge.worse(before, {"pdf": [5, 7], "hidden": [5, 6], "tool": [4, 5]}) == []  # one can be chance
    assert judge.worse(before, {"pdf": [4, 7], "hidden": [4, 6], "tool": [3, 5]}) == ["hidden", "pdf"]
    assert judge.worse(before, {"pdf": [7, 7]}) == []  # the others were not run


def test_a_run_with_a_stand_in_for_the_model(dirs, tmp_path):
    forget_app()
    from app import config, database
    from app.providers.base import Delta, Details, Done, Usage
    from evals import run

    class Model:
        address = "http://fake"

        async def details(self, model):
            return Details(8192, ["completion", "tools"])

        async def stream_chat(self, request):
            asked = request.messages[-1]["content"]
            yield Delta("It is 170 euros, paid back within 30 days." if "deposit" in asked else "Rex")
            yield Done("stop", Usage(total_ns=2_000_000_000, prompt_tokens=50, reply_tokens=9))

        def is_cloud_model(self, name):
            return False

    database.init_db()
    chosen = [c for c in CASES if c["id"] in ("pdf-deposit", "recall-name", "hidden-project")]
    results = asyncio.run(run.run(Model(), "m1", chosen))
    assert [(r["id"], r["passed"], r["seen"]) for r in results] == [
        ("pdf-deposit", True, True), ("hidden-project", False, True), ("recall-name", False, True)]
    assert results[0]["prompt_tokens"] == 50 and results[0]["reply_tokens"] == 9
    assert config.DATA_DIR.startswith(str(tmp_path))
    assert judge.totals(results) == {"pdf": [1, 1], "hidden": [0, 1], "recall": [0, 1]}


@pytest.mark.parametrize("model, code, says", [
    ("m1", 0, "recall   0 of 4"), ("other", 2, "other is not installed. These are: m1")])
def test_the_command(ollama, model, code, says):
    result = subprocess.run([sys.executable, "-m", "evals.run", model, "--only", "recall"],  # noqa: S603
                            cwd=judge.HERE.parent, env={**os.environ, "OLLAMA_URL": ollama.url},
                            capture_output=True, text=True)
    assert result.returncode == code and says in result.stdout, result.stderr


def test_saved_results_belong_to_listed_models_and_these_cases():
    manifest = json.loads((judge.HERE.parent / "models.json").read_text())
    evaluated = {m["name"]: m for m in manifest["models"] if m["evaluated"]}
    saved = {}
    for path in (judge.HERE / "results").glob("*.json"):
        saved[path.name] = json.loads(path.read_text())
    for name, result in saved.items():
        assert name == judge.file_name(result["model"])
        assert {r["id"] for r in result["cases"]} == {c["id"] for c in CASES}
        assert result["totals"] == judge.totals(result["cases"])
        assert re.fullmatch(r"\d{4}-\d\d-\d\d", result["date"])
        assert evaluated[result["model"]]["evaluated"] == result["date"]
        assert evaluated[result["model"]]["digest"] == result["digest"]
