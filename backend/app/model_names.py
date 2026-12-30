"""The names of models, and what people paste instead: links, and commands for the terminal."""
import re
from urllib.parse import unquote, urlsplit

HUB = "hf.co/"  # what Ollama calls models on Hugging Face
_PART = r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}"
_NAME = re.compile(rf"(?:hf\.co/{_PART}/{_PART}|(?:{_PART}/)?{_PART})(?::{_PART})?")
_OWN = re.compile(rf"{_PART}(?::{_PART})?")
PLAIN = re.compile(_PART)  # can be the name of a file
_HOSTS = {"huggingface.co", "www.huggingface.co", "hf.co"}
_NO_NAME = ValueError("That is not the name or the link of a model on Hugging Face or in the Ollama library.")

# The versions that Hugging Face knows by name. Any other is asked for by the name of its file.
_KNOWN = re.compile(r"Q[458]_[01]|Q[26]_K|Q3_K_[SML]|Q[45]_K_[SM]|IQ\d_(?:XXS|XS|NL|S|M)|TQ[12]_0|B?F16|F32")
_KIND = re.compile(r"(?:^|[-._])((?:UD-)?(?:I?Q\d\w*|TQ\d\w*|BF16|F16|F32))\.gguf$", re.I)


def is_link(text: str) -> bool:
    return bool(re.match(r"(?:https?://|ollama\s)", text.strip(), re.I))


def version(file: str) -> tuple[str, str]:
    """What to call the version that is in a .gguf file, and how to ask for it."""
    file = file.rsplit("/", 1)[-1]
    kind = _KIND.search(file)
    label = kind[1] if kind else file.removesuffix(".gguf")
    return label, label.upper() if _KNOWN.fullmatch(label.upper()) else file


def _from_link(link: str) -> str:
    try:
        url = urlsplit(link)
        host = url.netloc.lower()
    except ValueError:
        raise _NO_NAME from None
    parts = [unquote(part) for part in url.path.split("/") if part]
    if host in _HOSTS and len(parts) >= 2 and parts[0] not in ("datasets", "spaces", "docs", "collections"):
        name = HUB + "/".join(parts[:2])
        if len(parts) > 4 and parts[2] in ("blob", "resolve") and parts[-1].endswith(".gguf"):
            name += ":" + version(parts[-1])[1]
        return name
    if host in ("ollama.com", "www.ollama.com") and len(parts) >= 2:
        return parts[1] if parts[0] == "library" else "/".join(parts[:2])
    raise _NO_NAME


def cleaned(text: str) -> str:
    """The name under which Ollama downloads a model, or a ValueError that says what is wrong."""
    name = re.sub(r"^ollama\s+(?:run|pull)\s+", "", text.strip(), flags=re.I)
    if is_link(name):
        name = _from_link(name)
    name = re.sub(r"^(?:www\.)?(?:huggingface\.co|hf\.co)/", HUB, name, flags=re.I)
    if not _NAME.fullmatch(name) or (name.startswith(HUB) and name.count("/") != 2):
        raise _NO_NAME
    return name


def _checked(text: str, form: re.Pattern[str]) -> str:
    name = text.strip().lower()
    if not form.fullmatch(name):
        raise ValueError("Use only letters, numbers, dots, dashes and underscores for the name.")
    return name


def plain(text: str) -> str:
    """The name for a model that Asthra keeps itself, or a ValueError."""
    return _checked(text, PLAIN)


def own(text: str) -> str:
    """The name for a model from a file of one's own that goes to Ollama, or a ValueError."""
    name = _checked(text, _OWN)
    if name.endswith((":cloud", "-cloud")):
        raise ValueError('A name that ends in "cloud" is for models that run on ollama.com.')
    return name


def full(name: str) -> str:
    """As Ollama lists it."""
    return name if ":" in name else f"{name}:latest"
