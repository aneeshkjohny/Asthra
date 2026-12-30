"""Programs that do not come with Asthra. No test reaches GitHub, and none starts such a program."""
import errno
import hashlib
import io
import json
import os
import stat
import subprocess
import threading
import zipfile
from pathlib import Path

import pytest
from conftest import running_app
from test_model_downloads import ended, jobs, until

NAME, PATH = "painter", "/painter.zip"
FILES = {"paint": b"#!/bin/sh\nexit 1\n", "lib/part.so": bytes(300_000), "licence.txt": b"MIT"}


def packed(files=FILES, link=None):
    file = io.BytesIO()
    with zipfile.ZipFile(file, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
        if link:
            entry = zipfile.ZipInfo(link)
            entry.external_attr = (stat.S_IFLNK | 0o777) << 16
            archive.writestr(entry, "/etc/passwd")
    return file.getvalue()


@pytest.fixture()
def painter(hub, monkeypatch):
    """A program for this computer. Returns a function that says what comes instead of its file."""
    from app import fetching, hugging_face, programs
    monkeypatch.setattr(fetching, "_PAUSE", 0)

    def refuse(*_, **__):
        raise AssertionError("a program was started")
    monkeypatch.setattr(subprocess, "Popen", refuse)
    monkeypatch.setattr(programs, "_lacking", lambda build: "" if build else "There is no build")

    def offer(content=None, status=200, comes=None, **build):
        content = packed() if content is None else content
        hub.answers[PATH] = (status, content if comes is None else comes)
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            unpacked = sum(e.file_size for e in archive.infolist())
        monkeypatch.setattr(programs, "_PROGRAMS", {NAME: {
            "does": "Paints", "maker": "somebody", "licence": "MIT",
            "page": "https://example.org", "version": "v2", "builds": {programs._here(): {
                "url": hugging_face.ADDRESS + PATH, "size": len(content), "unpacked": unpacked,
                "sha256": hashlib.sha256(content).hexdigest(), "starts": "paint", **build}}}})
    offer()
    return offer


def install(client):
    return client.post(f"/api/programs/{NAME}")


def shown(client):
    [program] = client.get("/api/programs").json()
    return program


def folder():
    from app import config
    return Path(config.PROGRAMS_DIR)


def left():
    """Everything that is in the folder for programs."""
    return sorted(str(p.relative_to(folder())) for p in folder().rglob("*")) if folder().exists() else []


def test_nothing_is_asked_for_before_somebody_agrees(client, hub, painter):
    assert shown(client) == {
        "name": NAME, "does": "Paints", "maker": "somebody", "licence": "MIT",
        "page": "https://example.org", "version": "v2", "installed": "", "own": "", "lacking": "",
        "size": len(packed()), "unpacked": sum(map(len, FILES.values()))}
    assert hub.asked == [] and left() == []


def test_a_program_is_downloaded_unpacked_and_removed(client, hub, painter):
    job = install(client).json()
    assert job["name"] == NAME
    done = ended(client)
    assert (done["state"], done["done"], done["total"]) == ("done", len(packed()), len(packed()))
    assert hub.asked == [PATH] and shown(client)["installed"] == "v2"
    place = folder() / NAME / "v2"
    assert {name: (place / name).read_bytes() for name in FILES} == FILES
    assert os.access(place / "paint", os.X_OK)
    assert len(left()) == 6, "and nothing beside the program"
    assert install(client).status_code == 409 and hub.asked == [PATH]

    assert client.delete(f"/api/programs/{NAME}").is_success
    assert left() == [] and shown(client)["installed"] == ""
    assert client.delete(f"/api/programs/{NAME}").status_code == 404


def test_a_new_version_takes_the_place_of_the_old_one(client, painter):
    old = folder() / NAME / "v1"
    old.mkdir(parents=True)
    (old / "paint").write_text("old")
    assert (shown(client)["installed"], shown(client)["version"]) == ("v1", "v2")
    painter(comes=b"something else")
    install(client)
    assert ended(client)["state"] == "failed" and shown(client)["installed"] == "v1"
    painter()
    install(client)
    assert ended(client)["state"] == "done" and shown(client)["installed"] == "v2" and not old.exists()


def cut_off(handler):
    handler.send_response(200)
    handler.send_header("Content-Length", str(len(packed())))
    handler.end_headers()
    handler.wfile.write(packed()[:1000])


@pytest.mark.parametrize("offer, says", [
    ({"sha256": "0" * 64}, "not the expected"),
    ({"comes": packed() + b"more"}, "not the expected"),
    ({"comes": packed()[:-1]}, "not the expected"),
    ({"comes": cut_off}, "broke off"),
    ({"status": 404}, "status 404"),
    ({"content": packed(FILES | {"../outside": b"x"})}, "something else"),
    ({"content": packed(FILES | {"lib/../../../outside": b"x"})}, "something else"),
    ({"content": packed(FILES | {"/asthra-outside": b"x"})}, "something else"),
    ({"unpacked": 5}, "something else"),
    ({"starts": "other"}, "something else"),
])
def test_what_goes_wrong_leaves_nothing_behind(client, painter, dirs, offer, says):
    painter(**offer)
    install(client)
    job = ended(client)
    assert job["state"] == "failed" and says in job["error"]
    assert left() == [] and shown(client)["installed"] == ""
    assert not [*dirs["root"].rglob("*outside*")] and not os.path.exists("/asthra-outside")


def test_github_sends_the_file_from_another_address(client, hub, painter):
    def elsewhere(handler):
        handler.send_response(302)
        handler.send_header("Location", "/storage")
        handler.send_header("Content-Length", "0")
        handler.end_headers()
    painter(comes=elsewhere)
    hub.answers["/storage"] = (200, packed())
    install(client)
    assert ended(client)["state"] == "done" and hub.asked == [PATH, "/storage"]


def test_a_download_without_an_end_is_broken_off(client, painter):
    hung_up = threading.Event()

    def endless(handler):
        handler.send_response(200)
        handler.end_headers()
        try:
            for _ in range(500):
                handler.wfile.write(bytes(1_000_000))
        except OSError:
            hung_up.set()
    painter(comes=endless)
    install(client)
    assert "not the expected" in ended(client)["error"] and left() == []
    assert hung_up.wait(5)


def test_a_link_in_the_file_is_not_followed(client, painter):
    painter(content=packed(link="lib/link"))
    install(client)
    assert ended(client)["state"] == "done"
    link = folder() / NAME / "v2" / "lib" / "link"
    assert not link.is_symlink() and link.read_text() == "/etc/passwd"


def test_a_full_disk(client, hub, painter, monkeypatch):
    from app import fetching
    from app.controllers import incoming

    def full(*_, **__):
        raise OSError(errno.ENOSPC, "No space left on device")
    monkeypatch.setattr(fetching, "open", full, raising=False)
    install(client)
    assert "not enough space" in ended(client)["error"] and left() == []
    hub.asked.clear()
    monkeypatch.setattr(incoming, "_KEEP_FREE", 1 << 60)
    assert install(client).status_code == 507 and hub.asked == []


def test_a_download_can_be_cancelled_at_any_time(client, painter, monkeypatch):
    from app import programs
    go_on, unpacking, unpacked = threading.Event(), threading.Event(), threading.Event()

    def halfway(handler):
        cut_off(handler)
        go_on.wait(20)
    painter(comes=halfway)
    job = install(client).json()
    until(lambda: jobs(client)[0]["done"])
    assert install(client).json()["id"] == job["id"]  # not twice
    assert client.delete(f"/api/models/downloads/{job['id']}").is_success
    assert left() == []
    go_on.set()

    def slow(path, folder, build):
        unpacking.set()
        threading.Event().wait(0.3)
        os.makedirs(folder)  # with those above it, as unpacking does for each file
        unpacked.set()
    monkeypatch.setattr(programs, "_unpack", slow)
    painter()
    job = install(client).json()
    assert unpacking.wait(10)
    assert client.delete(f"/api/models/downloads/{job['id']}").is_success
    unpacked.wait(5)
    assert left() == [] and shown(client)["installed"] == ""


def test_what_is_left_of_an_end_in_the_middle_is_removed(dirs):
    unfinished = dirs["data"] / "programs" / "abc.part" / "files"
    there = dirs["data"] / "programs" / NAME / "v1"
    for path in (unfinished, there):
        path.mkdir(parents=True)
    with running_app():
        assert there.exists() and not unfinished.parent.exists()


@pytest.mark.parametrize("system, machine, libc, mac, says", [
    ("Linux", "x86_64", ("glibc", "2.39"), "", ""),
    ("Linux", "x86_64", ("glibc", "2.38"), "", ""),
    ("Linux", "x86_64", ("glibc", "2.35"), "", "24.04 and Debian 13 have. Here it is glibc 2.35."),
    ("Linux", "x86_64", ("", ""), "", "something else"),
    ("Linux", "aarch64", ("glibc", "2.39"), "", "no build of it for this kind of computer (Linux aarch64)"),
    ("Darwin", "arm64", ("", ""), "26.1", ""),
    ("Darwin", "arm64", ("", ""), "16.1", ""),
    ("Darwin", "arm64", ("", ""), "15.7.3", "macOS 26.0 or newer. This is macOS 15.7.3"),
    ("Darwin", "x86_64", ("", ""), "26.1", "no build"),
    ("Windows", "AMD64", ("", ""), "", ""),
])
def test_a_computer_that_cannot_run_it_is_told_so(client, hub, monkeypatch, system, machine, libc, mac, says):
    from app import programs
    from app.services import downloads
    monkeypatch.setattr(programs.platform, "system", lambda: system)
    monkeypatch.setattr(programs.platform, "machine", lambda: machine)
    monkeypatch.setattr(programs.platform, "libc_ver", lambda: libc)
    monkeypatch.setattr(programs.platform, "mac_ver", lambda: (mac, ("", "", ""), machine))
    monkeypatch.setattr(programs, "_is_there", lambda library: True)
    monkeypatch.setattr(downloads, "program", lambda name: {"name": name})
    program = shown(client)
    assert says in program["lacking"] and bool(says) == bool(program["lacking"])
    answer = client.post("/api/programs/stable-diffusion.cpp")
    assert answer.status_code == (409 if says else 200)
    if system != "Darwin" and not says:
        monkeypatch.setattr(programs, "_is_there", lambda library: "vulkan" not in library)
        assert "vulkan" in shown(client)["lacking"]


def test_a_build_of_ones_own_is_used_instead(client, painter, hub, dirs, monkeypatch):
    from app import config
    own = dirs["root"] / "my-painter"
    monkeypatch.setattr(config, "OWN_PROGRAMS", {NAME: str(own)})
    assert shown(client)["lacking"] == f"There is no program at {own}."
    own.write_text("#!/bin/sh\n")
    assert shown(client)["lacking"], "it cannot be started"
    own.chmod(0o700)
    assert (shown(client)["own"], shown(client)["lacking"]) == (str(own), "")
    assert install(client).status_code == 409 and hub.asked == []


def test_the_libraries_are_looked_for(client):
    from app import programs
    assert not programs._is_there("libasthra-nothing.so.1")


def test_other_programs_are_not_known(client, painter, hub):
    for method in (client.post, client.delete):
        assert method("/api/programs/other").status_code == 404
        assert method("/api/programs/..%2F..").status_code in (404, 405)
    assert hub.asked == []


def test_each_file_in_the_list_is_fixed():
    programs = json.loads((Path(__file__).parents[1] / "programs.json").read_text())
    for name, program in programs.items():
        for system, build in program["builds"].items():
            where = f"{name} for {system}"
            fixed = f"{program['page']}/releases/download/{program['version']}/"
            assert build["url"].startswith(fixed), where
            assert len(bytes.fromhex(build["sha256"])) == 32, where
            assert build["size"] < build["unpacked"], where
