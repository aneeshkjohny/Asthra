"""What the computer has that models run on: its memory, and its graphics cards.

Ollama does not tell. Of another computer nothing is known.
"""
import ctypes
import glob
import os
import platform
import shutil
import subprocess
from typing import Any

from . import model_server

_CARDS = "/sys/class/drm/card*"  # where Linux tells about those from AMD
_BUILT_IN = 2 * 1024 ** 3  # bytes. One with less is part of the processor, and Ollama does not use it


def _nvidia_smi(what: str = "name,memory.total") -> str:
    tool = shutil.which("nvidia-smi")  # comes with the driver
    if not tool:
        return ""
    try:
        return subprocess.run([tool, f"--query-gpu={what}",  # noqa: S603 - always the same command
                               "--format=csv,noheader,nounits"],
                              capture_output=True, text=True, timeout=10, check=True).stdout
    except (OSError, subprocess.SubprocessError, UnicodeDecodeError):
        return ""  # its driver does not work: then Ollama cannot use the card either


def _is_apple() -> bool:
    return platform.system() == "Darwin" and platform.machine() == "arm64"


def _memory() -> int:
    if os.name != "nt":
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    kilobytes = ctypes.c_ulonglong()
    ctypes.windll.kernel32.GetPhysicallyInstalledSystemMemory(ctypes.byref(kilobytes))  # type: ignore[attr-defined]
    return kilobytes.value * 1024


def _cards() -> list[dict[str, Any]]:
    cards = []
    for line in _nvidia_smi().splitlines():
        name, _, megabytes = line.rpartition(",")
        if megabytes.strip().isdecimal():
            cards.append({"name": name.strip(), "memory": int(megabytes) * 1024 ** 2})
    for card in sorted(glob.glob(_CARDS)):
        try:
            with open(os.path.join(card, "device", "mem_info_vram_total"), encoding="ascii") as file:
                size = int(file.read())
        except (OSError, ValueError):
            continue
        if size >= _BUILT_IN:
            cards.append({"name": "AMD graphics card", "memory": size})
    return cards


def temperature() -> int | None:
    """Of the hottest graphics card, in °C. Only known of those from NVIDIA."""
    degrees = [int(line) for line in _nvidia_smi("temperature.gpu").split() if line.isdecimal()]
    return max(degrees, default=None)


def about(of_ollama: bool = True) -> dict[str, Any]:
    """Of the computer that Ollama is on, or of this one.

    `shared`: the graphics part uses the memory of the computer, as on a Mac."""
    if of_ollama and not model_server.on_this_computer(model_server.url()):
        return {"here": False, "memory": 0, "cards": [], "shared": False}
    shared = _is_apple()
    return {"here": True, "memory": _memory(), "cards": [] if shared else _cards(), "shared": shared}
