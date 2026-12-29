"""Ask a model every question in cases.json, and say how it did.

    python -m evals.run llama3.2:3b              compare with the saved result
    python -m evals.run llama3.2:3b --save       and save this one instead
    python -m evals.run llama3.2:3b --only long  one kind of case

It uses the app's own code, with an empty data folder of its own. Your chats are not touched.
"""
import argparse
import asyncio
import json
import os
import shutil
import sys
import tempfile
import time
import uuid
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING, Any

from . import documents, judge

if TYPE_CHECKING:  # the app reads its settings when it is imported, which is after main() has made them
    from app.providers.base import Provider


class _Watched:
    """Passes everything on to the model server, and keeps what the model was given."""
    def __init__(self, server: "Provider") -> None:
        self._server = server
        self.prompt = ""

    def __getattr__(self, name: str) -> Any:
        return getattr(self._server, name)

    async def stream_chat(self, request: Any) -> AsyncIterator[Any]:
        self.prompt = "\n".join(m["content"] for m in request.messages)
        async for event in self._server.stream_chat(request):
            yield event


def _store(spec: dict[str, Any], folder: str) -> dict[str, str]:
    """Make a file and put it where the app keeps its files. Gives it as an attachment."""
    stored = uuid.uuid4().hex + os.path.splitext(spec["name"])[1]
    with tempfile.TemporaryDirectory() as made:
        shutil.move(documents.make(spec, made), os.path.join(folder, stored))
    return {"id": stored, "name": spec["name"], "kind": "file"}


async def _ask(server: "Provider", model: str, case: dict[str, Any]) -> dict[str, Any]:
    from app import config
    from app.models import conversation, message, project, skills
    from app.schemas import TurnIn
    from app.services.chat import Chats

    team = None
    if "project" in case:
        team = project.create("Evaluation", system_prompt=case["project"].get("system", ""))["id"]
        for spec in case["project"]["files"]:
            file = _store(spec, project.file_dir(team))
            project.add_file(team, {"filename": file["id"], "name": file["name"]})
    chat = conversation.create("New chat", model, {"temperature": 0, "max_tokens": 400}, [], team)["id"]
    for i, text in enumerate(case.get("history", [])):
        message.add(chat, "user" if i % 2 == 0 else "assistant", text)
    files = [_store(spec, config.UPLOAD_DIR) for spec in case.get("files", [])]

    watched = _Watched(server)
    started = time.perf_counter()
    turn = await Chats(watched, conversation, message, project, skills).start(
        chat, TurnIn(content=case["ask"], attachments=files, tools=case.get("tools", False), think=False))
    events = [event async for event in turn.listen() if event]
    answer = "".join(e["text"] for e in events if e["type"] == "delta").strip()
    last = events[-1]
    if last["type"] == "error":
        answer = f"ERROR: {last['text']}"
    stats = last.get("stats", {})
    return {
        "id": case["id"],
        "passed": judge.passed(case, answer, [e["name"] for e in events if e["type"] == "tool"]),
        # False: the model cannot have known, because the app did not give it the words.
        "seen": None if judge.kind(case) in ("absent", "tool") else judge.contains(
            watched.prompt, case.get("given", case["all"])),
        "seconds": round(time.perf_counter() - started, 1),
        "prompt_tokens": stats.get("prompt_eval_count", 0),
        "reply_tokens": stats.get("eval_count", 0),
        "answer": answer[:300],
    }


async def run(server: "Provider", model: str, cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    results = []
    for case in cases:
        result = await _ask(server, model, case)
        results.append(result)
        note = "" if result["passed"] else f"  {' '.join(result['answer'].split())[:90]!r}"
        if result["seen"] is False:
            note += "  (not in what the model was given)"
        print(f"{'ok  ' if result['passed'] else 'FAIL'} {result['id']:24} {result['seconds']:6.1f}s "
              f"{result['prompt_tokens']:6} tokens{note}", flush=True)
    return results


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m evals.run", description="Ask a model every question.")
    parser.add_argument("model")
    parser.add_argument("--only", metavar="KIND", help="one kind of case, such as pdf or hidden")
    parser.add_argument("--save", action="store_true", help="save the result, to compare the next one with")
    args = parser.parse_args()
    cases = [c for c in judge.load() if args.only in (None, judge.kind(c))]
    if not cases or (args.save and args.only):
        parser.error("there is no such kind" if not cases else "only a whole run can be saved")

    with tempfile.TemporaryDirectory(prefix="asthra-evals-") as data:
        os.environ["ASTHRA_DATA_DIR"] = data
        from app import database, manifest, providers

        database.init_db()
        server = providers.current()
        installed = {info["name"]: info for info in asyncio.run(_installed(server))}
        if args.model not in installed:
            print(f"{args.model} is not installed. These are: {', '.join(installed) or 'none'}")
            return 2
        results = asyncio.run(run(server, args.model, cases))
        context = manifest.context(args.model)

    totals = judge.totals(results)
    path = judge.HERE / "results" / judge.file_name(args.model)
    before = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    print()
    for kind, (good, all_) in totals.items():
        then = f"   (saved: {before['totals'][kind][0]})" if before and kind in before["totals"] else ""
        print(f"{kind:8} {good} of {all_}{then}")
    print(f"together {sum(r['passed'] for r in results)} of {len(results)}, "
          f"in {sum(r['seconds'] for r in results):.0f} seconds")

    if args.save:
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps({
            "model": args.model, "digest": installed[args.model]["digest"], "context": context,
            "date": time.strftime("%Y-%m-%d"), "totals": totals, "cases": results,
        }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"Saved in {path}. Put the date and the result into models.json too.")
        return 0
    lost = judge.worse(before["totals"], totals) if before else []
    if lost:
        print(f"WORSE than the saved result: {', '.join(lost)}")
    return 1 if lost else 0


async def _installed(server: "Provider") -> list[dict[str, Any]]:
    import httpx

    async with httpx.AsyncClient(timeout=10) as client:
        return (await client.get(f"{server.address}/api/tags")).raise_for_status().json()["models"]


if __name__ == "__main__":
    sys.exit(main())
