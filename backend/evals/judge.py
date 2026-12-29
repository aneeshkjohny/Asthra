"""Whether an answer passes. Only by the words in it: no model judges another here."""
import json
import pathlib
import re
import time
from typing import Any

HERE = pathlib.Path(__file__).resolve().parent
MAY_LOSE = {"hidden": 0, "absent": 0}  # cases of a kind that a change may lose; the others: one
_QUOTES = str.maketrans("’‘“”", "''\"\"")

Totals = dict[str, list[int]]  # kind -> [passed, all]


def load() -> list[dict[str, Any]]:
    return json.loads((HERE / "cases.json").read_text(encoding="utf-8"))


def kind(case: dict[str, Any]) -> str:
    return case["id"].split("-")[0]


def _plain(text: str) -> str:
    """In lower case, and with numbers written without separators: 1,234 and 1 234 become 1234."""
    text = text.casefold().translate(_QUOTES)
    return re.sub(r"(?<=\d)[, \u00a0\u202f](?=\d{3}(?!\d))", "", text)


def contains(text: str, wanted: list[list[str]]) -> bool:
    """Whether the text has at least one of each list of ways to say something."""
    plain, year = _plain(text), str(time.localtime().tm_year)
    return all(any(_plain(way.replace("{year}", year)) in plain for way in ways) for ways in wanted)


def passed(case: dict[str, Any], answer: str, tools: list[str]) -> bool:
    if not contains(answer, case["all"]) or any(contains(answer, [[bad]]) for bad in case.get("none", [])):
        return False
    return "uses" not in case or set(tools) == set(case["uses"])


def totals(results: list[dict[str, Any]]) -> Totals:
    out: Totals = {}
    for r in results:
        count = out.setdefault(kind(r), [0, 0])
        count[0] += r["passed"]
        count[1] += 1
    return out


def worse(before: Totals, now: Totals) -> list[str]:
    """The kinds that lost more cases than the rule in README.md allows."""
    return sorted(k for k, (count, _) in before.items()
                  if k in now and now[k][0] < count - MAY_LOSE.get(k, 1))


def file_name(model: str) -> str:
    return re.sub(r"[^\w.-]+", "_", model) + ".json"
