"""A small script in place of stable-diffusion.cpp. No test starts the real one.

It prints what the real one prints, and makes tiny pictures, or always the same tiny video. What it was given
is in asked.json beside it.
"""
import base64
import hashlib
import json
import os
import sys

# 33 frames of 52 x 30 points, 16 in a second: a red and a blue area that move.
VIDEO = base64.b64decode("""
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
""")

SCRIPT = f"#!{sys.executable}\n" + f"VIDEO = {VIDEO!r}\n" + r'''
import json, os, struct, sys, time, zlib
given = sys.argv[1:]
paired = [part for part in given if part not in ("--disable-image-metadata", "--vae-tiling")]
options = dict(zip(paired[::2], paired[1::2]))
with open(options["--prompt-file"], encoding="utf-8", newline="") as f:
    words = f.read()
here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, "asked.json"), "a", encoding="utf-8") as f:
    f.write(json.dumps({"given": given, "words": words, "folder": os.getcwd(), "pid": os.getpid()}) + "\n")
steps, count = int(options["--steps"]), int(options.get("-b", 1))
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
if options.get("-M") == "vid_gen":
    say("\n[I] sample completed in 65.11 s --- executor.cpp:22\n")
    with open(options["-o"], "wb") as f:
        f.write(VIDEO)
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


def options_of(asked):
    """What it was given for each option that takes a value."""
    paired = [part for part in asked["given"] if part not in ("--disable-image-metadata", "--vae-tiling")]
    return dict(zip(paired[::2], paired[1::2], strict=True))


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
