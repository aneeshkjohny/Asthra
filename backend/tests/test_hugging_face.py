"""Finding models on Hugging Face. Nothing is asked there unless somebody searches."""
import json
import re

import pytest

GB = 1_000_000_000
REPO = "/api/models/someone/Some-GGUF?blobs=true"
SCORES = "/api/models/maker/Some?expand%5B%5D=evalResults"


def find(client, text):
    return client.get("/api/models/find", params={"q": text})


def test_words_are_searched_among_the_models_that_ollama_can_use(client, hub):
    hub.answers["*"] = (200, [
        {"id": "a/Coder-GGUF", "downloads": 1200, "likes": 3, "gated": False,
         "pipeline_tag": "text-generation", "siblings": [{"rfilename": "mmproj-F16.gguf"}],
         "gguf": {"total": 30_532_122_624, "context_length": 262_144,
                  "chat_template": "{% if tools %}{{ tools }}{% endif %}<think>"}},
        {"id": "b/Other-GGUF", "downloads": 7, "gated": "manual"}, {"odd": 1}])
    assert find(client, "qwen coder").json() == {"named": None, "repo": None, "models": [
        {"id": "a/Coder-GGUF", "downloads": 1200, "likes": 3, "restricted": False,
         "parameters": 30_532_122_624, "context": 262_144,
         "capabilities": ["completion", "vision", "tools", "thinking"]},
        {"id": "b/Other-GGUF", "downloads": 7, "likes": 0, "restricted": True, "parameters": 0,
         "context": 0, "capabilities": ["completion"]}]}
    assert sorted(re.findall("(?:apps|filter)=[a-z-]+", " ".join(hub.asked))) == [
        "apps=ollama", "filter=onnx", "filter=text-to-image", "filter=text-to-video"]
    assert all("search=qwen+coder" in asked for asked in hub.asked)


def test_models_for_pictures_and_video_are_found_as_well(client, hub):
    def answer(handler):
        found = [{"id": "a/Text-GGUF", "downloads": 50, "pipeline_tag": "text-generation"}]
        if "filter=text-to-image" in handler.path:
            file = [{"rfilename": "x.safetensors"}]
            found = [
                {"id": "a/Painter", "downloads": 90, "pipeline_tag": "image-to-image", "siblings": file},
                {"id": "a/Untold", "downloads": 80, "tags": ["text-to-image"], "siblings": file},
                {"id": "a/Parts", "downloads": 70, "pipeline_tag": "text-to-image",
                 "siblings": [{"rfilename": "unet/model.safetensors"}, {"rfilename": "x_lora.safetensors"}]}]
        elif "filter=text-to-video" in handler.path:
            found = [{"id": "a/Filmer", "downloads": 20, "pipeline_tag": "text-to-video", "siblings": [
                {"rfilename": "y.gguf"}], "gguf": {"total": 5, "architecture": "wan"}}]
        else:  # its publisher did not say what it is for, but its file does
            found.append({"id": "a/Quiet-GGUF", "downloads": 10, "siblings": [{"rfilename": "z.gguf"}],
                          "gguf": {"total": 5, "architecture": "sdxl", "context_length": 77}})
        body = json.dumps(found).encode()
        handler.send_response(200)
        handler.send_header("Content-Length", str(len(body)))
        handler.end_headers()
        handler.wfile.write(body)
    hub.answers["*"] = (200, answer)
    assert [(m["id"], m["capabilities"]) for m in find(client, "something").json()["models"]] == [
        ("a/Painter", ["pictures"]), ("a/Untold", ["pictures"]), ("a/Text-GGUF", ["completion"]),
        ("a/Filmer", ["video"]), ("a/Quiet-GGUF", ["pictures"])]


def test_a_link_shows_the_versions_that_can_be_downloaded(client, hub):
    files = {"README.md": 1, "Some-Q4_K_M.gguf": 5 * GB, "Some-Q8_0.gguf": 9 * GB, "Some-Q4_K_L.gguf": 6 * GB,
             "mmproj-F16.gguf": GB, "Some-BF16-00001-of-00002.gguf": 9 * GB,
             "Some-BF16-00002-of-00002.gguf": 9 * GB, "x/Some-odd.gguf": GB,
             "Some-Q2_K.gguf": 3 * GB, "Some.imatrix.gguf": 1}
    hub.answers[REPO] = (200, {
        "id": "someone/Some-GGUF", "gated": False, "cardData": {"license": "apache-2.0"}, "likes": 5,
        "gguf": {"total": 8_000_000_000, "context_length": 4096, "chat_template": "{{ messages }}"},
        "siblings": [{"rfilename": name, "size": size} for name, size in files.items()]})
    found = find(client, "https://huggingface.co/someone/Some-GGUF").json()
    assert (found["named"], found["models"]) == (None, [])
    name = "hf.co/someone/Some-GGUF"
    assert found["repo"] == {
        "id": "someone/Some-GGUF", "licence": "apache-2.0", "restricted": False, "split": 1,
        "downloads": 0, "likes": 5, "parameters": 8_000_000_000, "context": 4096,
        "capabilities": ["completion", "vision"], "scores": [], "scores_of": "", "pictures": None,
        "speech": False,
        "versions": [
            # With the file for reading pictures, which Ollama downloads as well.
            {"name": f"{name}:Q2_K", "label": "Q2_K", "size": 4 * GB, "balanced": False},
            {"name": f"{name}:Q4_K_M", "label": "Q4_K_M", "size": 6 * GB, "balanced": True},
            # Not a kind that Hugging Face knows by its name, but it knows its files.
            {"name": f"{name}:Some-Q4_K_L.gguf", "label": "Q4_K_L", "size": 7 * GB, "balanced": False},
            {"name": f"{name}:Q8_0", "label": "Q8_0", "size": 10 * GB, "balanced": False}]}


def test_a_version_that_is_also_there_in_parts_is_asked_for_by_its_file(client, hub):
    """Hugging Face takes the short name for the parts, which Ollama cannot download."""
    files = ["some-q2_k.gguf", "some-q4_k_m.gguf",
             "some-q4_k_m-00001-of-00002.gguf", "some-q4_k_m-00002-of-00002.gguf",
             "some-q8_0-00001-of-00002.gguf", "some-q8_0-00002-of-00002.gguf"]
    hub.answers[REPO] = (200, {"id": "someone/Some-GGUF", "siblings": [
        {"rfilename": name, "size": size} for size, name in enumerate(files, 1)]})
    repo = find(client, "hf.co/someone/Some-GGUF").json()["repo"]
    assert [(v["name"], v["label"], v["balanced"]) for v in repo["versions"]] == [
        ("hf.co/someone/Some-GGUF:Q2_K", "q2_k", False),
        ("hf.co/someone/Some-GGUF:some-q4_k_m.gguf", "q4_k_m", True)]
    assert repo["split"] == 1  # Q8_0, which is only there in parts


def test_a_model_that_is_not_public_can_be_tried_with_its_version(client, hub):
    """Ollama has a key that its owner can give to Hugging Face. Asthra has none, so it cannot look."""
    private = "hf.co/me/my-model:Q4_K_M"
    hub.answers["*"] = (401, {"error": "Invalid username or password."})
    assert find(client, private).json()["named"]["name"] == private
    assert find(client, "hf.co/me/my-model").status_code == 502
    hub.answers["*"] = (200, {"id": "me/my-model", "gated": "manual", "siblings": []})
    assert find(client, private).json()["named"]["name"] == private
    assert find(client, "hf.co/me/my-model").json()["repo"]["restricted"] is True
    hub.answers["*"] = (500, {})
    assert find(client, private).status_code == 502


def test_the_usual_version_is_found_under_the_names_of_other_publishers(client, hub):
    hub.answers[REPO] = (200, {"id": "someone/Some-GGUF", "siblings": [
        {"rfilename": f"Some-{kind}.gguf", "size": size} for kind, size in
        (("UD-Q3_K_M", 3), ("UD-Q4_K_S", 4), ("UD-Q4_K_M", 5), ("Q8_0", 9))]})
    versions = find(client, "hf.co/someone/Some-GGUF").json()["repo"]["versions"]
    assert [v["label"] for v in versions if v["balanced"]] == ["UD-Q4_K_M"]


@pytest.mark.parametrize("model, can", [
    ({"gguf": {"chat_template": "{% for t in message.tool_calls %}"}}, ["completion", "tools"]),
    ({"gguf": {"chat_template": "{% if enable_thinking %}"}}, ["completion", "thinking"]),
    ({"gguf": {"chat_template": "{# toolset #}"}}, ["completion"]),
    ({"pipeline_tag": "feature-extraction"}, ["embedding"]),
    ({"gguf": "odd", "siblings": None}, ["completion"]),
])
def test_what_a_model_can_do_is_read_as_ollama_does(client, hub, model, can):
    hub.answers["*"] = (200, [{"id": "a/b", **model}])
    assert find(client, "some words").json()["models"][0]["capabilities"] == can


def result(benchmark, value, url="https://example.org/card", **more):
    return {"data": {"dataset": {"id": benchmark, "task_id": "x"}, "value": value,
                     "source": {"url": url, "name": "Model card"}}, **more}


def quantized(relation="quantized"):
    return {"id": "someone/Some-GGUF", "siblings": [{"rfilename": "Some-Q4_K_M.gguf", "size": GB}],
            "tags": ["gguf", "base_model:maker/Some", f"base_model:{relation}:maker/Some"]}


def test_the_scores_of_the_original_are_shown(client, hub):
    hub.answers[REPO] = (200, quantized())
    hub.answers[SCORES] = (200, {"id": "maker/Some", "evalResults": [
        {"error": "Invalid input"}, result("someone/unknown-bench", 99), result("openai/gsm8k", "high"),
        result("SWE-bench/SWE-bench_Verified", 70.64), result("Idavidrein/gpqa", 89.2, "javascript:alert(1)"),
        result("Idavidrein/gpqa", 12)]})
    repo = find(client, "hf.co/someone/Some-GGUF").json()["repo"]
    assert repo["scores_of"] == "maker/Some"
    assert [(s["name"], s["value"], s["source"]) for s in repo["scores"]] == [
        ("GPQA Diamond", 89.2, ""), ("SWE-bench Verified", 70.6, "https://example.org/card")]


def test_a_model_that_was_trained_further_does_not_get_the_scores_of_the_original(client, hub):
    hub.answers[REPO] = (200, quantized("finetune"))
    hub.answers[SCORES] = (200, {"evalResults": [result("Idavidrein/gpqa", 89.2)]})
    assert find(client, "hf.co/someone/Some-GGUF").json()["repo"]["scores"] == []
    assert SCORES not in hub.asked


@pytest.mark.parametrize("answer", [
    (500, {}), (200, {}), (200, []), (200, {"evalResults": [1, {"data": {}}]})])
def test_a_model_is_shown_without_scores_if_there_are_none(client, hub, answer):
    hub.answers[REPO] = (200, quantized())
    hub.answers[SCORES] = answer
    repo = find(client, "hf.co/someone/Some-GGUF").json()["repo"]
    assert repo["scores"] == [] and len(repo["versions"]) == 1


@pytest.mark.parametrize("status, says", [
    (401, "not public"), (404, "not public"), (500, "500"), (429, "later")])
def test_a_refusal_is_explained(client, hub, status, says):
    hub.answers[REPO] = (status, {"error": "Invalid username or password."})
    answer = find(client, "hf.co/someone/Some-GGUF")
    assert answer.status_code == 502 and says in answer.json()["detail"]


def test_no_connection_is_explained(client, monkeypatch):
    from app import hugging_face
    monkeypatch.setattr(hugging_face, "ADDRESS", "http://127.0.0.1:1")
    answer = find(client, "qwen")
    assert answer.status_code == 502 and "internet" in answer.json()["detail"]


def test_nothing_is_asked_without_a_search(client, hub):
    client.get("/api/models")
    client.get("/api/models/suggested")
    client.get("/api/health")
    assert find(client, "  ").status_code == 422
    assert find(client, "https://evil.example/a/b").status_code == 422
    assert hub.asked == []
