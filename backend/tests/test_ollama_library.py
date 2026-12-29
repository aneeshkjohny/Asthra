"""What the Ollama library says about a model, before it is downloaded."""
import pytest
from test_hugging_face import find

MODEL = "/v2/library/some/manifests/7b"


def layer(kind, size, digest="sha256:x"):
    return {"mediaType": f"application/vnd.ollama.image.{kind}", "size": size, "digest": digest}


def test_a_model_in_the_library(client, hub):
    hub.answers = {
        MODEL: (200, {"config": {"digest": "sha256:c"}, "layers": [
            layer("model", 7000), layer("projector", 200), layer("template", 9, "sha256:t")]}),
        "/v2/library/some/blobs/sha256:c": (200, {"model_type": "7.2B"}),
        "/v2/library/some/blobs/sha256:t": (200, b"{{ if .Tools }}{{ .Thinking }}")}
    assert find(client, "some:7b").json() == {"repo": None, "models": [], "named": {
        "name": "some:7b", "size": 7209, "parameter_size": "7.2B", "tests": "",
        "capabilities": ["completion", "vision", "tools", "thinking"]}}


def test_every_way_to_write_a_name_leads_to_the_library(client, hub):
    for text in ("some:7b", "ollama run some:7b", "https://ollama.com/library/some:7b"):
        find(client, text)
    find(client, "https://ollama.com/library/some")
    find(client, "me/some:7b")
    assert hub.asked == [MODEL] * 3 + ["/v2/library/some/manifests/latest", "/v2/me/some/manifests/7b"]


def test_what_asthra_knows_about_a_model_counts(client, hub):
    hub.answers["*"] = (200, {"config": {"digest": "sha256:c"}, "layers": [layer("model", 7000)]})
    named = find(client, "llama3.2:3b").json()["named"]
    assert named["capabilities"] == ["completion", "tools"] and named["tests"] == "38 of 45"


def test_a_newer_model_does_not_say_what_it_can_do(client, hub):
    """Its abilities are part of Ollama, and only known when it is installed."""
    hub.answers = {MODEL: (200, {"config": {"digest": "sha256:c"}, "layers": [layer("model", 7000)]}),
                       "/v2/library/some/blobs/sha256:c": (200, {"model_type": "7.2B", "parser": "some"})}
    assert find(client, "some:7b").json()["named"]["capabilities"] == []


def test_a_name_that_the_library_does_not_have(client, hub):
    response = find(client, "some:7b")
    assert response.status_code == 502 and "library has no" in response.json()["detail"]


@pytest.mark.parametrize("answer", [(500, {}), (200, []), (200, {"layers": [1]}), (200, b"<html>")])
def test_ollama_can_still_try_when_the_library_does_not_answer(client, hub, answer):
    hub.answers["*"] = answer
    assert find(client, "me/some:7b").json()["named"] == {
        "name": "me/some:7b", "size": 0, "parameter_size": "", "capabilities": [], "tests": ""}
