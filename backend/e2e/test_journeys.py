"""The main things a person does, in a real browser."""
import array
import io
import math
import re
import struct
import wave
import zlib
from itertools import pairwise
from urllib.parse import unquote

import drawing_program
import onnx_files
import pytest
import whisper_files
from conftest import FRONTEND, free_port
from PIL import Image
from playwright.sync_api import expect


def model_button(page):
    return page.locator(".model-btn")


def ask(page, text):
    expect(model_button(page)).to_have_text("m1")  # the models have loaded
    page.get_by_label("Message").fill(text)
    page.get_by_label("Message").press("Enter")


def send(page, text):
    """Ask something and wait until the reply has been saved."""
    ask(page, text)
    expect(page.get_by_role("button", name="Regenerate")).to_be_visible()


def test_a_message_and_its_reply_are_still_there_after_a_reload(open_app):
    page = open_app()
    send(page, "hello there")
    expect(page.locator(".msg.assistant")).to_contain_text("Echo: hello there")
    expect(page.get_by_text("can be wrong")).to_be_visible()
    page.reload()
    expect(page.locator(".msg.user")).to_contain_text("hello there")
    expect(page.locator(".msg.assistant")).to_contain_text("Echo: hello there")


def test_a_page_in_a_reply_waits_to_be_opened_and_cannot_reach_the_network(open_app, outside):
    page = open_app()
    send(page, "make me a page")
    expect(page.locator(".artifact-action")).to_be_visible()
    expect(page.locator("iframe.artifact-frame")).to_have_count(0)

    page.locator(".artifact-action").click()
    preview = page.frame_locator("iframe.artifact-frame")
    expect(preview.get_by_text("Made by the model")).to_be_visible()
    expect(preview.locator("#done")).to_have_text("tried")  # its script ran and tried
    preview.get_by_role("button", name="Go").click()  # tries to move to another website
    expect(preview.get_by_text("Made by the model")).to_have_count(0)
    assert outside == []


def test_a_remote_picture_is_not_loaded(open_app, outside):
    page = open_app()
    send(page, "show me a picture")
    link = page.get_by_role("link", name="External image (not loaded): https://tracker.example/cat.png")
    expect(link).to_be_visible()
    expect(page.locator(".msg.assistant img")).to_have_count(0)
    assert outside == []


def test_a_reply_says_which_parts_of_a_long_file_were_read(open_app, tmp_path):
    lines = [f"{i}. Nothing of note on this day." for i in range(3000)]
    lines[2000] += " The lantern is on shelf B4."
    file = tmp_path / "diary.txt"
    file.write_text("\n".join(lines), encoding="utf-8")
    page = open_app()
    page.locator("input[type=file]").set_input_files(file)
    expect(page.get_by_text("diary.txt")).to_be_visible()
    send(page, "Where is the lantern?")
    note = page.locator(".msg.assistant .msg-sources")
    expect(note).to_contain_text("Only parts of long files were read: diary.txt (")
    said = note.inner_text()
    page.reload()
    expect(note).to_have_text(said)


def test_stop_keeps_what_was_already_written(open_app):
    page = open_app()
    ask(page, "tell it slowly")
    expect(page.locator(".msg.assistant")).to_contain_text("The first words")
    page.get_by_title("Stop generating").click()
    expect(page.get_by_role("button", name="Regenerate")).to_be_visible()
    page.reload()
    expect(page.locator(".msg.assistant")).to_contain_text("The first words")
    expect(page.locator(".msg.assistant")).to_contain_text("(Stopped.)")


def test_a_reply_is_kept_when_the_page_is_closed(open_app):
    page = open_app()
    ask(page, "tell it slowly")
    expect(page.locator(".msg.assistant")).to_contain_text("The first words")
    page.reload()
    expect(page.locator(".msg.user")).to_contain_text("tell it slowly")
    page.reload()  # by now it has been saved
    expect(page.locator(".msg.assistant")).to_contain_text("The first words")
    expect(page.locator(".msg.assistant")).to_contain_text("(Reply interrupted.)")


def test_another_chat_can_be_opened_while_a_reply_is_written(open_app):
    page = open_app()
    send(page, "first chat")
    page.get_by_role("button", name="New chat").first.click()
    ask(page, "tell it slowly")
    expect(page.locator(".msg.assistant")).to_contain_text("The first words")
    page.locator(".conv-item", has_text="first chat").click()
    expect(page.locator(".msg")).to_have_count(2)
    expect(page.locator(".msg.assistant")).to_contain_text("Echo: first chat")
    send(page, "and go on")
    expect(page.locator(".msg")).to_have_count(4)
    page.locator(".conv-item", has_text="tell it slowly").click()
    expect(page.locator(".msg")).to_have_count(2)
    expect(page.locator(".msg.assistant")).to_contain_text("(Stopped.)")


def test_the_last_question_can_be_changed_and_answered_again(open_app):
    page = open_app()
    send(page, "helo")
    page.get_by_role("button", name="Edit").click()
    expect(page.get_by_label("Message")).to_have_value("helo")
    send(page, "hello")
    expect(page.locator(".msg.user .user-content")).to_have_text(["hello"])
    page.get_by_role("button", name="Regenerate").click()
    expect(page.locator(".msg.assistant")).to_have_count(1)
    expect(page.get_by_role("button", name="Regenerate")).to_be_visible()
    page.reload()
    expect(page.locator(".msg.user .user-content")).to_have_text(["hello"])
    expect(page.locator(".msg.assistant")).to_have_count(1)


def test_deleting_a_chat_asks_first(open_app):
    page = open_app()
    send(page, "keep or delete")
    page.get_by_role("button", name="More").click()
    page.get_by_role("button", name="Delete chat").click()
    page.get_by_role("button", name="Cancel").click()
    expect(page.locator(".conv-item")).to_have_count(1)
    page.get_by_role("button", name="Delete chat").click()
    page.get_by_role("button", name="Delete", exact=True).click()
    expect(page.locator(".conv-item")).to_have_count(0)


def test_a_banner_says_when_ollama_is_down(open_app):
    page = open_app(ollama_url=f"http://127.0.0.1:{free_port()}")
    expect(page.get_by_role("alert")).to_contain_text("Can't reach Ollama")


def test_a_banner_points_out_an_old_ollama(open_app, ollama):
    ollama.version = "0.9.9"
    page = open_app()
    banner = page.locator(".runtime-banner")
    expect(banner).to_contain_text("Ollama 0.9.9 has known security flaws. Update it to 0.35.0 or newer.")
    banner.get_by_role("button", name="Dismiss").click()
    expect(banner).to_have_count(0)


def test_on_a_narrow_window_the_sidebar_opens_and_closes(open_app):
    page = open_app(viewport={"width": 600, "height": 800})
    sidebar = page.locator(".sidebar")
    expect(sidebar).to_be_hidden()
    page.get_by_role("button", name="Toggle sidebar").click()
    expect(sidebar).to_be_visible()
    page.locator(".sidebar-backdrop").click(position={"x": 560, "y": 400})
    expect(sidebar).to_be_hidden()


def test_a_chat_can_be_opened_with_the_keyboard_alone(open_app):
    page = open_app()
    send(page, "first chat")
    page.keyboard.press("Control+k")
    send(page, "second chat")
    page.reload()
    expect(page.locator(".msg.user")).to_contain_text("second chat")
    for _ in range(60):
        page.keyboard.press("Tab")
        if page.evaluate("document.activeElement.textContent") == "first chat":
            break
    page.keyboard.press("Enter")
    expect(page.locator(".msg.user")).to_contain_text("first chat")


def test_everything_can_be_exported_and_then_deleted(open_app):
    page = open_app()
    send(page, "remember me")
    page.get_by_role("button", name="Settings", exact=True).click()
    page.get_by_role("button", name="Data", exact=True).click()
    about = page.get_by_role("region", name="About your data")
    expect(about).to_contain_text("asthra.db")
    expect(about).to_contain_text("only to Ollama on this computer")
    with page.expect_download() as download:
        page.get_by_role("link", name="Export everything").click()
    assert download.value.suggested_filename.startswith("asthra-export-")

    delete = page.get_by_role("button", name="Delete everything")
    confirm = page.get_by_label("Delete everything: type DELETE to confirm")
    confirm.fill("delete")
    expect(delete).to_be_disabled()
    confirm.fill("DELETE")
    delete.click()
    expect(page.get_by_role("dialog")).to_be_hidden()  # the page starts again, empty
    expect(page.get_by_text("remember me")).to_have_count(0)


def test_models_on_another_computer(open_app, another_computer):
    page = open_app()
    expect(model_button(page)).to_have_text("m1")
    page.get_by_role("button", name="Settings", exact=True).click()
    page.get_by_role("button", name="Models", exact=True).click()
    page.locator("summary", has_text="Model Server").click()
    page.get_by_label("Address of Ollama").fill(another_computer.url + "/")
    page.get_by_role("button", name="Test connection").click()
    expect(page.get_by_text("Connected: Ollama 0.41.0, 1 model.")).to_be_visible()

    page.get_by_role("button", name="Save").click()  # asks first
    question = page.get_by_role("alert")
    expect(question).to_contain_text("Your chats and attached documents will be sent to 127.0.0.2.")
    expect(question).to_contain_text("not encrypted")
    page.get_by_role("button", name="Cancel").click()
    expect(page.get_by_text("Models on")).to_have_count(0)
    page.get_by_role("button", name="Save").click()
    page.get_by_role("button", name="Use 127.0.0.2").click()
    expect(page.get_by_text("Models on 127.0.0.2")).to_be_visible()
    expect(model_button(page)).to_have_text("m2")
    assert serious_findings(page) == [], "model server settings"
    page.keyboard.press("Escape")
    page.get_by_label("Message").fill("over there")
    page.get_by_label("Message").press("Enter")
    expect(page.locator(".msg.assistant")).to_contain_text("Echo: over there")

    another_computer.stop()  # the address can still be changed when nothing answers there
    page.reload()
    expect(page.get_by_text("Can't reach Ollama on 127.0.0.2")).to_be_visible()
    page.get_by_role("button", name="Model server…").click()
    page.get_by_role("button", name="Use default").click()
    expect(page.get_by_text("Models on")).to_have_count(0)
    expect(page.get_by_text("Can't reach Ollama")).to_have_count(0)


def test_a_chat_has_settings_of_its_own(open_app, ollama):
    def settings():
        page.get_by_role("button", name="Settings for This Chat").click()
        return page.get_by_role("dialog", name="Settings for This Chat")

    def options(question):
        ask(page, question)
        expect(page.locator(".msg.assistant").last).to_contain_text(f"Echo: {question}")
        expect(page.get_by_role("button", name="Regenerate")).to_be_visible()
        return ollama.asked[-1]["options"]

    page = open_app()
    assert "num_predict" not in options("one")
    dialog = settings()
    expect(dialog.get_by_label("Reply Length Limit")).to_have_value("")  # there is none, so none is shown
    dialog.get_by_label("Instructions").fill("Answer like a pirate.")
    dialog.get_by_role("button", name="Save").click()
    changed = options("two")
    assert ollama.asked[-1]["messages"][0] == {"role": "system", "content": "Answer like a pirate."}
    assert "num_predict" not in changed, "saving one setting has set another one"

    settings().get_by_label("Reply Length Limit").fill("50")
    page.get_by_role("slider", name="Creativity").fill("0.2")
    page.get_by_role("button", name="Save").click()
    changed = options("three")
    assert (changed["num_predict"], changed["temperature"]) == (50, 0.2)

    page.get_by_role("button", name="New Chat").first.click()
    expect(settings().get_by_label("Instructions")).to_have_value("")
    page.keyboard.press("Escape")
    page.reload()  # opens the chat again
    dialog = settings()
    expect(dialog.get_by_label("Instructions")).to_have_value("Answer like a pirate.")
    dialog.get_by_role("button", name="Use Defaults").click()
    dialog.get_by_role("button", name="Save").click()
    changed = options("four")
    assert ("num_predict" in changed, changed["temperature"]) == (False, 0.7)
    assert ollama.asked[-1]["messages"][0]["role"] == "user"


def test_the_settings_of_the_app_are_not_those_of_a_chat(open_app):
    page = open_app()
    page.get_by_role("button", name="Settings", exact=True).click()
    dialog = page.get_by_role("dialog", name="Settings", exact=True)
    tabs = dialog.locator(".modal-tabs button")
    expect(tabs).to_have_text(["Appearance", "Models", "Skills", "Data"])
    for i in range(tabs.count()):
        tabs.nth(i).click()
        expect(dialog.get_by_role("heading", level=2)).to_have_text("Settings")
        expect(dialog.get_by_label("Instructions")).to_have_count(0)


def test_the_settings_have_the_shape_of_the_window_and_are_a_third_smaller(open_app, ollama):
    ollama.models = [f"model-{n}" for n in range(30)]  # more than fits
    page = open_app()
    page.get_by_role("button", name="Settings", exact=True).click()
    dialog = page.get_by_role("dialog", name="Settings", exact=True)
    shape = "e => [e.offsetLeft, e.offsetTop, e.offsetWidth, e.offsetHeight]"  # not its opening animation
    for tab in ("Appearance", "Models", "Skills", "Data"):
        dialog.get_by_role("button", name=tab, exact=True).click()
        for width, height in ((1280, 800), (1800, 1000)):
            page.set_viewport_size({"width": width, "height": height})
            is_shape = dialog.evaluate(shape)
            wanted = [width / 6, height / 6, width * 2 / 3, height * 2 / 3]
            assert all(abs(a - b) <= 1 for a, b in zip(is_shape, wanted, strict=True)), f"{tab}: {is_shape}"
    dialog.get_by_role("button", name="Models", exact=True).click()
    dialog.locator("summary", has_text="Model Server").click()
    dialog.get_by_role("button", name="Test Connection").scroll_into_view_if_needed()
    expect(dialog.get_by_role("button", name="Close")).to_be_in_viewport(ratio=1)  # only the content moves
    dialog.get_by_role("button", name="Skills", exact=True).click()
    assert dialog.locator(".modal-body").evaluate("e => e.scrollTop") == 0
    page.set_viewport_size({"width": 390, "height": 700})
    left, top, width, height = dialog.evaluate(shape)
    assert left >= 8 and top >= 8 and width >= 350 and height >= 650  # a third less would be too small


def test_models_are_listed_in_two_columns(open_app, ollama):
    ollama.models = [f"model-{n}" for n in range(5)]
    page = open_app()
    tab = models_tab(page, ollama)
    rows = tab.get_by_role("region", name="Installed Models").locator(".model-row")
    expect(rows).to_have_count(5)
    for width, columns in ((1280, 2), (1920, 2), (390, 1)):
        page.set_viewport_size({"width": width, "height": 800})
        assert len(set(rows.evaluate_all("rows => rows.map(row => row.offsetLeft)"))) == columns, width


def test_the_buttons_at_the_top_fit_on_a_phone(open_app, ollama):
    ollama.models = ["a-model-with-quite-a-long-name:12b"]
    page = open_app(viewport={"width": 390, "height": 700})
    expect(model_button(page)).to_have_text(ollama.models[0])
    page.get_by_label("Message").fill("hello")
    page.get_by_label("Message").press("Enter")
    expect(page.get_by_role("button", name="Export Conversation")).to_be_visible()
    for width in (390, 320):
        page.set_viewport_size({"width": width, "height": 700})
        boxes = [b.bounding_box() for b in page.locator(".topbar button").all() if b.is_visible()]
        assert len(boxes) == 6
        edges = sorted((b["x"], b["x"] + b["width"]) for b in boxes)
        assert edges[-1][1] <= width, f"cut off at {width}"
        assert all(a[1] <= b[0] for a, b in pairwise(edges)), f"on top of each other at {width}"


def test_a_chat_remembers_whether_the_model_thinks_first(open_app, ollama):
    ollama.capabilities = ["completion", "thinking"]
    page = open_app()
    send(page, "hello")
    thinking = page.get_by_role("button", name="Thinking", exact=True)
    expect(thinking).to_have_attribute("aria-pressed", "false")
    with page.expect_response(lambda r: r.request.method == "PATCH"):
        thinking.click()
    page.reload()
    expect(thinking).to_have_attribute("aria-pressed", "true")


def models_tab(page, ollama):
    """By the way that somebody without a suitable model finds: from the list of models."""
    expect(model_button(page)).to_have_text(ollama.models[0])
    model_button(page).click()
    page.get_by_role("menuitem", name="Add Models…").click()
    return page.get_by_role("dialog", name="Settings", exact=True)


def test_a_model_is_found_and_downloaded(open_app, ollama):
    name = "hf.co/someone/Coder-GGUF:Q4_K_M"
    model = {"id": "someone/Coder-GGUF", "downloads": 1587066, "likes": 1256, "restricted": False,
             "capabilities": ["completion", "tools"], "parameters": 7_000_000_000, "context": 262144}
    found = {"named": None, "repo": None, "models": [model]}
    repo = {**model, "licence": "mit", "split": 0, "scores_of": "maker/Coder", "scores": [
        {"name": "MMLU-Pro", "about": "knowledge", "value": 80.5, "source": "https://example.org"}],
        "versions": [
        {"name": name, "label": "Q4_K_M", "size": 4 * 1024 ** 3, "balanced": True},
        {"name": name + "x", "label": "Q8_0", "size": 80 * 1024 ** 3, "balanced": False}]}
    page = open_app()
    page.route("**/api/models/device", lambda route: route.fulfill(json={
        "here": True, "memory": 16 * 1024 ** 3, "shared": False,
        "cards": [{"name": "Some Card", "memory": 8 * 1024 ** 3}]}))
    page.route("**/api/models/find?*", lambda route: route.fulfill(  # in place of Hugging Face
        json={**found, "models": [], "repo": repo} if "hf.co" in route.request.url else found))
    tab = models_tab(page, ollama)
    tab.get_by_label("Find a Model").fill("coder")
    tab.get_by_label("Find a Model").press("Enter")
    row = tab.get_by_role("button", name="someone/Coder-GGUF")
    expect(row).to_contain_text("7.0B · Chat, tools")
    expect(row).to_contain_text("Runs Well Here")
    row.click()
    tab.get_by_text("Other Versions (1)").click()
    expect(tab.get_by_text("Too Large")).to_be_visible()
    expect(tab.get_by_text("Some Card (8.0 GB), 16 GB of memory")).to_be_visible()
    expect(tab.get_by_role("listitem").filter(has_text="MMLU-Pro")).to_contain_text("80.5%")
    assert serious_findings(page) == [], "a model that was found"
    tab.get_by_role("button", name="Back to the Results").click()
    tab.get_by_role("button", name="someone/Coder-GGUF").click()
    tab.get_by_role("button", name="Download Q4_K_M").click()
    coming = tab.get_by_role("region", name="On Their Way")
    expect(coming).to_contain_text("1.0 GB of 4.0 GB")
    assert serious_findings(page) == [], "a download"

    page.reload()  # it goes on without the page
    expect(model_button(page)).to_have_text("m1")
    ollama.arrive.set()
    expect(page.get_by_text(f"{name} is ready.")).to_be_visible()
    model_button(page).click()
    expect(page.get_by_role("menuitemradio", name=name)).to_be_visible()


def test_a_program_is_downloaded_only_when_asked_and_can_be_removed(open_app, ollama):
    """The answers stand for those of the server: it would ask GitHub."""
    program = {"name": "stable-diffusion.cpp", "does": "Makes pictures", "maker": "leejet", "licence": "MIT",
               "page": "https://github.com/leejet/stable-diffusion.cpp", "version": "v2",
               "size": 40 * 1024 ** 2, "unpacked": 100 * 1024 ** 2, "installed": "", "own": "", "lacking": ""}
    job = {"id": "1", "name": program["name"], "state": "running", "done": 1024 ** 2, "total": 40 * 1024 ** 2,
           "left": None, "error": ""}
    jobs, asked = [], []

    def change(route):
        asked.append(route.request.method)
        jobs[:] = [job] if route.request.method == "POST" else []
        program["installed"] = ""
        route.fulfill(json={})

    def dropped(route):
        jobs.clear()
        route.fulfill(json={"ok": True})
    page = open_app()
    page.route("**/api/programs", lambda route: route.fulfill(json=[program]))
    page.route("**/api/programs/*", change)
    page.route("**/api/models/downloads", lambda route: route.fulfill(json=jobs))
    page.route("**/api/models/downloads/*", dropped)
    tab = models_tab(page, ollama)
    part = tab.get_by_role("region", name="Programs")
    expect(part).to_contain_text("By leejet · MIT licence · 40 MB to download, 100 MB on the disk")
    assert serious_findings(page) == [], "a program"
    assert asked == []
    part.get_by_role("button", name="Download stable-diffusion.cpp").click()
    expect(part).to_contain_text("On Its Way")
    expect(tab.get_by_role("region", name="On Their Way")).to_contain_text("1.0 MB of 40 MB")

    program["installed"] = "v1"  # an older one, so that there is also an update
    jobs[:] = [job | {"state": "done"}]
    expect(page.get_by_text("stable-diffusion.cpp is ready.")).to_be_visible()
    expect(part).to_contain_text("Installed: v1")
    expect(part.get_by_role("button", name="Update stable-diffusion.cpp")).to_be_visible()
    part.get_by_role("button", name="Remove stable-diffusion.cpp").click()
    part.get_by_role("button", name="Keep").click()
    part.get_by_role("button", name="Remove stable-diffusion.cpp").click()
    part.get_by_role("button", name="Remove", exact=True).click()
    expect(part.get_by_role("button", name="Download stable-diffusion.cpp")).to_be_visible()
    assert asked == ["POST", "DELETE"]

    program["lacking"] = "This Linux is too old for it."
    page.reload()
    part = models_tab(page, ollama).get_by_role("region", name="Programs")
    expect(part).to_contain_text("This Linux is too old for it.")
    expect(part.get_by_role("button")).to_have_count(0)


def test_a_model_for_pictures_is_found_and_downloaded_with_all_its_files(open_app, ollama):
    """The answers stand for those of the server: it would ask Hugging Face."""
    gb, name = 1024 ** 3, "hf.co/painter/Fox-GGUF:fox-Q4_K_M.gguf"
    about = {"id": "painter/Fox-GGUF", "downloads": 1200, "likes": 3, "restricted": False, "parameters": 0,
             "context": 0, "capabilities": ["pictures"]}
    needs = {"kind": "Z-Image", "known": ["Z-Image", "Some Other"], "besides": 2 * gb, "room": gb}
    repo = about | {"licence": "mit", "scores": [], "scores_of": "", "split": 0, "pictures": needs}
    repo["versions"] = [
        {"name": name, "label": "Q4_K_M", "size": 4 * gb, "balanced": True},
        {"name": "hf.co/painter/Fox-GGUF:fox.gguf", "label": "fox", "size": 90 * gb, "balanced": False}]
    model = {"name": name, "kind": "Z-Image", "makes": "pictures", "licence": "mit", "memory": 5 * gb,
             "size": 6 * gb, "missing": 6 * gb, "removable": 0, "installed": False}
    job = {"id": "1", "name": name, "state": "running", "done": gb, "total": 6 * gb, "left": None,
           "error": ""}
    jobs, asked, there = [], [], {"models": [], "lacking": ""}

    def models(route):
        if route.request.method != "GET":
            asked.append((route.request.method, unquote(route.request.url.split("=")[-1])))
            jobs[:] = [job] if route.request.method == "POST" else []
            there["models"] = [model] if route.request.method == "POST" else []
        route.fulfill(json=there)
    page = open_app()
    page.route("**/api/models/device*", lambda route: route.fulfill(json={
        "here": True, "memory": 32 * gb, "shared": False,
        "cards": [{"name": "Some Card", "memory": 8 * gb}]}))
    page.route("**/api/models/find?*", lambda route: route.fulfill(json={
        "named": None, "repo": repo if "hf.co" in route.request.url else None,
        "models": [] if "hf.co" in route.request.url else [about]}))
    page.route("**/api/models/pictures*", models)
    page.route("**/api/models/downloads", lambda route: route.fulfill(json=jobs))
    page.route("**/api/models/downloads/*",
               lambda route: (jobs.clear(), route.fulfill(json={"ok": True})))
    tab = models_tab(page, ollama)
    add, there_now = (tab.get_by_role("region", name=part) for part in ("Add a Model", "Installed Models"))

    def look():
        add.get_by_label("Find a Model").fill("fox")
        add.get_by_role("button", name="Search", exact=True).click()
        add.get_by_role("button", name=re.compile("Fox-GGUF.*Makes pictures")).click()
    look()
    expect(add).to_contain_text("KindZ-Image")
    row = add.locator(".model-row").first
    expect(row).to_contain_text("Runs Well Here")
    expect(row).to_contain_text(
        "4.0 GB and 2.0 GB for other files that it needs · needs about 5.0 GB of graphics memory")
    add.get_by_text("Other Versions (1)").click()
    expect(add.locator(".model-row").last).to_contain_text("Too Large")
    assert serious_findings(page) == [], "a model for pictures"
    assert asked == []

    row.get_by_role("button", name="Download Q4_K_M").click()
    here = there_now.locator(".model-row", has_text=name)
    expect(here).to_contain_text("On Its Way")
    model.update(missing=5 * gb, removable=gb)
    tab.get_by_role("button", name=f"Cancel {name}").click()
    expect(here).to_contain_text("5.0 GB to download, 1.0 GB are already there · Makes pictures · Z-Image")
    here.get_by_role("button", name=f"Continue {name}").click()
    expect(here).to_contain_text("On Its Way")
    model.update(missing=0, removable=6 * gb, installed=True)
    jobs[:] = [job | {"state": "done"}]
    expect(page.get_by_text(f"{name} is ready.")).to_be_visible()
    expect(row).to_contain_text("Installed")
    assert serious_findings(page) == [], "an installed model for pictures"
    here.get_by_role("button", name=f"Remove {name}").click()
    here.get_by_role("button", name="Remove", exact=True).click()
    expect(here).to_have_count(0)
    assert asked == [("POST", name)] * 2 + [("DELETE", name)]

    needs["kind"] = ""
    look()
    expect(add).to_contain_text("Asthra does not know this kind of model yet. For pictures and video it can "
                                "use Z-Image, Some Other, from any publisher.")
    expect(add.get_by_role("button", name=re.compile("^Download "))).to_have_count(0)
    needs["kind"], there["lacking"] = "Z-Image", "This Linux is too old for it."
    page.reload()
    models_tab(page, ollama)
    look()
    expect(add).to_contain_text("This computer cannot run models that make pictures or video")
    expect(add.get_by_role("button", name=re.compile("^Download "))).to_have_count(0)


def test_a_model_of_ones_own_is_added_and_removed_again(open_app, ollama):
    page = open_app()
    tab = models_tab(page, ollama)
    tab.get_by_role("button", name="Add Your Own Model…").click()
    add = tab.get_by_role("button", name="Add Model", exact=True)
    tab.get_by_label("Model File").set_input_files(
        {"name": "weights.gguf", "mimeType": "", "buffer": b"PK something else"})
    expect(tab.get_by_text("This is not a GGUF or ONNX file.")).to_be_visible()
    expect(add).to_be_disabled()
    tab.get_by_label("Model File").set_input_files(
        {"name": "My Model.gguf", "mimeType": "", "buffer": b"GGUF" + bytes(3_000_000)})
    expect(tab.get_by_label("Name")).to_have_value("my-model")
    add.click()
    installed = tab.get_by_role("region", name="Installed Models")
    expect(installed).to_contain_text("my-model")

    installed.get_by_role("button", name="Remove my-model").click()
    installed.get_by_role("button", name="Keep").click()
    installed.get_by_role("button", name="Remove my-model").click()
    installed.get_by_role("button", name="Remove", exact=True).click()
    expect(installed).not_to_contain_text("my-model")
    assert ollama.models == ["m1"]


def add_onnx(tab, name, data):
    tab.get_by_role("button", name="Add Your Own Model…").click()
    tab.get_by_label("Model File").set_input_files({"name": name, "mimeType": "", "buffer": data})
    tab.get_by_role("button", name="Add Model", exact=True).click()


def test_an_onnx_model_is_added_described_and_removed(open_app, ollama):
    pytest.importorskip("onnxruntime")
    page = open_app()
    tab = models_tab(page, ollama)
    add_onnx(tab, "broken.onnx", b"nothing")
    expect(tab.get_by_role("alert").filter(has_text="is no ONNX model")).to_be_visible()
    tab.get_by_role("button", name="Cancel").click()

    add_onnx(tab, "My Shop.onnx", onnx_files.double())
    names, save = tab.get_by_label("Names of the Objects"), tab.get_by_role("button", name="Save")
    expect(names).to_have_value("cat")  # from the file
    expect(tab.get_by_text("Its file does not say what it does.")).to_be_visible()
    expect(save).to_be_disabled()
    tab.get_by_label("What my-shop Does").select_option("Detect Objects")
    names.fill("cat\n\ndog\n")
    assert serious_findings(page) == [], "describing a model"
    save.click()
    installed = tab.get_by_role("region", name="Installed Models")
    expect(installed).to_contain_text("Detects objects of 3 kinds · ONNX")

    page.reload()
    model_button(page).click()
    expect(page.get_by_role("menuitemradio")).to_have_count(1)  # it is nothing to chat with
    page.get_by_role("menuitem", name="Add Models…").click()
    installed.get_by_role("button", name="Edit my-shop").click()
    expect(names).to_have_value("cat\n\ndog")
    tab.get_by_label("What my-shop Does").select_option("Estimate Depth")
    expect(names).to_have_count(0)
    save.click()
    expect(installed).to_contain_text("Estimates depth · ONNX")
    installed.get_by_role("button", name="Remove my-shop").click()
    installed.get_by_role("button", name="Remove", exact=True).click()
    expect(installed).not_to_contain_text("my-shop")
    expect(installed).to_contain_text("m1")


def test_onnx_models_do_not_need_ollama(open_app):
    pytest.importorskip("onnxruntime")
    page = open_app(ollama_url="http://127.0.0.1:9")
    page.get_by_role("button", name="Settings", exact=True).click()
    page.get_by_role("button", name="Models", exact=True).click()
    tab = page.get_by_role("dialog", name="Settings", exact=True)
    expect(tab.get_by_text("only ONNX models can be added")).to_be_visible()
    add_onnx(tab, "shop.onnx", onnx_files.double())
    tab.get_by_role("button", name="Later").click()
    installed = tab.get_by_role("region", name="Installed Models")
    expect(installed).to_contain_text("Say what it does before you use it · ONNX")


def test_a_chat_uses_the_width_of_the_window_but_the_input_box_does_not(open_app):
    page = open_app(viewport={"width": 1800, "height": 800})
    ask(page, "What does the lease say?")
    expect(page.get_by_role("button", name="Regenerate")).to_be_visible()  # the reply is complete

    def beside(part):
        """The space on its left and on its right."""
        chat, box = page.locator(".chat-col").bounding_box(), page.locator(part).last.bounding_box()
        return box["x"] - chat["x"], chat["x"] + chat["width"] - box["x"] - box["width"]

    left, right = beside(".msg.assistant")
    assert 50 <= left <= 80 and 50 <= right <= 95  # not at the edge. There may be a scroll bar
    left, right = beside(".composer")
    assert left > 300 and abs(left - right) < 2
    page.set_viewport_size({"width": 390, "height": 800})
    for part in (".msg.assistant", ".composer"):
        left, right = beside(part)
        assert 0 < left <= 20 and 0 < right <= 35, part


def test_a_model_is_picked_with_the_keyboard(open_app, ollama):
    ollama.models = ["alpha", "beta-coder", "nu"]
    page = open_app()
    button = model_button(page)
    expect(button).to_have_text("alpha")
    page.get_by_label("Message").fill("not sent yet")
    button.press("Enter")
    options = page.get_by_role("menuitemradio")
    expect(options).to_have_count(3)
    expect(options.nth(0)).to_be_focused()
    expect(options.nth(0)).to_have_attribute("aria-checked", "true")
    assert serious_findings(page) == [], "the models"
    page.keyboard.press("ArrowDown")
    expect(options.nth(1)).to_be_focused()
    page.keyboard.press("n")  # looks for a model, and does not start a new chat
    expect(options.nth(2)).to_be_focused()
    page.keyboard.press("Escape")
    expect(options).to_have_count(0)
    expect(button).to_be_focused()
    expect(button).to_have_text("alpha")
    button.press("Enter")
    page.keyboard.press("End")  # to add a model
    page.keyboard.press("ArrowUp")
    page.keyboard.press("Enter")
    expect(button).to_have_text("nu")
    expect(button).to_be_focused()
    expect(page.get_by_label("Message")).to_have_value("not sent yet")


def test_a_model_that_only_reads_pages_is_not_chosen_by_itself(open_app, ollama):
    ollama.models = ["glm-ocr:latest", "m1"]
    page = open_app()
    expect(model_button(page)).to_have_text("m1")
    model_button(page).click()
    options = page.get_by_role("menuitemradio")
    expect(options.nth(1)).to_contain_text("Reads scanned pages, not for chatting")
    note = page.get_by_text("It is not made for chatting")
    expect(note).to_have_count(0)
    options.nth(1).click()
    expect(note).to_be_visible()


def test_a_model_that_goes_round_in_circles_is_stopped(open_app):
    page = open_app()
    send(page, "talk in circles")
    reply = page.locator(".msg.assistant")
    expect(reply).to_contain_text("(Stopped: the model kept repeating itself.)")
    assert reply.inner_text().count("Round and round") == 1


def test_the_code_of_a_reply_can_be_copied(open_app):
    page = open_app()
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    send(page, "make me a page")
    page.locator(".code-block").get_by_role("button", name="Copy").click()
    expect(page.locator(".code-block").get_by_role("button", name="Copied")).to_be_visible()
    copied = page.evaluate("navigator.clipboard.readText()")
    assert copied.startswith("<!doctype html>\n<html><head><title>Demo</title>") and "object" not in copied


def open_playground(page, task="Generate Code"):
    page.get_by_role("group", name="Workspace").get_by_role("button", name="Playground").click()
    if page.viewport_size["width"] <= 720:
        page.get_by_role("button", name="Toggle Sidebar").click()
    page.get_by_role("navigation", name="Playground").get_by_role("button", name=task, exact=True).click()
    expect(page.get_by_role("heading", name=task, level=1)).to_be_visible()


def test_chat_and_playground_go_on_while_the_other_one_is_looked_at(open_app):
    page = open_app()
    switch = page.get_by_role("group", name="Workspace")
    expect(switch).to_have_text("")  # only icons, which have names for screen readers and a tip for the mouse
    expect(switch.get_by_title("Chat")).to_be_visible()
    ask(page, "tell it slowly")
    expect(page.locator(".msg.assistant")).to_contain_text("The first words")
    page.get_by_label("Message").fill("half a thought")
    open_playground(page)
    expect(page.get_by_label("Message")).to_be_hidden()
    expect(page.get_by_role("button", name="New Chat")).to_have_count(0)
    page.get_by_label("What to Build").fill("make me a page")
    page.get_by_role("button", name="Run", exact=True).click()
    expect(page.get_by_text("Waiting for another reply or test to finish…")).to_be_visible()
    switch.get_by_role("button", name="Chat").click()
    expect(page.get_by_label("Message")).to_have_value("half a thought")
    page.get_by_title("Stop Generating").click()
    open_playground(page)
    expect(page.get_by_label("What to Build")).to_have_value("make me a page")
    expect(page.frame_locator("iframe").get_by_text("Made by the model")).to_be_visible()


def test_a_page_is_written_and_used_in_the_playground(open_app, ollama, outside):
    page = open_app()
    open_playground(page)
    run = page.get_by_role("button", name="Run", exact=True)
    expect(run).to_be_disabled()  # nothing to run yet
    page.get_by_label("What to Build").fill("make me a page")
    page.get_by_label("Creativity").fill("0.9")
    expect(run).to_be_enabled()  # the models have loaded
    page.get_by_label("What to Build").press("Control+Enter")
    preview = page.frame_locator("iframe")
    expect(preview.locator("#done")).to_have_text("tried")  # its script works
    preview.get_by_role("button", name="Go").click()
    assert outside == []  # but it cannot reach anything
    assert ollama.asked[-1]["options"]["temperature"] == 0.9
    result = page.get_by_role("article", name="Result of m1")
    result.get_by_role("button", name="Code", exact=True).click()  # beside the page if there is room
    expect(result.get_by_role("region", name="Code")).to_contain_text("<title>Demo</title>")
    expect(result.get_by_text("Here is your page")).to_have_count(0)

    page.get_by_label("What to Build").fill("hello")
    expect(page.get_by_text("Run again to use what you changed.")).to_be_visible()
    run.click()
    expect(result).to_contain_text("There is no page in this reply.")
    expect(result).to_contain_text("Echo: hello")


def test_a_test_can_be_stopped_and_run_again(open_app):
    page = open_app()
    open_playground(page)
    page.get_by_label("What to Build").fill("write it slowly")
    page.get_by_role("button", name="Run", exact=True).click()
    expect(page.get_by_text("Writing…")).to_be_visible()
    page.get_by_role("button", name="Stop", exact=True).click()
    result = page.get_by_role("article", name="Result of m1")
    expect(result).to_contain_text("Stopped")
    page.get_by_label("What to Build").fill("make me a page")
    page.get_by_role("button", name="Run", exact=True).click()
    expect(page.frame_locator("iframe").get_by_text("Made by the model")).to_be_visible()


def result_of(page, model):
    return page.get_by_role("article", name=f"Result of {model}")


def test_two_models_are_compared_one_after_the_other(open_app, ollama):
    ollama.models = ["m1", "m2", "m3"]
    page = open_app()
    open_playground(page)
    page.get_by_label("What to Build").fill("make me a page")
    page.get_by_role("button", name="Compare").click()
    page.get_by_role("button", name="Run Both").click()
    for model in ("m1", "m2"):
        made = result_of(page, model).frame_locator("iframe")
        expect(made.get_by_text("Made by the model")).to_be_visible()
    first, second = ollama.asked
    assert (first["model"], second) == ("m1", {**first, "model": "m2"})

    # Another model for the second place gets the same input. The first one is not asked again.
    result_of(page, "m2").locator(".model-btn").click()
    menu = page.get_by_role("menu", name="Models")
    expect(menu.locator(".model-name")).to_have_text(["m2", "m3"])  # not the one it is compared with
    menu.get_by_role("menuitemradio", name="m3").click()
    page.get_by_role("button", name="Run", exact=True).click()
    expect(result_of(page, "m3").locator("iframe")).to_be_visible()
    assert [a["model"] for a in ollama.asked] == ["m1", "m2", "m3"]

    result_of(page, "m3").get_by_role("button", name="Remove m3").click()
    expect(page.get_by_role("article")).to_have_count(1)
    expect(page.get_by_role("button", name="Compare")).to_have_attribute("aria-pressed", "false")


def test_stopping_a_comparison_does_not_start_the_second_model(open_app, ollama):
    ollama.models = ["m1", "m2"]
    page = open_app()
    open_playground(page)
    page.get_by_label("What to Build").fill("write it slowly")
    page.get_by_role("button", name="Compare").click()
    page.get_by_role("button", name="Run Both").click()
    expect(result_of(page, "m1")).to_contain_text("Writing…")
    expect(result_of(page, "m2")).to_contain_text("Waits for the First Model")
    page.get_by_role("button", name="Stop", exact=True).click()
    expect(result_of(page, "m1")).to_contain_text("Stopped")
    expect(result_of(page, "m1")).not_to_contain_text("There is no page")
    expect(result_of(page, "m2")).not_to_contain_text("Waits")
    page.wait_for_timeout(500)
    assert [a["model"] for a in ollama.asked] == ["m1"]


def test_the_second_model_gets_its_turn_when_the_first_one_fails(open_app, ollama):
    ollama.models, ollama.broken = ["m1", "m2"], "m1"
    page = open_app()
    open_playground(page)
    page.get_by_label("What to Build").fill("make me a page")
    page.get_by_role("button", name="Compare").click()
    page.get_by_role("button", name="Run Both").click()
    expect(result_of(page, "m1").get_by_role("alert")).to_contain_text("out of memory")
    expect(result_of(page, "m2").locator("iframe")).to_be_visible()


def test_a_review_shows_each_comment_below_its_line(open_app, ollama, outside):
    page = open_app()
    open_playground(page, "Review Code")
    page.get_by_role("button", name="An average that fails for an empty list").click()
    page.get_by_role("button", name="Run", exact=True).click()
    result = page.get_by_role("article", name="Result of m1")
    notes = result.get_by_role("note")
    expect(notes).to_have_count(3)
    assert ollama.asked[0]["messages"][1]["content"].startswith("1 | def average(prices):\n2 | ")
    names = [note.get_attribute("aria-label") for note in notes.all()]
    assert names == ["Security, Whole Code", "Suggestion, Line 1", "Bug, Line 5"]
    expect(notes.first).to_contain_text("The names are <b>public</b>.")  # not taken as part of the page
    above = page.locator(".rv-line", has=page.get_by_text("return total / len(prices)", exact=True))
    assert above.bounding_box()["y"] < notes.last.bounding_box()["y"]
    expect(notes.last).to_contain_text("Suggested Fix")
    expect(notes.last.locator("del")).to_have_text("    return total / len(prices)")
    expect(notes.last.locator("ins")).to_have_text("    return total / (len(prices) or 1)")
    assert outside == []

    page.get_by_role("button", name="Edit Code").click()
    page.get_by_label("Code to Review").fill("good code")
    expect(page.get_by_text("Run again to use what you changed.")).to_be_visible()
    # What is shown is the code that was reviewed, also after other code was typed.
    page.get_by_role("button", name="Show Comments").click()
    expect(result.get_by_role("region", name="Code")).to_contain_text("def average(prices):")
    page.get_by_role("button", name="Run", exact=True).click()
    expect(result).to_contain_text("No comments: the model found nothing to change.")
    expect(result.get_by_role("region", name="Code")).to_contain_text("good code")


def test_a_comment_is_at_the_line_that_it_quotes(open_app):
    page = open_app()
    open_playground(page, "Review Code")
    page.get_by_label("Code to Review").fill("def share(count):\n    # of one\n    return 1 / count")
    page.get_by_role("button", name="Run", exact=True).click()
    expect(page.get_by_role("note")).to_have_count(2)
    lost, moved = page.get_by_role("note").all()
    assert [n.get_attribute("aria-label") for n in (lost, moved)] == ["Bug, Line Not Found", "Bug, Line 3"]
    expect(moved).to_contain_text("The model said line 1.")
    expect(moved.locator("del")).to_have_text("    return 1 / count")
    expect(moved.locator("ins")).to_have_text("    return 1 / (count or 1)")
    expect(lost).to_contain_text("os.remove(path)")
    expect(page.get_by_text("One comment is about code that is not there.")).to_be_visible()


def test_code_is_written_where_its_comments_appear(open_app, ollama):
    page = open_app()
    open_playground(page, "Review Code")
    code, results = page.get_by_label("Code to Review"), page.get_by_role("region", name="Results")
    expect(results.get_by_label("Code to Review")).to_be_visible()
    code.fill("one\ntwo")
    expect(page.locator(".pg-lines-of")).to_have_text("1\n2")
    place = code.bounding_box()
    code.press("Control+Enter")
    expect(page.get_by_role("note")).to_have_count(3)
    expect(code).to_have_count(0)
    shown = page.get_by_role("region", name="Code", exact=True).bounding_box()
    setup = page.locator(".pg-setup:visible").bounding_box()
    assert abs(shown["x"] - place["x"]) < 60 and shown["width"] > 1.5 * setup["width"]  # the same large area

    page.get_by_role("button", name="Edit Code").click()
    expect(code).to_have_value("one\ntwo")
    expect(code).to_be_focused()
    expect(page.get_by_role("note")).to_have_count(0)
    page.get_by_role("button", name="Show Comments").click()  # nothing was changed
    expect(page.get_by_role("note")).to_have_count(3)
    assert len(ollama.asked) == 1


def test_the_code_stays_at_hand_for_another_model(open_app, ollama):
    ollama.models = ["m1", "m2"]
    page = open_app()
    open_playground(page, "Review Code")
    page.get_by_label("Code to Review").fill("one\ntwo")
    page.get_by_role("button", name="Run", exact=True).click()
    expect(page.get_by_role("note")).to_have_count(3)
    stage = page.get_by_role("region", name="Results")
    stage.get_by_role("button", name="m1").click()
    page.get_by_role("menuitemradio", name="m2").click()
    expect(page.get_by_label("Code to Review")).to_have_value("one\ntwo")  # it has no comments of m2 yet
    page.get_by_role("button", name="Run", exact=True).click()
    expect(page.get_by_role("note")).to_have_count(3)
    assert [asked["model"] for asked in ollama.asked] == ["m1", "m2"]


def test_a_review_can_be_started_on_a_phone_without_scrolling(open_app):
    page = open_app(viewport={"width": 400, "height": 850})
    open_playground(page, "Review Code")
    page.get_by_role("button", name="An average that fails for an empty list").click()
    run = page.get_by_role("button", name="Run", exact=True)
    expect(run).to_be_in_viewport(ratio=1)
    run.click()
    expect(page.get_by_role("note")).to_have_count(3)
    expect(page.get_by_role("button", name="Edit Code")).to_be_in_viewport(ratio=1)
    assert too_wide(page) == []


def test_a_file_can_be_dropped_on_the_code(open_app):
    page = open_app()
    open_playground(page, "Review Code")
    dropped = page.evaluate_handle("""() => {
        const data = new DataTransfer()
        data.items.add(new File(['a = 1'], 'shop.py'))
        return data
    }""")
    page.get_by_text("You can also drop a file here").dispatch_event("drop", {"dataTransfer": dropped})
    expect(page.get_by_label("Code to Review")).to_have_value("a = 1")
    expect(page.locator(".pg-bar")).to_contain_text("shop.py")


def test_a_file_can_be_reviewed(open_app, ollama, tmp_path):
    page = open_app()
    open_playground(page, "Review Code")
    code, choose = page.get_by_label("Code to Review"), page.get_by_label("File with Code")
    (tmp_path / "photo.py").write_bytes(b"\x89PNG\0\0")
    (tmp_path / "long.py").write_text("x" * 200_001)
    (tmp_path / "shop.py").write_bytes(b"def average(prices):\r\n    return 0\r\n")
    for name, says in (("photo.py", "photo.py is not a text file."), ("long.py", "long.py is too long")):
        choose.set_input_files(tmp_path / name)
        expect(page.locator(".toast")).to_contain_text(says)
        expect(code).to_have_value("")
    choose.set_input_files(tmp_path / "shop.py")
    expect(code).to_have_value("def average(prices):\n    return 0\n")
    expect(page.locator(".pg-bar")).to_contain_text("shop.py")
    page.get_by_role("button", name="Run", exact=True).click()
    expect(page.get_by_role("note")).to_have_count(3)
    asked = ollama.asked[0]["messages"][1]["content"]
    assert asked == "File: shop.py\n\n1 | def average(prices):\n2 |     return 0"
    page.reload()
    open_playground(page, "Review Code")
    earlier_runs(page).get_by_role("button", name="shop.py").click()
    expect(page.locator(".pg-bar")).to_contain_text("shop.py")
    expect(page.get_by_role("note")).to_have_count(3)

    page.get_by_role("button", name="Edit Code").click()
    code.fill("")  # what is written from here on is not that file
    code.fill("another = 1")
    expect(page.locator(".pg-bar")).not_to_contain_text("shop.py")


def test_the_buttons_above_a_review_lead_to_its_comments(open_app):
    page = open_app(viewport={"width": 1280, "height": 500})
    open_playground(page, "Review Code")
    page.get_by_label("Code to Review").fill("\n" * 4 + "wrong" + "\n" * 120 + "end")
    page.get_by_role("button", name="Run", exact=True).click()
    comments = page.get_by_role("navigation", name="Comments").get_by_role("button")
    expect(comments).to_have_text(["Line 1", "Line 5", "Line 99"])
    note = page.get_by_role("note", name="Security, Line 99")
    expect(note).not_to_be_in_viewport()
    comments.last.click()
    expect(note).to_be_in_viewport()
    expect(note).to_be_focused()


def test_what_a_review_looks_for_and_is_told_can_be_changed(open_app, ollama):
    page = open_app()
    open_playground(page, "Review Code")
    page.get_by_role("button", name="An average that fails for an empty list").click()
    setup = page.get_by_role("region", name="Settings", exact=True)
    for kind in ("Bugs", "Speed", "Readability"):
        setup.get_by_label(kind, exact=True).uncheck()
    expect(setup.get_by_label("Security")).to_be_disabled()  # it has to look for something
    setup.get_by_text("Worst Only").click()
    run = page.get_by_role("button", name="Run", exact=True)
    setup.get_by_label("First Line").fill("2")
    setup.get_by_label("Last Line").fill("99")
    expect(setup.get_by_role("alert")).to_have_text("The code has lines 1 to 8.")
    expect(run).to_be_disabled()
    setup.get_by_label("Last Line").fill("5")
    setup.locator("summary", has_text="Instructions").click()
    told = setup.get_by_role("textbox", name="Instructions")
    expect(told).to_have_value(re.compile("^You review code"))
    expect(setup.get_by_text("Changed", exact=True)).to_have_count(0)
    told.fill("Be kind.")
    setup.get_by_text("Show the Whole Prompt").click()
    whole = setup.get_by_label("The Whole Prompt")
    expect(whole).to_contain_text("Be kind.")

    run.click()
    result = page.get_by_role("article", name="Result of m1")
    expect(result).to_contain_text("One comment is not shown, because you did not ask for its kind.")
    expect(result.get_by_role("note", name="Bug")).to_have_count(0)
    sent = ollama.asked[0]["messages"][0]["content"]
    assert sent == whole.text_content()
    assert all(part in sent for part in ("only on security.", "at most three", "lines 2 to 5"))

    page.reload()
    open_playground(page, "Review Code")
    expect(setup.get_by_label("Speed")).to_be_checked()
    earlier_runs(page).get_by_role("button", name="def average").click()
    expect(result).to_contain_text("One comment is not shown")
    expect(setup.get_by_label("Speed")).not_to_be_checked()
    expect(setup.get_by_label("Last Line")).to_have_value("5")
    again = page.get_by_text("Run again to use what you changed.")
    expect(again).to_have_count(0)
    expect(setup.locator("summary", has_text="Instructions")).to_have_text("Instructions Changed")
    setup.locator("summary", has_text="Instructions").click()
    expect(told).to_have_value("Be kind.")
    setup.get_by_role("button", name="Restore Original").click()
    expect(told).to_have_value(re.compile("^You review code"))
    expect(again).to_be_visible()


def png(tmp_path, width=1200, height=800):
    """A picture of one colour."""
    def part(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    path = tmp_path / "photo.png"
    rows = (b"\0" + b"\x2e\x7d\x5b" * width) * height
    size = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", size) + part(b"IDAT", zlib.compress(rows))
                     + part(b"IEND", b""))
    return path


def test_a_question_about_a_picture_is_answered_beside_it(open_app, ollama, tmp_path):
    ollama.capabilities = ["completion", "vision"]
    page = open_app()
    open_playground(page, "Ask About a Picture")
    page.get_by_label("Question").fill("How many are there?")
    run = page.get_by_role("button", name="Run", exact=True)
    expect(run).to_be_disabled()  # without a picture there is nothing to ask about
    (tmp_path / "drawing.svg").write_text("<svg/>")
    page.get_by_label("Picture", exact=True).set_input_files(tmp_path / "drawing.svg")
    expect(page.locator(".toast")).to_contain_text("Choose a PNG, JPEG or WebP picture.")
    page.get_by_label("Picture", exact=True).set_input_files(png(tmp_path))
    shown = page.get_by_role("img", name="What the question is about")
    expect(shown).to_be_visible()
    run.click()
    result = page.get_by_role("article", name="Result of m1")
    expect(result.locator("strong")).to_have_text("1 picture")
    expect(result).to_contain_text("You asked: How many are there?")
    assert shown.evaluate("e => e.naturalWidth") == 1200
    left, right = shown.bounding_box(), result.bounding_box()
    assert left["x"] + left["width"] < right["x"]

    page.reload()
    open_playground(page, "Ask About a Picture")
    earlier_runs(page).get_by_role("button", name="How many are there?").click()
    expect(result.locator("strong")).to_have_text("1 picture")
    assert shown.evaluate("e => e.decode().then(() => e.naturalWidth)") == 1200
    expect(run).to_be_enabled()


def test_it_says_so_if_no_model_can_look_at_pictures(open_app):
    page = open_app()
    open_playground(page, "Ask About a Picture")
    result = page.get_by_role("article")
    expect(result).to_contain_text("None of your models can look at pictures.")
    result.get_by_role("button", name="Add Models…").click()
    expect(page.get_by_role("dialog")).to_be_visible()


def onnx_model(page, name, *found):
    """Add a model that finds these in any picture, each with its centre, size, kind and certainty."""
    pytest.importorskip("onnxruntime")
    rows = [[0.0] * 60 for _ in range(7)]
    for i, (*box, kind, score) in enumerate(found):
        for row, number in enumerate(box):
            rows[row][i] = number
        rows[4 + kind][i] = score
    has_model(page, name, onnx_files.finds({"y": rows}, names="['cat', 'dog', 'bird']", size=[100, 100]))


def has_model(page, name, data):
    """Add this file without a click, and give what the app knows about it."""
    at = page.url.rstrip("/") + f"/api/models/onnx?name={name}"
    added = page.request.post(at, data=data, headers={"Content-Type": "application/octet-stream"})
    assert added.ok
    page.reload()
    return added.json()


def constant_model(outputs, names):
    """A model that takes a picture of 160 x 160 points, and always gives these outputs: rows and form."""
    pytest.importorskip("onnxruntime")
    inside = onnx_files.graph(
        [onnx_files.numbers(name, rows, size) for name, (rows, size) in outputs.items()],
        [onnx_files.value("images", [1, 3, 160, 160])],
        [onnx_files.value(name, size) for name, (_, size) in outputs.items()])
    return onnx_files.model(inside, metadata={"names": str(names)})


def object_shapes():
    """A cat, whose shape is the upper left half of its box, and a dog that fills its box."""
    rows = [[0.0] * 60 for _ in range(4 + 2 + 32)]
    for i, (x, size, kind, score, picture) in enumerate(((40, 70, 0, 0.9, 0), (120, 40, 1, 0.7, 1))):
        for row, number in ((0, x), (1, x), (2, size), (3, size), (4 + kind, score), (6 + picture, 1.0)):
            rows[row][i] = number
    half = [[1.0 if x + y < 7 else -1.0 for x in range(16)] for y in range(16)]
    outputs = {"boxes": (rows, [1, 38, 60]), "pictures": (half + [[1.0] * 16] * 16 * 31, [1, 32, 16, 16])}
    return constant_model(outputs, ["cat", "dog"])


def land_and_sea():
    """A model that gives each point its kind: the left quarter is land, and the rest is sea."""
    rows = [[1.0 if x < 4 else -1.0 for x in range(16)]] * 16 + [[0.0] * 16] * 16
    return constant_model({"y": (rows, [1, 2, 16, 16])}, ["land", "sea"])


def detected(page, model="finder"):
    result = page.get_by_role("article", name=f"Result of {model}")
    objects = result.get_by_role("group", name=re.compile("^Objects")).get_by_role("button")
    return result, result.locator(".ob-frame"), objects


def test_objects_are_shown_on_the_picture(open_app, tmp_path):
    page = open_app(ollama_url="http://127.0.0.1:9")  # it is not needed
    onnx_model(page, "finder", (25, 50, 30, 20, 0, 0.9), (75, 50, 20, 20, 0, 0.42), (50, 40, 10, 10, 1, 0.7))
    open_playground(page, "Detect Objects")
    run = page.get_by_role("button", name="Run", exact=True)
    expect(run).to_be_disabled()
    page.get_by_label("Pictures", exact=True).set_input_files(png(tmp_path))  # wider than high
    run.click()
    result, frames, objects = detected(page)
    expect(result).to_contain_text("ms for a picture")
    expect(frames).to_have_text(["cat 90%", "dog 70%"])
    expect(objects).to_have_text(["cat90%", "dog70%"])
    picture, frame = result.get_by_role("img").bounding_box(), frames.first.bounding_box()
    shares = [(frame["x"] - picture["x"]) / picture["width"], (frame["y"] - picture["y"]) / picture["height"],
              frame["width"] / picture["width"], frame["height"] / picture["height"]]
    assert shares == pytest.approx([0.1, 0.35, 0.3, 0.3], abs=0.01)

    page.get_by_label("Minimum Certainty").fill("40")  # at once, without another run
    kinds = result.get_by_role("group", name="Kinds of Objects").get_by_role("button")
    expect(kinds).to_have_text(["cat2", "dog1"])
    expect(result.get_by_role("status").filter(has_text="3 objects")).to_be_visible()
    expect(frames).to_have_count(3)
    kinds.first.click()
    expect(kinds.first).to_have_attribute("aria-pressed", "false")
    expect(frames).to_have_text(["dog 70%"])
    expect(objects).to_have_text(["dog70%"])
    kinds.first.click()
    objects.last.click()
    expect(objects.last).to_have_attribute("aria-pressed", "true")
    expect(result.locator(".ob-frame.on")).to_have_text("cat 42%")
    page.get_by_label("Minimum Certainty").fill("95")
    expect(result).to_contain_text("Nothing that is at least 95% certain.")

    page.reload()
    open_playground(page, "Detect Objects")
    earlier_runs(page).get_by_role("button", name="cat, dog").click()
    expect(objects).to_have_text(["cat90%", "dog70%"])


def test_two_models_find_objects_in_several_pictures(open_app, tmp_path):
    page = open_app()
    onnx_model(page, "finder", (50, 50, 30, 20, 0, 0.9))
    onnx_model(page, "other", (50, 50, 30, 20, 1, 0.8), (20, 50, 10, 20, 0, 0.6))
    open_playground(page, "Detect Objects")
    choose = page.get_by_label("Pictures", exact=True)
    photo = png(tmp_path)
    choose.set_input_files([photo, photo])
    expect(page.get_by_role("button", name="Remove Picture 2")).to_be_visible()
    choose.set_input_files(photo)
    page.get_by_role("button", name="Remove Picture 3").click()
    expect(page.get_by_role("button", name="Remove Picture 3")).to_have_count(0)
    page.get_by_role("button", name="Compare").click()
    page.get_by_role("button", name="Run Both").click()
    first, frames, _ = detected(page)
    second, others, _ = detected(page, "other")
    expect(others).to_have_count(4)
    expect(frames).to_have_count(2)
    of_one = second.get_by_role("group", name="Objects in Picture 2").get_by_role("button")
    expect(of_one).to_have_text(["dog80%", "cat60%"])
    colours = [f.get_attribute("data-colour") for f in (frames.first, others.filter(has_text="cat").first)]
    assert colours[0] == colours[1]  # so that they can be compared
    first.get_by_title("Hide").click()
    expect(others).to_have_count(2)  # hidden in both
    expect(first).to_contain_text("All kinds are hidden.")
    assert others.first.locator("b").is_hidden()  # where it is narrow, there is only the certainty

    page.set_viewport_size({"width": 800, "height": 700})  # now the results are below each other
    of_one.first.click()
    expect(second.get_by_role("img", name="Picture 2")).to_be_in_viewport()


def colour_at(page, picture, x, y):
    """The colour on the screen at this place in a picture, given in shares of it."""
    box = picture.bounding_box()
    at = int(box["x"] + x * box["width"]), int(box["y"] + y * box["height"])
    with Image.open(io.BytesIO(page.screenshot())) as screen:
        return screen.convert("RGB").getpixel(at)


def test_the_shapes_of_objects_are_shown_on_the_picture(open_app, tmp_path):
    page = open_app(ollama_url="http://127.0.0.1:9")
    assert has_model(page, "shapes", object_shapes())["capabilities"] == ["outline"]
    open_playground(page, "Outline Objects")
    page.get_by_label("Pictures", exact=True).set_input_files(png(tmp_path, 600, 600))
    page.get_by_role("button", name="Run", exact=True).click()
    result, shapes, objects = detected(page, "shapes")
    expect(shapes).to_have_text(["cat 90%", "dog 70%"])
    expect(objects).to_have_text(["cat90%", "dog70%"])
    picture, plain = result.get_by_role("img"), (0x2E, 0x7D, 0x5B)
    page.wait_for_function(SETTLED)
    assert colour_at(page, picture, 0.4, 0.4) == plain  # in the box of the cat, but not in its shape
    cat, dog = colour_at(page, picture, 0.15, 0.15), colour_at(page, picture, 0.75, 0.75)
    assert plain != cat != dog != plain
    page.get_by_label("Strength of the Colours").fill("100")
    assert colour_at(page, picture, 0.15, 0.15) == (0xC2, 0x25, 0x5C)

    size = picture.bounding_box()["width"]
    picture.click(position={"x": 0.15 * size, "y": 0.15 * size})
    expect(objects.first).to_have_attribute("aria-pressed", "true")
    expect(result.locator(".ob-frame.on")).to_have_text("cat 90%")
    picture.click(position={"x": 0.4 * size, "y": 0.4 * size})  # nothing is there
    expect(result.locator(".ob-frame.on")).to_have_count(0)
    page.get_by_label("Minimum Certainty").fill("80")
    expect(shapes).to_have_text(["cat 90%"])
    result.get_by_title("Hide").click()
    expect(shapes).to_have_count(0)


def test_a_model_can_say_what_each_part_of_a_picture_is(open_app, tmp_path):
    page = open_app()
    assert has_model(page, "coast", land_and_sea())["capabilities"] == ["outline"]
    open_playground(page, "Outline Objects")
    certainty = page.get_by_label("Minimum Certainty")
    expect(certainty).to_be_enabled()
    page.get_by_label("Pictures", exact=True).set_input_files(png(tmp_path))
    page.get_by_role("button", name="Run", exact=True).click()
    result, shapes, _ = detected(page, "coast")
    shares = result.get_by_role("group", name="Shares").get_by_role("button")
    expect(shares).to_have_text(["sea75%", "land25%"])
    expect(result.get_by_role("status").filter(has_text="2 kinds")).to_be_visible()
    expect(certainty).to_be_disabled()  # the model does not say
    expect(shapes).to_have_text(["", ""])
    picture = result.get_by_role("img")
    picture.click(position={"x": 20, "y": 20})
    expect(shares.last).to_have_attribute("aria-pressed", "true")
    expect(result.locator(".ob-frame.on")).to_have_text("land 25%")
    result.get_by_role("group", name="Kinds of Objects").get_by_role("button", name="land").click()
    expect(shares).to_have_text(["sea75%"])

    page.reload()
    open_playground(page, "Outline Objects")
    earlier_runs(page).get_by_role("button", name="sea, land").click()
    expect(shares).to_have_text(["sea75%", "land25%"])


def bright_is_near():
    """A model that takes what is bright for near."""
    pytest.importorskip("onnxruntime")
    size = [1, 1, "h", "w"]
    axes = onnx_files.message((1, "axes"), (8, 1), (20, 7))
    inside = onnx_files.graph([onnx_files.node("ReduceMean", ["x"], ["y"], (5, axes))],
                              [onnx_files.value("x", [1, 3, "h", "w"])], [onnx_files.value("y", size)])
    return onnx_files.model(inside)


def bright_and_dark(tmp_path):
    """A picture whose left half is white, and whose right half is dark."""
    picture = Image.new("RGB", (600, 400), (40, 40, 40))
    picture.paste("white", (0, 0, 300, 400))
    picture.save(tmp_path / "halves.png")
    return tmp_path / "halves.png"


NEAR, FAR = (252, 253, 191), (0, 0, 4)


def test_the_depth_is_shown_over_the_picture(open_app, tmp_path):
    page = open_app(ollama_url="http://127.0.0.1:9")
    assert has_model(page, "far", bright_is_near())["capabilities"] == ["depth"]
    open_playground(page, "Estimate Depth")
    page.get_by_label("Pictures", exact=True).set_input_files(bright_and_dark(tmp_path))
    page.get_by_role("button", name="Run", exact=True).click()
    result = page.get_by_role("article", name="Result of far")
    picture, line = result.get_by_role("img"), result.get_by_label("Where the Depth Begins")
    expect(line).to_have_value("50")
    page.wait_for_function(SETTLED)
    at = {"left": (0.2, 0.2), "right": (0.8, 0.8)}
    page.wait_for_function("document.querySelector('.dp canvas').width === 640")  # it is painted
    assert colour_at(page, picture, *at["left"]) == (255, 255, 255)  # the picture itself
    assert colour_at(page, picture, *at["right"]) == FAR

    line.focus()
    page.keyboard.press("Home")
    assert colour_at(page, picture, *at["left"]) == NEAR
    page.keyboard.press("ArrowRight")
    expect(line).to_have_value("1")
    result.get_by_role("button", name="Swap Near and Far").click()
    page.wait_for_timeout(200)
    assert [colour_at(page, picture, *place) for place in at.values()] == [FAR, NEAR]
    box = picture.bounding_box()
    page.mouse.move(box["x"] + 0.01 * box["width"], box["y"] + 50)
    page.mouse.down()
    page.mouse.move(box["x"] + 0.9 * box["width"], box["y"] + 50, steps=5)
    page.mouse.up()
    expect(line).to_have_value("90")
    assert colour_at(page, picture, *at["right"]) == (40, 40, 40)

    page.reload()
    open_playground(page, "Estimate Depth")
    earlier_runs(page).get_by_role("button", name="Depth of a picture").click()
    expect(line).to_be_visible()


def painter(open_app, tmp_path, *models, **options):
    """A page with these models that make pictures, and a small script that runs them."""
    for name in models or ("One",):
        drawing_program.add_model(tmp_path / "data" / "models" / "pictures", painted_by(name))
    return open_app(ASTHRA_SD_CLI=drawing_program.write(tmp_path), **options)


def painted_by(name):
    return f"hf.co/painter/{name}:{name.lower()}.gguf"


def paint(page, words, button="Run"):
    page.get_by_label("Description").fill(words)
    page.get_by_role("button", name=button, exact=True).click()


def test_pictures_are_made_from_a_description(open_app, tmp_path):
    page = painter(open_app, tmp_path)
    open_playground(page, "Generate Pictures")
    expect(page.get_by_label("Steps")).to_have_attribute("placeholder", "Usual: 8")
    page.get_by_text("Landscape").click()
    page.get_by_role("group", name="Pictures").get_by_text("3").click()
    page.get_by_label("Seed", exact=True).fill("40")
    paint(page, "A red fox!")
    result = page.get_by_role("article")
    large = result.get_by_role("img", name="A red fox!")
    expect(large).to_be_visible()
    size = large.evaluate("i => i.decode().then(() => [i.naturalWidth, i.naturalHeight])")
    assert size == [80, 52]
    expect(result.get_by_role("status")).to_contain_text("8 steps")
    small = result.get_by_role("group", name="Pictures").get_by_role("button")
    expect(small).to_have_count(3)
    before = large.get_attribute("src")
    small.nth(1).click()
    assert large.get_attribute("src") != before
    with page.expect_download() as saved:
        result.get_by_role("link", name="Save Picture").click()
    assert saved.value.suggested_filename == "a-red-fox-2.png"
    [asked] = drawing_program.asked(tmp_path)
    assert asked["words"] == "A red fox!" and "40" in asked["given"]


def test_running_it_again_gives_another_picture(open_app, tmp_path):
    page = painter(open_app, tmp_path)
    open_playground(page, "Generate Pictures")
    seed = page.get_by_label("Seed", exact=True)
    first = seed.input_value()
    paint(page, "a fox")
    large = page.get_by_role("article").get_by_role("img", name="a fox")
    expect(large).to_be_visible()
    expect(seed).to_have_value(first)
    before = large.get_attribute("src")
    page.get_by_role("button", name="Run", exact=True).click()
    expect(seed).not_to_have_value(first)
    expect(large).not_to_have_attribute("src", before)
    page.get_by_role("button", name="Random Seed").click()
    expect(page.get_by_text("Run again to use what you changed.")).to_be_visible()

    earlier_runs(page).get_by_role("button", name=re.compile("^a fox")).last.click()  # the first one
    expect(seed).to_have_value(first)
    expect(large).to_have_attribute("src", before)


def test_two_models_make_the_same_picture_to_compare_them(open_app, tmp_path):
    page = painter(open_app, tmp_path, "One", "Two")
    open_playground(page, "Generate Pictures")
    paint(page, "a fox")
    expect(page.get_by_role("img", name="a fox")).to_have_count(1)
    page.get_by_role("button", name="Compare").click()
    page.get_by_role("button", name="Run", exact=True).click()
    expect(page.get_by_role("img", name="a fox")).to_have_count(2)
    first, second = drawing_program.asked(tmp_path)
    without_files = [[part for part in asked["given"] if "gguf" not in part] for asked in (first, second)]
    assert without_files[0] == without_files[1], "the same seed and settings"
    expect(earlier_runs(page).get_by_role("button", name=re.compile("^a fox"))).to_contain_text("2 Models")


def test_a_picture_can_be_stopped(open_app, tmp_path):
    page = painter(open_app, tmp_path)
    open_playground(page, "Generate Pictures")
    paint(page, "wait for a fox")
    result = page.get_by_role("article")
    expect(result.get_by_role("status")).to_have_text("Step 2 of 8")
    page.get_by_role("button", name="Stop", exact=True).click()
    expect(result.get_by_text("Stopped, so there is no picture.")).to_be_visible()
    expect(page.get_by_role("button", name="Run", exact=True)).to_be_enabled()
    expect(earlier_runs(page).get_by_text("No Runs Yet")).to_be_visible()


def test_a_picture_is_finished_when_the_page_is_closed(open_app, tmp_path):
    page = painter(open_app, tmp_path)
    open_playground(page, "Generate Pictures")
    paint(page, "wait for a fox")
    expect(page.get_by_role("article").get_by_role("status")).to_have_text("Step 2 of 8")
    page.reload()
    open_playground(page, "Generate Pictures")
    drawer = earlier_runs(page)
    going = drawer.get_by_role("group", name="Still Running")
    expect(going).to_contain_text("wait for a fox")
    expect(going).to_contain_text("Step 2 of 8")
    assert serious_findings(page) == []
    (tmp_path / "go").touch()
    expect(going).to_have_count(0)
    drawer.get_by_role("button", name=re.compile("^wait for a fox")).click()
    expect(page.get_by_role("img", name="wait for a fox")).to_be_visible()

    (tmp_path / "go").unlink()
    paint(page, "wait for a dog")
    expect(page.get_by_role("article").get_by_role("status")).to_have_text("Step 2 of 8")
    page.reload()
    open_playground(page, "Generate Pictures")
    drawer = earlier_runs(page)
    drawer.get_by_role("button", name="Stop wait for a dog").click()
    expect(drawer.get_by_role("group", name="Still Running")).to_have_count(0)
    expect(drawer.get_by_text("wait for a dog")).to_have_count(0)


def filmer(open_app, tmp_path, *models, **options):
    """A page with these models that make video, and a small script that runs them."""
    for name in models or ("One",):
        drawing_program.add_model(tmp_path / "data" / "models" / "pictures", painted_by(name), "Wan 2.1 1.3B")
    page = open_app(ASTHRA_SD_CLI=drawing_program.write(tmp_path), **options)
    open_playground(page, "Generate Video")
    return page


def playing(video):
    return video.evaluate("v => !v.paused && !v.ended")


def test_a_video_is_made_from_a_description(open_app, tmp_path):
    page = filmer(open_app, tmp_path)
    expect(page.get_by_text("It is not known how long this takes")).to_be_visible()
    expect(page.get_by_label("Steps")).to_have_attribute("placeholder", "Usual: 20")
    page.get_by_role("group", name="Length").get_by_text("3 s").click()
    paint(page, "A red fox!")
    result = page.get_by_role("article")
    video = result.get_by_label("A red fox!")
    expect(video).to_be_visible()
    expect(result.get_by_role("status")).to_contain_text("20 steps")
    expect(page.get_by_text(re.compile("^This takes about 10 seconds, going by"))).to_be_visible()

    frames = result.get_by_role("group", name="Frames").get_by_role("button")
    expect(frames).to_have_count(6)
    pictures = frames.locator("img").evaluate_all("all => all.map(i => i.src)")
    assert len(set(pictures)) > 1 and all(p.startswith("data:image/jpeg") for p in pictures)
    video.evaluate("v => v.play()")
    page.wait_for_function("v => v.currentTime > 0.1", arg=video.element_handle())
    frames.nth(3).click()
    expect(frames.nth(3)).to_have_attribute("aria-pressed", "true")
    page.wait_for_function("v => !v.seeking", arg=video.element_handle())
    assert not playing(video) and abs(video.evaluate("v => v.currentTime / v.duration") - 0.5) < 0.05
    assert serious_findings(page) == []

    with page.expect_download() as saved:
        result.get_by_role("link", name="Save Video").click()
    assert saved.value.suggested_filename == "a-red-fox.webm"
    [asked] = drawing_program.asked(tmp_path)
    assert asked["words"] == "A red fox!" and "49" in asked["given"]


def test_two_videos_are_played_at_the_same_time(open_app, tmp_path):
    page = filmer(open_app, tmp_path, "One", "Two")
    page.get_by_role("button", name="Compare").click()
    both = page.get_by_role("button", name="Play Both")
    expect(both).to_have_count(0)
    paint(page, "a fox", "Run Both")
    videos = page.locator("article video")
    expect(videos).to_have_count(2)
    both.click()
    for video in videos.all():
        page.wait_for_function("v => v.currentTime > 0.1", arg=video.element_handle())
    assert all(map(playing, videos.all()))


def test_a_video_is_there_again_with_its_settings(open_app, tmp_path):
    page = filmer(open_app, tmp_path)
    seed = page.get_by_label("Seed", exact=True)
    first = seed.input_value()
    page.get_by_text("Portrait").click()
    page.get_by_role("group", name="Length").get_by_text("5 s").click()
    paint(page, "wait for a fox")
    expect(page.get_by_role("article").get_by_role("status")).to_have_text("Step 2 of 20")
    page.reload()
    (tmp_path / "go").touch()
    open_playground(page, "Generate Video")
    earlier_runs(page).get_by_role("button", name=re.compile("^wait for a fox")).click()
    expect(page.get_by_label("wait for a fox")).to_be_visible()
    expect(seed).to_have_value(first)
    expect(page.get_by_label("Portrait")).to_be_checked()
    expect(page.get_by_label("5 s")).to_be_checked()
    page.get_by_role("button", name="Run", exact=True).click()
    expect(seed).not_to_have_value(first)


def test_a_video_that_cannot_be_played_says_so(open_app, tmp_path):
    page = filmer(open_app, tmp_path)
    page.route("**/api/uploads/*.webm",
               lambda route: route.fulfill(body="not a video", content_type="video/webm"))
    paint(page, "a fox")
    expect(page.get_by_text("This browser cannot play the video.")).to_be_visible()
    expect(page.get_by_role("link", name="Save Video")).to_be_visible()


@pytest.mark.parametrize("width", [1440, 900, 390, 320])
def test_a_video_fits_into_the_window(open_app, tmp_path, width):
    names = ("One", "A-Model-With-Quite-A-Long-Name-Turbo-GGUF")
    page = filmer(open_app, tmp_path, *names, viewport={"width": width, "height": 800})
    page.get_by_role("button", name="Compare").click()
    paint(page, "wait for a fox", "Run Both")
    expect(page.locator(".dr-coming").first).to_contain_text("Step 2 of 20")
    assert too_wide(page) == []
    (tmp_path / "go").touch()
    expect(page.get_by_role("group", name="Frames")).to_have_count(2)
    expect(page.get_by_role("group", name="Frames").last.get_by_role("button")).to_have_count(6)
    assert too_wide(page) == []


def sound(folder, seconds=2, rate=44_100, channels=2, name="speech.wav"):
    """A file with a tone in its second half, as from a camera or a phone."""
    values = array.array("h", (
        round(20_000 * math.sin(i / 20)) if i >= seconds * rate / 2 else 0
        for i in range(round(seconds * rate)) for _ in range(channels)))
    with wave.open(str(folder / name), "wb") as file:
        file.setnchannels(channels)
        file.setsampwidth(2)
        file.setframerate(rate)
        file.writeframes(values.tobytes())
    return folder / name


def open_sound_field(page):
    open_playground(page, "Transcribe Speech")
    return page.locator(".pg:not([hidden]) .pg-setup")


def kept_sounds(tmp_path):
    return [wave.open(str(path), "rb").getparams() for path in (tmp_path / "data" / "uploads").glob("*.wav")]


def test_a_sound_is_opened_shown_and_played(open_app, tmp_path):
    page = open_app()
    field = open_sound_field(page)
    field.get_by_label("Sound", exact=True).set_input_files(sound(tmp_path))
    position = field.get_by_role("slider", name="Position")
    expect(position).to_be_enabled()
    expect(field.get_by_text("0:00 / 0:02")).to_be_visible()
    [kept] = kept_sounds(tmp_path)
    assert (kept.nchannels, kept.framerate, kept.sampwidth) == (1, 16_000, 2)
    assert abs(kept.nframes - 32_000) < 50
    bars = field.locator(".so-bars i").evaluate_all("all => all.map(b => parseFloat(b.style.height))")
    half = len(bars) // 2
    assert max(bars[:half - 1]) < 10 and min(bars[half + 1:]) > 80, "silence, and then the tone"
    assert serious_findings(page) == []

    field.get_by_role("button", name="Play").click()
    expect(field.get_by_role("button", name="Pause")).to_be_visible()
    page.wait_for_function("e => e.value > 0.2", arg=position.element_handle())
    field.get_by_role("button", name="Pause").click()
    position.fill("1.5")
    expect(position).to_have_attribute("aria-valuetext", "0:01 of 0:02")
    assert abs(field.locator("audio").evaluate("a => a.currentTime") - 1.5) < 0.05
    field.get_by_role("button", name="Play").click()
    expect(field.get_by_role("button", name="Play")).to_be_visible()  # it has ended


def test_a_sound_is_recorded(open_app, tmp_path):
    page = open_app()
    page.evaluate("""() => {
      const ask = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices)
      navigator.mediaDevices.getUserMedia = async what => (window.microphone = await ask(what))
    }""")
    field = open_sound_field(page)
    on = "() => window.microphone.getTracks().some(t => t.readyState === 'live')"
    field.get_by_role("button", name="Record").click()
    expect(field.get_by_text("Recording…")).to_be_visible()
    expect(field.get_by_text("0:01")).to_be_visible()
    assert page.evaluate(on)
    assert serious_findings(page) == []
    field.get_by_role("button", name="Stop Recording").click()
    expect(field.get_by_role("slider", name="Position")).to_be_enabled()
    assert not page.evaluate(on), "the browser would show that the microphone is on"
    [kept] = kept_sounds(tmp_path)
    assert kept.nframes > 12_000 and kept.framerate == 16_000

    field.get_by_role("button", name="Record").click()
    expect(field.get_by_text("Recording…")).to_be_visible()
    page.get_by_role("button", name="Estimate Depth").click()  # nobody would see that it still records
    page.wait_for_function("() => window.microphone.getTracks().every(t => t.readyState === 'ended')")


def test_without_the_microphone_a_file_can_still_be_opened(open_app, tmp_path):
    page = open_app()
    page.evaluate("""() => {
      navigator.mediaDevices.getUserMedia = () => Promise.reject(new DOMException('', 'NotAllowedError'))
    }""")
    field = open_sound_field(page)
    field.get_by_role("button", name="Record").click()
    expect(page.locator(".toast")).to_contain_text("Asthra may not use the microphone.")
    field.get_by_label("Sound", exact=True).set_input_files(sound(tmp_path, rate=16_000, channels=1))
    expect(field.get_by_role("slider", name="Position")).to_be_enabled()


def test_what_is_no_sound_is_refused_before_it_is_sent(open_app, tmp_path):
    page = open_app()
    sent = []
    page.on("request", lambda r: sent.append(r.url) if "/api/upload" in r.url else None)
    field = open_sound_field(page)
    choose = field.get_by_label("Sound", exact=True)
    choose.set_input_files({"name": "notes.mp3", "mimeType": "audio/mpeg", "buffer": b"just text"})
    expect(page.locator(".toast")).to_contain_text("This browser cannot read this file.")
    choose.set_input_files(sound(tmp_path, seconds=30 * 60 + 5, rate=3_000, channels=1))
    expect(page.locator(".toast")).to_contain_text("longer than 30 minutes")
    assert sent == [] and kept_sounds(tmp_path) == []


@pytest.mark.parametrize("width", [1440, 390, 320])
def test_the_sound_field_fits_into_the_window(open_app, tmp_path, width):
    page = open_app(viewport={"width": width, "height": 800})
    field = open_sound_field(page)
    field.get_by_label("Sound", exact=True).set_input_files(sound(tmp_path))
    expect(field.get_by_role("slider", name="Position")).to_be_enabled()
    assert too_wide(page) == []
    field.get_by_role("button", name="Record").click()
    expect(field.get_by_text("Recording…")).to_be_visible()
    assert too_wide(page) == []


def talk(folder, seconds=4, loudness=9_000):
    """A tone that comes and goes as syllables do, for the stand-ins that "hear" what they were told to."""
    values = array.array("h", (
        round(loudness * math.sin(i / 13) * max(0, math.sin(i / 1_200)) ** 2)
        for i in range(seconds * 16_000)))
    with wave.open(str(folder / "talk.wav"), "wb") as file:
        file.setparams((1, 2, 16_000, 0, "NONE", ""))
        file.writeframes(values.tobytes())
    return folder / "talk.wav"


def listener(open_app, tmp_path, *models, **settings):
    """The page for transcribing with these models, by their names and what they hear."""
    pytest.importorskip("onnxruntime")
    folder = str(tmp_path / "data" / "models" / "speech")
    for name, says in models:
        whisper_files.keep(folder, f"hf.co/talker/{name}:int8", says=says)
    page = open_app(**settings)
    return page, open_sound_field(page)


HELLO = (0.0, "ĠHello", "Ġworld", ".", 2.0, 2.0, "ĠGood", "bye", ".", 4.0)
OTHER = (0.0, "ĠHello", "Ġyou", ".", 2.0, 2.0, "ĠGood", "bye", ".", 4.0)


def test_speech_is_transcribed_played_and_compared(open_app, tmp_path):
    page, field = listener(open_app, tmp_path, ("One", HELLO), ("Two", OTHER))
    run = page.locator(".pg:not([hidden])").get_by_role("button", name=re.compile("^Run"))
    expect(run).to_be_disabled()
    field.get_by_label("Sound", exact=True).set_input_files(talk(tmp_path))
    run.click()
    first = page.get_by_role("article", name="Result of hf.co/talker/One:int8")
    hello = first.get_by_role("button", name="Hello world.")
    expect(hello).to_have_text("0:00Hello world.")
    expect(first.get_by_role("status")).to_contain_text("as fast as speechEnglish")
    expect(first.locator("[aria-current]")).to_have_count(0)  # nothing is played yet
    expect(first.locator(".model-btn")).to_have_text("One:int8")
    assert serious_findings(page) == []

    bye = first.get_by_role("button", name="Goodbye.")
    bye.click()
    expect(bye).to_have_attribute("aria-current", "true")
    expect(hello).not_to_have_attribute("aria-current", "true")
    player = page.get_by_role("group", name="Sound of the Results")
    assert player.locator("audio").evaluate("a => a.currentTime") >= 2
    field.get_by_role("button", name="Play").click()  # the one that was chosen, which is the same here
    page.wait_for_function("a => a.paused", arg=player.locator("audio").element_handle())

    page.get_by_label("Show Times").uncheck()
    expect(hello).to_have_text("Hello world.")
    page.get_by_role("button", name="Compare").click()
    run.click()
    second = page.get_by_role("article", name="Result of hf.co/talker/Two:int8")
    expect(second.locator("mark")).to_have_text("you")
    expect(first.locator("mark")).to_have_text("world")
    expect(first.get_by_text("1 word differs from the other model.")).to_be_visible()
    assert serious_findings(page) == []

    page.reload()
    open_playground(page, "Transcribe Speech")
    page.get_by_role("button", name="Earlier Runs").click()
    page.get_by_role("button", name=re.compile("Hello world. Goodbye.")).first.click()
    expect(page.locator(".pg:not([hidden]) mark")).to_have_text(["world", "you"])


def test_silence_is_a_result_and_another_setting_asks_for_another_run(open_app, tmp_path):
    page, field = listener(open_app, tmp_path, ("One", HELLO))
    field.get_by_label("Sound", exact=True).set_input_files(talk(tmp_path, loudness=0))
    run = page.locator(".pg:not([hidden])").get_by_role("button", name=re.compile("^Run"))
    run.click()
    expect(page.get_by_text("The model heard nobody speak.")).to_be_visible()
    field.get_by_label("Sound", exact=True).set_input_files(talk(tmp_path))
    page.get_by_label("Language").select_option("French")
    expect(page.get_by_text("Run again to use what you changed.")).to_be_visible()
    run.click()
    expect(page.get_by_role("alert")).to_contain_text("does not know this language")


def test_a_model_for_speech_can_be_added_and_removed(open_app, tmp_path):
    page, _ = listener(open_app, tmp_path)
    expect(page.get_by_text("None of your models can transcribe speech.")).to_be_visible()
    whisper_files.keep(str(tmp_path / "data" / "models" / "speech"), "hf.co/talker/One:int8")
    page.locator(".pg:not([hidden])").get_by_role("button", name="Add Models…").click()
    dialog = page.get_by_role("dialog")
    expect(dialog.get_by_text("Transcribes speech · Whisper")).to_be_visible()
    dialog.get_by_role("button", name="Remove hf.co/talker/One:int8").click()
    dialog.get_by_role("button", name="Remove", exact=True).click()
    expect(dialog.get_by_text("Transcribes speech · Whisper")).to_have_count(0)
    assert list((tmp_path / "data" / "models" / "speech").iterdir()) == []


@pytest.mark.parametrize("width", [1440, 900, 390, 320])
def test_what_was_heard_fits_into_the_window(open_app, tmp_path, width):
    page, field = listener(open_app, tmp_path, ("One", HELLO), ("A-Model-With-Quite-A-Long-Name", OTHER),
                           viewport={"width": width, "height": 800})
    field.get_by_label("Sound", exact=True).set_input_files(talk(tmp_path))
    page.locator(".pg:not([hidden])").get_by_role("button", name="Compare").click()
    page.get_by_role("button", name="Run Both").click()
    expect(page.locator(".pg:not([hidden]) mark")).to_have_count(2)
    assert too_wide(page) == []


def test_making_pictures_says_what_is_missing(open_app, tmp_path):
    page = open_app()
    open_playground(page, "Generate Pictures")
    expect(page.get_by_text("None of your models can make pictures.")).to_be_visible()
    drawing_program.add_model(tmp_path / "data" / "models" / "pictures")
    page.reload()
    open_playground(page, "Generate Pictures")
    expect(page.get_by_text("needs the program stable-diffusion.cpp")).to_be_visible()
    page.get_by_label("Description").fill("a fox")
    expect(page.get_by_role("button", name="Run", exact=True)).to_be_disabled()
    page.get_by_role("button", name="Open Settings…").click()
    expect(page.get_by_role("dialog").get_by_role("region", name="Programs")).to_be_visible()


@pytest.mark.parametrize("width", [1440, 900, 390, 320])
def test_pictures_that_are_made_fit_into_the_window(open_app, tmp_path, width):
    names = ("One", "A-Model-With-Quite-A-Long-Name-Turbo-GGUF")
    page = painter(open_app, tmp_path, *names, viewport={"width": width, "height": 800})
    open_playground(page, "Generate Pictures")
    page.get_by_text("Portrait").click()
    page.get_by_role("group", name="Pictures").get_by_text("4").click()
    page.get_by_role("button", name="Compare").click()
    paint(page, "wait for a fox", "Run Both")
    expect(page.locator(".dr-coming").first).to_contain_text("Picture 1 of 4, step 2 of 8")
    assert too_wide(page) == []
    (tmp_path / "go").touch()
    expect(page.locator(".dr-large")).to_have_count(2)
    assert too_wide(page) == []
    assert serious_findings(page) == []
    page.get_by_title("Toggle theme").click() if width > 720 else None
    assert serious_findings(page) == [], "the other theme"


def test_without_a_model_that_detects_objects_there_is_a_way_to_add_one(open_app):
    page = open_app()
    open_playground(page, "Detect Objects")
    result = page.get_by_role("article")
    expect(result).to_contain_text("None of your models can detect objects.")
    result.get_by_role("button", name="Add Models…").click()
    expect(page.get_by_role("dialog").get_by_role("button", name="Add Your Own Model…")).to_be_visible()


def test_each_kind_of_test_keeps_its_own_input_and_goes_on(open_app, ollama):
    page = open_app()
    open_playground(page)
    page.get_by_label("What to Build").fill("write it slowly")
    page.get_by_role("button", name="Run", exact=True).click()
    expect(page.get_by_text("Writing…")).to_be_visible()
    open_playground(page, "Review Code")
    expect(page.get_by_label("Code to Review")).to_have_value("")
    page.get_by_label("Code to Review").fill("some code")
    page.get_by_role("button", name="Run", exact=True).click()
    expect(page.get_by_text("Waiting for another reply or test to finish…")).to_be_visible()
    open_playground(page)
    expect(page.get_by_label("What to Build")).to_have_value("write it slowly")
    page.get_by_role("button", name="Stop", exact=True).click()
    open_playground(page, "Review Code")
    expect(page.get_by_role("note")).to_have_count(3)
    saved = earlier_runs(page).get_by_role("button", name="some code")
    expect(saved).to_have_attribute("aria-current", "true")
    page.keyboard.press("Escape")
    open_playground(page)
    earlier_runs(page)
    expect(saved).not_to_have_attribute("aria-current", "true")
    saved.click()  # leads to the kind of test it is
    expect(page.get_by_role("heading", name="Review Code", level=1)).to_be_visible()


def test_one_model_alone_cannot_be_compared(open_app):
    page = open_app()
    open_playground(page)
    expect(page.locator(".pg .model-btn")).to_have_text("m1")  # the models have loaded
    expect(page.get_by_role("button", name="Compare")).to_be_disabled()


def earlier_runs(page):
    """The drawer on the right, which is opened if it is not open yet."""
    drawer = page.get_by_role("dialog", name="Earlier Runs")
    if not drawer.is_visible():
        page.get_by_role("button", name="Earlier Runs").click()
    return drawer


def test_the_earlier_tests_are_in_a_drawer_on_the_right(open_app, ollama):
    page = open_app()
    clock, drawer = (page.get_by_role(role, name="Earlier Runs") for role in ("button", "dialog"))
    expect(clock).to_have_count(0)  # they have nothing to do with the chats
    open_playground(page)
    clock.click()
    expect(drawer).to_contain_text("No Runs Yet")
    page.keyboard.press("Escape")
    expect(drawer).to_have_count(0)
    expect(clock).to_be_focused()

    page.get_by_label("What to Build").fill("make me a page")
    page.get_by_role("button", name="Run", exact=True).click()
    expect(page.locator("iframe")).to_be_visible()
    expect(page.get_by_role("navigation", name="Playground")).not_to_contain_text("Demo")
    clock.click()
    expect(drawer.get_by_role("group", name="Today").get_by_role("button", name="Demo")).to_contain_text(
        "Generate Code · m1")
    page.wait_for_function(SETTLED)
    box = drawer.bounding_box()
    assert box["x"] + box["width"] == 1280 and box["height"] == 800 and box["width"] < 450
    drawer.get_by_role("button", name="More").click()
    page.keyboard.press("Escape")  # closes the menu only
    expect(page.get_by_role("button", name="Delete Run")).to_have_count(0)
    expect(drawer).to_be_visible()
    page.mouse.click(400, 400)  # beside it
    expect(drawer).to_have_count(0)
    clock.click()
    drawer.get_by_role("button", name="Demo").click()
    expect(drawer).to_have_count(0)  # it does not cover the result
    clock.click()
    page.keyboard.press("Control+k")  # a new chat
    expect(page.get_by_label("Message")).to_be_visible()
    expect(drawer).to_have_count(0)


def test_the_drawer_fits_on_a_phone(open_app):
    page = open_app(viewport={"width": 320, "height": 600})
    open_playground(page)
    page.get_by_label("What to Build").fill("make me a page")
    page.get_by_role("button", name="Run", exact=True).click()
    expect(page.locator("iframe")).to_be_visible()
    drawer = earlier_runs(page)
    page.wait_for_function(SETTLED)
    expect(drawer.get_by_role("button", name="Demo")).to_be_in_viewport(ratio=1)
    expect(drawer.get_by_role("button", name="Close")).to_be_in_viewport(ratio=1)
    assert drawer.evaluate("e => e.scrollWidth <= e.clientWidth")
    assert drawer.bounding_box()["x"] >= 0
    assert too_wide(page) == []


def test_an_earlier_test_is_opened_again_with_its_results(open_app, ollama):
    ollama.models = ["m1", "m2"]
    page = open_app()
    open_playground(page)
    page.get_by_label("What to Build").fill("make me a page")
    page.get_by_label("Creativity").fill("0.9")
    page.get_by_role("button", name="Compare").click()
    page.get_by_role("button", name="Run Both").click()
    expect(page.locator("iframe")).to_have_count(2)
    expect(earlier_runs(page).get_by_role("button", name="Demo")).to_contain_text("2 Models")

    ollama.models = ["m1"]
    page.reload()
    open_playground(page)
    earlier_runs(page).get_by_role("button", name="Demo").focus()
    page.keyboard.press("Enter")
    expect(page.get_by_label("What to Build")).to_have_value("make me a page")
    expect(page.get_by_label("Creativity")).to_have_value("0.9")
    expect(result_of(page, "m1").frame_locator("iframe").get_by_text("Made by the model")).to_be_visible()
    expect(result_of(page, "m2").locator("iframe")).to_be_visible()
    expect(result_of(page, "m2")).to_contain_text("m2 is not installed, so it cannot be run again.")
    expect(page.get_by_role("button", name="Run Both")).to_be_disabled()
    assert len(ollama.asked) == 2  # nothing ran again by itself


def test_deleting_an_earlier_test_asks_first(open_app):
    page = open_app()
    open_playground(page)
    page.get_by_label("What to Build").fill("make me a page")
    page.get_by_role("button", name="Run", exact=True).click()
    run = earlier_runs(page).get_by_role("button", name="Demo")
    expect(run).to_have_attribute("aria-current", "true")
    earlier_runs(page).get_by_role("button", name="More").click()
    page.get_by_role("button", name="Delete Run").click()
    page.get_by_role("button", name="Cancel").click()
    expect(run).to_be_visible()
    page.get_by_role("button", name="Delete Run").click()
    page.get_by_role("button", name="Delete", exact=True).click()
    expect(run).to_have_count(0)
    page.reload()
    open_playground(page)
    expect(earlier_runs(page)).to_contain_text("No Runs Yet")


def test_opening_an_earlier_test_does_not_end_the_one_that_runs(open_app):
    page = open_app()
    open_playground(page)
    page.get_by_label("What to Build").fill("make me a page")
    page.get_by_role("button", name="Run", exact=True).click()
    expect(page.locator("iframe")).to_be_visible()
    page.get_by_label("What to Build").fill("write it slowly")
    page.get_by_role("button", name="Run", exact=True).click()
    expect(page.get_by_text("Writing…")).to_be_visible()
    earlier_runs(page).get_by_role("button", name="Demo").click()
    expect(page.locator(".toast")).to_contain_text("A test is running.")
    expect(page.get_by_text("Writing…")).to_be_visible()
    expect(page.get_by_label("What to Build")).to_have_value("write it slowly")


def test_the_playground_says_when_ollama_is_down(open_app):
    page = open_app(ollama_url="http://127.0.0.1:9")
    open_playground(page)
    expect(page.get_by_role("alert").filter(has_text="Can't reach Ollama")).to_be_visible()
    page.get_by_label("What to Build").fill("a clock")
    expect(page.get_by_role("button", name="Run", exact=True)).to_be_disabled()


def too_wide(page):
    """What reaches over the right edge of the window."""
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    return page.evaluate("""() => [...document.querySelectorAll('.main, .main *')]
        .filter(e => e.checkVisibility() && !e.closest('pre'))
        .filter(e => e.getBoundingClientRect().right > innerWidth + 1)
        .map(e => e.className || e.tagName)""")


@pytest.mark.parametrize("width", [1440, 1280, 900, 390, 320])
def test_the_playground_fits_into_the_window(open_app, ollama, width):
    ollama.models = ["m1", "a-model-with-quite-a-long-name:12b"]
    page = open_app(viewport={"width": width, "height": 800})
    open_playground(page)
    page.get_by_label("What to Build").fill("make me a page")
    page.get_by_role("button", name="Compare").click()
    page.get_by_role("button", name="Run Both").click()
    expect(page.locator("iframe")).to_have_count(2)
    one = page.locator(".pg-make").first.bounding_box()
    other = page.get_by_role("article").nth(1).bounding_box()
    if width > 1080:
        assert one["x"] + one["width"] + 20 <= other["x"]
    else:
        assert one["x"] == other["x"] and one["y"] + one["height"] <= other["y"], "on top of each other"
    assert too_wide(page) == []
    expect(page.locator(".pg .model-btn").first).to_be_in_viewport()  # also where it is below the input


@pytest.mark.parametrize("task", ["Review Code", "Ask About a Picture"], ids=["review", "picture"])
@pytest.mark.parametrize("width", [1440, 1280, 900, 390, 320])
def test_reviews_and_pictures_fit_into_the_window(open_app, ollama, tmp_path, task, width):
    ollama.models = ["m1", "a-model-with-quite-a-long-name:12b"]
    ollama.capabilities = ["completion", "vision"]
    page = open_app(viewport={"width": width, "height": 800})
    open_playground(page, task)
    if task == "Review Code":
        page.get_by_label("Code to Review").fill("x = '" + "long" * 60 + "'\n" * 6)
    else:
        page.get_by_label("Picture", exact=True).set_input_files(png(tmp_path))
        page.get_by_label("Question").fill("What is it?")
    page.get_by_role("button", name="Compare").click()
    page.get_by_role("button", name="Run Both").click()
    expect(page.locator(".rv nav, .pg-result .md strong")).to_have_count(2)
    one, other = (page.get_by_role("article").nth(i).bounding_box() for i in range(2))
    side_by_side = one["x"] + one["width"] + 20 <= other["x"]
    below = one["x"] == other["x"] and one["y"] + one["height"] <= other["y"]
    assert side_by_side if width > 1080 else below, (one, other)
    if task != "Review Code":
        picture = page.get_by_role("img", name="What the question is about").bounding_box()
        assert picture["y"] + picture["height"] <= one["y"] and picture["height"] < 400
        assert abs(picture["width"] / picture["height"] - 1.5) < 0.02  # not squeezed
    assert too_wide(page) == []


@pytest.mark.parametrize("width", [1440, 900, 390, 320])
def test_objects_in_pictures_fit_into_the_window(open_app, tmp_path, width):
    page = open_app(viewport={"width": width, "height": 800})
    for name in ("finder", "a-model-with-quite-a-long-name"):
        onnx_model(page, name, *((97, 50, 6, 6, i, 0.9) for i in range(3)), (50, 20, 100, 30, 0, 0.8))
    open_playground(page, "Detect Objects")
    page.get_by_label("Pictures", exact=True).set_input_files([png(tmp_path)] * 2)
    page.get_by_role("button", name="Compare").click()
    page.get_by_role("button", name="Run Both").click()
    expect(page.locator(".ob-frame")).to_have_count(16)
    for picture in page.locator(".ob-picture img").all():
        size = picture.bounding_box()
        assert abs(size["width"] / size["height"] - 1.5) < 0.02, "not squeezed"
        assert size["height"] <= 650, "whole"
    assert too_wide(page) == []


@pytest.mark.parametrize("width", [1440, 900, 390, 320])
def test_shapes_in_pictures_fit_into_the_window(open_app, tmp_path, width):
    page = open_app(viewport={"width": width, "height": 800})
    has_model(page, "shapes", object_shapes())
    has_model(page, "a-model-with-quite-a-long-name", land_and_sea())
    open_playground(page, "Outline Objects")
    page.get_by_label("Pictures", exact=True).set_input_files([png(tmp_path)] * 2)
    page.get_by_role("button", name="Compare").click()
    page.get_by_role("button", name="Run Both").click()
    expect(page.locator(".ob-frame")).to_have_count(8)
    expect(page.get_by_label("Minimum Certainty")).to_be_enabled()  # it counts for one of the two
    expect(page.get_by_role("group", name="Shares in Picture 2").get_by_role("button")).to_have_count(2)
    assert too_wide(page) == []


@pytest.mark.parametrize("width", [1440, 900, 390, 320])
def test_depth_fits_into_the_window(open_app, tmp_path, width):
    page = open_app(viewport={"width": width, "height": 800})
    for name in ("far", "a-model-with-quite-a-long-name"):
        has_model(page, name, bright_is_near())
    open_playground(page, "Estimate Depth")
    page.get_by_label("Pictures", exact=True).set_input_files([png(tmp_path)] * 2)
    page.get_by_role("button", name="Compare").click()
    page.get_by_role("button", name="Run Both").click()
    lines = page.get_by_label("Where the Depth Begins")
    expect(lines).to_have_count(4)
    lines.last.fill("20")
    expect(lines.first).to_have_value("20")  # the same place in all, to compare them
    assert too_wide(page) == []


def test_the_accent_colour_is_kept_and_stays_readable(open_app):
    page = open_app()
    new_chat = page.locator(".new-chat-btn")
    expect(new_chat).to_have_css("background-color", "rgb(122, 31, 53)")  # Burgundy, unless changed
    page.get_by_role("button", name="Settings", exact=True).click()
    page.get_by_role("button", name="Appearance").click()
    expect(page.get_by_role("radio", name="Burgundy")).to_be_checked()
    arrow = page.locator(".sidebar .logo path")
    expect(arrow).to_have_css("fill", "rgb(122, 31, 53)")
    page.get_by_text("Cobalt").click()
    expect(new_chat).to_have_css("background-color", "rgb(36, 70, 176)")
    expect(arrow).to_have_css("fill", "rgb(36, 70, 176)")
    page.reload()
    expect(new_chat).to_have_css("background-color", "rgb(36, 70, 176)")

    page.get_by_role("button", name="Settings", exact=True).click()
    page.get_by_role("button", name="Appearance").click()
    page.get_by_label("Your own colour").fill("#ffff00")  # white text on it could not be read
    expect(page.get_by_role("radio", name="Cobalt")).not_to_be_checked()
    expect(new_chat).not_to_have_css("background-color", "rgb(36, 70, 176)")
    assert serious_findings(page) == [], "yellow"
    page.get_by_text("Dark", exact=True).last.click()
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    assert serious_findings(page) == [], "yellow, dark"
    page.get_by_text("Cobalt").click()
    expect(arrow).to_have_css("fill", "rgb(36, 70, 176)")  # as in the light: what is behind it stays light


# True once every animation that ends has ended: colours are not measured mid-fade.
SETTLED = """() => document.getAnimations().filter(a => a.effect.getComputedTiming().endTime !== Infinity)
    .every(a => a.playState === 'finished')"""


def serious_findings(page):
    """What axe-core calls serious or critical."""
    page.wait_for_function(SETTLED)
    page.evaluate((FRONTEND / "node_modules" / "axe-core" / "axe.min.js").read_text())
    report = page.evaluate("() => axe.run(document, {resultTypes: ['violations']})")
    found = []
    for violation in report["violations"]:
        if violation["impact"] not in ("serious", "critical"):
            continue
        for node in violation["nodes"]:
            found.append(f"{violation['id']} at {node['target']}: {node['failureSummary']}")
    return found


def test_no_serious_accessibility_findings(open_app, tmp_path):
    page = open_app()
    onnx_model(page, "finder", *((25 * i + 25, 50, 20, 20, i, 0.9) for i in range(3)))
    has_model(page, "coast", land_and_sea())
    has_model(page, "far", bright_is_near())
    assert serious_findings(page) == [], "empty start screen"
    send(page, "make me a page")
    assert serious_findings(page) == [], "a chat"
    page.get_by_title("Toggle theme").click()
    assert serious_findings(page) == [], "a chat, dark"
    open_playground(page)
    assert serious_findings(page) == [], "the playground, dark"
    page.get_by_label("What to Build").fill("make me a page")
    page.get_by_role("button", name="Run", exact=True).click()
    expect(page.locator("iframe")).to_be_visible()
    assert serious_findings(page) == [], "a result, dark"
    page.get_by_title("Toggle Theme").click()
    assert serious_findings(page) == [], "a result"
    open_playground(page, "Review Code")
    page.get_by_label("Code to Review").fill("some code")
    page.get_by_role("button", name="Run", exact=True).click()
    expect(page.get_by_role("note")).to_have_count(3)
    page.get_by_text("Instructions", exact=True).click()
    page.get_by_text("Show the Whole Prompt").click()
    assert serious_findings(page) == [], "a review"
    open_playground(page, "Ask About a Picture")
    assert serious_findings(page) == [], "no model for pictures"
    open_playground(page, "Detect Objects")
    page.get_by_label("Pictures", exact=True).set_input_files(png(tmp_path))
    page.get_by_role("button", name="Run", exact=True).click()
    kinds = page.get_by_role("group", name="Kinds of Objects").get_by_role("button")
    expect(kinds).to_have_count(3)
    kinds.last.click()
    assert serious_findings(page) == [], "objects"
    page.get_by_title("Toggle Theme").click()
    assert serious_findings(page) == [], "objects, dark"
    open_playground(page, "Outline Objects")
    page.locator(".pg:not([hidden])").get_by_label("Pictures", exact=True).set_input_files(png(tmp_path))
    page.get_by_role("button", name="Run", exact=True).click()
    page.get_by_role("group", name="Shares").get_by_role("button").first.click()
    assert serious_findings(page) == [], "shapes, dark"
    open_playground(page, "Estimate Depth")
    page.locator(".pg:not([hidden])").get_by_label("Pictures", exact=True).set_input_files(png(tmp_path))
    page.get_by_role("button", name="Run", exact=True).click()
    expect(page.get_by_label("Where the Depth Begins")).to_be_visible()
    assert serious_findings(page) == [], "depth, dark"
    earlier_runs(page)
    assert serious_findings(page) == [], "earlier runs, dark"
    page.keyboard.press("Escape")
    page.get_by_role("group", name="Workspace").get_by_role("button", name="Chat").click()
    page.get_by_role("button", name="Settings for This Chat").click()
    expect(page.get_by_role("dialog")).to_be_visible()
    assert serious_findings(page) == [], "settings of a chat"
    page.keyboard.press("Escape")
    page.get_by_role("button", name="Settings", exact=True).click()
    expect(page.get_by_role("dialog")).to_be_visible()
    assert serious_findings(page) == [], "settings"
    page.get_by_role("button", name="Models", exact=True).click()
    page.get_by_role("button", name="Add Your Own Model…").click()
    assert serious_findings(page) == [], "models"
    page.get_by_role("button", name="Data", exact=True).click()
    assert serious_findings(page) == [], "your data"
    page.get_by_role("button", name="Appearance").click()
    assert serious_findings(page) == [], "appearance, dark"
    page.get_by_text("Light", exact=True).last.click()
    assert serious_findings(page) == [], "appearance"
