"""A small script in place of stable-diffusion.cpp. No test starts the real one.

It prints what the real one prints, and makes tiny pictures. What it was given is in asked.json beside it.
"""
import hashlib
import json
import os
import sys

SCRIPT = f"#!{sys.executable}\n" + r'''
import json, os, struct, sys, time, zlib
given = sys.argv[1:]
options = dict(zip(given[::2], given[1::2]))
if "--disable-image-metadata" in given:
    at = given.index("--disable-image-metadata")
    options = dict(zip((given[:at] + given[at + 1:])[::2], (given[:at] + given[at + 1:])[1::2]))
with open(options["--prompt-file"], encoding="utf-8", newline="") as f:
    words = f.read()
here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, "asked.json"), "a", encoding="utf-8") as f:
    f.write(json.dumps({"given": given, "words": words, "folder": os.getcwd(), "pid": os.getpid()}) + "\n")
steps, count = int(options["--steps"]), int(options["-b"])
say = lambda text: (sys.stdout.write(text), sys.stdout.flush())

def wait_for(name):
    end = time.time() + 20
    while not os.path.exists(os.path.join(here, name)) and time.time() < end:
        time.sleep(0.01)

say("\r  |=====>     |  8/8 - 113.94MB/s\x1b[K\n[I] loading tensors completed --- model_loader.cpp:1602\n")
sys.stdout.buffer.write(b"\xff\xfe a line that nobody understands 3/x -\n")
say("| 1/99 - 2.00it/s\r")
for picture in range(count):
    for step in range(1, steps + 1):
        say(f"\r  |==>        | {step}/{steps} -   2.39it/s - ETA 00:29\x1b[K")
        if step == 2 and "wait" in words:
            wait_for("go")
        if step == 2 and "break" in words:
            say("\n[E] not enough memory for this --- ggml.cpp:7\n")
            sys.exit(1)
if "nothing" in words:
    sys.exit(0)
chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(
    ">I", zlib.crc32(kind + data))
width, height = int(options["-W"]) // 16, int(options["-H"]) // 16
for picture in range(count):
    colour = bytes([(int(options["-s"]) + picture) % 256, 90, 160])
    with open(options["-o"] % picture, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress((b"\0" + colour * width) * height)) + chunk(b"IEND", b""))
'''


def write(folder):
    """Put it into this folder. Gives its path."""
    path = os.path.join(folder, "sd-cli")
    with open(path, "w", encoding="utf-8") as f:
        f.write(SCRIPT)
    os.chmod(path, 0o700)
    return path


def asked(folder):
    """What it was given, each time."""
    path = os.path.join(folder, "asked.json")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.endswith("\n")]


def add_model(folder, name="hf.co/painter/One:one.gguf", kind="Z-Image", without=""):
    """A model of this kind, as if it had been downloaded to this folder, except for one of its files."""
    with open(os.path.join(os.path.dirname(__file__), "..", "picture_kinds.json"), encoding="utf-8") as f:
        about = json.load(f)["kinds"][kind]
    file = name.split(":")[1]
    needed = {about["option"]: file} | {option: f"{option.strip('-')}-of-{file}" for option in about["files"]}
    files = {option: {"url": f"https://example.org/{file}", "size": 4,
                      "sha256": hashlib.sha256(file.encode()).hexdigest()} for option, file in needed.items()}
    os.makedirs(folder, exist_ok=True)
    for option, file in files.items():
        if option != without:
            with open(os.path.join(folder, f"{file['sha256'][:12]}-{needed[option]}"), "wb") as f:
                f.write(b"made")
    note = name.replace("/", "--").replace(":", "--") + ".json"
    with open(os.path.join(folder, note), "w", encoding="utf-8") as f:
        json.dump({"name": name, "kind": kind, "licence": "mit", "files": files}, f)
    return name
