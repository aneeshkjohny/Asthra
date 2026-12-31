"""What Asthra knows about the computer that the models run on."""
import os

import pytest

GB = 1024 ** 3


@pytest.fixture()
def device(client, monkeypatch, tmp_path):
    from app import device
    monkeypatch.setattr(device, "_CARDS", str(tmp_path / "card*"))
    monkeypatch.setattr(device, "_nvidia_smi", lambda: "")
    monkeypatch.setattr(device, "_is_apple", lambda: False)
    monkeypatch.setattr(device, "_memory", lambda: 16 * GB)
    return device


def about(client):
    return client.get("/api/models/device").json()


def test_a_computer_without_a_graphics_card(client, device):
    assert about(client) == {"here": True, "memory": 16 * GB, "cards": [], "shared": False}


def test_graphics_cards_from_nvidia(client, device, monkeypatch):
    monkeypatch.setattr(device, "_nvidia_smi",
                        lambda: "NVIDIA RTX A5000, 24564\nOdd, [N/A]\n\nTesla, X1, 8192\n")
    assert about(client)["cards"] == [{"name": "NVIDIA RTX A5000", "memory": 24564 * 1024 ** 2},
                                      {"name": "Tesla, X1", "memory": 8 * GB}]


def test_graphics_cards_from_amd(client, device, tmp_path):
    built_in = 512 * 1024 ** 2
    for card, size in (("card0", built_in), ("card1", 16 * GB), ("card2", "odd")):
        (tmp_path / card / "device").mkdir(parents=True)
        (tmp_path / card / "device" / "mem_info_vram_total").write_text(f"{size}\n")
    assert about(client)["cards"] == [{"name": "AMD graphics card", "memory": 16 * GB}]


def test_a_mac_shares_its_memory(client, device, monkeypatch):
    monkeypatch.setattr(device, "_is_apple", lambda: True)
    assert about(client) == {"here": True, "memory": 16 * GB, "cards": [], "shared": True}


def test_another_computer_cannot_be_looked_at(client, device, monkeypatch):
    from app import model_server
    monkeypatch.setattr(model_server, "url", lambda: "http://192.168.1.7:11434")
    assert about(client) == {"here": False, "memory": 0, "cards": [], "shared": False}


def test_this_computer_can_be_asked_for_wherever_ollama_is(client, device, monkeypatch):
    monkeypatch.setattr(device.model_server, "url", lambda: "http://10.0.0.5:11434")
    assert client.get("/api/models/device", params={"this": True}).json()["memory"] == 16 * GB


def test_the_real_memory_is_read(client):
    from app import device
    assert device._memory() > GB / 2


@pytest.mark.skipif(os.name == "nt", reason="needs a shell script")
@pytest.mark.parametrize("script, says", [
    ("echo 'Card, 1024'", "Card, 1024\n"), ("echo broken; exit 9", ""), (None, "")])
def test_a_tool_that_is_missing_or_fails_means_no_card(client, monkeypatch, tmp_path, script, says):
    from app import device
    if script:
        (tmp_path / "nvidia-smi").write_text(f"#!/bin/sh\n{script}\n")
        (tmp_path / "nvidia-smi").chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    assert device._nvidia_smi() == says


@pytest.mark.parametrize("says, degrees", [("61\n", 61), ("40\n83\n", 83), ("[N/A]\n", None), ("", None)])
def test_the_temperature_is_that_of_the_hottest_card(client, monkeypatch, says, degrees):
    from app import device
    monkeypatch.setattr(device, "_nvidia_smi", lambda what: says if what == "temperature.gpu" else "")
    assert device.temperature() == degrees
