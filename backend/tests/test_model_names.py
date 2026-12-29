"""What people type or paste to get a model."""
import pytest


@pytest.mark.parametrize("text, name", [
    ("llama3.2", "llama3.2"),
    (" gemma4:12b ", "gemma4:12b"),
    ("ollama run gemma4:12b", "gemma4:12b"),
    ("ollama pull hf.co/someone/Some.Model-GGUF:Q4_K_M", "hf.co/someone/Some.Model-GGUF:Q4_K_M"),
    ("https://ollama.com/library/qwen3.8", "qwen3.8"),
    ("https://ollama.com/library/qwen3.8:27b", "qwen3.8:27b"),
    ("https://ollama.com/someone/thing/tags", "someone/thing"),
    ("huggingface.co/someone/Some-GGUF", "hf.co/someone/Some-GGUF"),
    ("https://huggingface.co/someone/Some-GGUF/tree/main?library=x#top", "hf.co/someone/Some-GGUF"),
    ("https://huggingface.co/a/Some-GGUF/blob/main/Some-Q5_K_M.gguf", "hf.co/a/Some-GGUF:Q5_K_M"),
    ("https://hf.co/a/Some-GGUF/resolve/main/odd.gguf?download=true", "hf.co/a/Some-GGUF:odd.gguf"),
])
def test_names_and_links_are_understood(client, text, name):
    from app import model_names
    assert model_names.cleaned(text) == name


@pytest.mark.parametrize("text", [
    "", "two words", "https://evil.example/a/b", "evil.example/a/b", "http://127.0.0.1:11434/a/b", "../etc",
    "https://huggingface.co/datasets/a/b", "https://huggingface.co/someone", "hf.co/a", "a/b/c:d", "x:y:z",
    "https://huggingface.co@evil.example/a/b", "-x", "a" * 200, "a\nb",
])
def test_everything_else_is_refused(client, text):
    from app import model_names
    with pytest.raises(ValueError, match="[a-z]"):
        model_names.cleaned(text)
