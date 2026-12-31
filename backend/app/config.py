"""Every setting of the backend, read from the environment here and nowhere else."""
import os

from . import manifest


def _number(name: str, default: int, lowest: int, highest: int) -> int:
    """A whole number from the environment, or stop and say what is wrong with it."""
    text = os.environ.get(name, "").strip()
    if not text:
        return default
    try:
        value = int(text)
    except ValueError:
        raise SystemExit(f"{name} must be a number (got {text!r})") from None
    if not lowest <= value <= highest:
        raise SystemExit(f"{name} must be between {lowest} and {highest} (got {value})")
    return value


# Path layout (this file lives at backend/app/config.py)
_APP_DIR = os.path.dirname(os.path.abspath(__file__))       # backend/app
BACKEND_DIR = os.path.dirname(_APP_DIR)                     # backend/
PROJECT_ROOT = os.path.dirname(BACKEND_DIR)                 # project root

# Where the database and uploads live. Overridable so tests never touch real data.
DATA_DIR = os.environ.get("ASTHRA_DATA_DIR", BACKEND_DIR)
DB_PATH = os.path.join(DATA_DIR, "asthra.db")
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
ONNX_DIR = os.path.join(DATA_DIR, "models")  # made when the first model is added
PICTURE_MODELS_DIR = os.path.join(ONNX_DIR, "pictures")  # those that make pictures and video, the same
SPEECH_MODELS_DIR = os.path.join(ONNX_DIR, "speech")
PROGRAMS_DIR = os.path.join(DATA_DIR, "programs")  # made when the first one is downloaded
# Project-scoped files (Phase 4) live under their own subfolder, per project.
PROJECT_UPLOAD_DIR = os.path.join(UPLOAD_DIR, "projects")
DIST_DIR = os.environ.get("ASTHRA_DIST_DIR", os.path.join(PROJECT_ROOT, "frontend", "dist"))

# Network / runtime (all overridable per-machine via env vars)
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
PORT = _number("ASTHRA_PORT", 8787, 1, 65535)
# Loopback only: there is no authentication, so other addresses are refused at startup.
HOST = os.environ.get("ASTHRA_HOST", "127.0.0.1")

# Limits (overridable per-machine via env var, in megabytes)
MAX_UPLOAD_MB = _number("ASTHRA_MAX_UPLOAD_MB", 100, 1, 102_400)
MAX_UPLOAD = MAX_UPLOAD_MB * 1024 * 1024
MAX_FILE_CHARS = _number("ASTHRA_MAX_FILE_CHARS", 2_000_000, 1, 50_000_000)  # read from each file

# In characters: a longer file, or files of a project that are longer together, are not given to the
# model whole. It gets the parts that match the question.
MAX_EXTRACT_CHARS = _number("ASTHRA_MAX_EXTRACT_CHARS", 20_000, 1, 10_000_000)
PROJECT_DOCS_LIMIT = _number("ASTHRA_PROJECT_DOCS_LIMIT", 120_000, 0, 10_000_000)

# How many tokens a model gets to read and write at once. 0: what models.json says for each model.
CONTEXT_WINDOW = _number("ASTHRA_CONTEXT_WINDOW", 0, 0, 10_000_000)

# How many replies are written at the same time. The others wait: together they need more memory
# than most computers have, and all of them would become slow.
MAX_GENERATIONS = _number("ASTHRA_MAX_GENERATIONS", 1, 1, 100)

# Scanned PDF pages: the local model that reads them, and how many are read per file.
OCR_MODEL = os.environ.get("ASTHRA_OCR_MODEL", manifest.OCR_MODEL)
MAX_OCR_PAGES = _number("ASTHRA_MAX_OCR_PAGES", 6, 0, 1000)

# Chats not updated for this many days are removed at startup. 0 keeps them until you delete them.
RETENTION_DAYS = _number("ASTHRA_RETENTION_DAYS", 0, 0, 36_500)

# The `python` tool runs model-written code with your user account. Off unless you opt in.
ENABLE_PYTHON_TOOL = os.environ.get("ASTHRA_ENABLE_PYTHON_TOOL") == "1"

# Cloud models send your chats and files to ollama.com. Hidden unless you opt in.
ALLOW_CLOUD_MODELS = os.environ.get("ASTHRA_ALLOW_CLOUD_MODELS") == "1"

# In °C: when the graphics card is this hot, a program that makes pictures or video is halted until it is
# cooler. 0: never.
MAX_GPU_TEMPERATURE = _number("ASTHRA_MAX_GPU_TEMPERATURE", 84, 0, 120)

# Programs that you have built yourself, for computers that the published builds do not run on.
OWN_PROGRAMS = {"stable-diffusion.cpp": os.environ.get("ASTHRA_SD_CLI", "")}

# How much the server logs: DEBUG, INFO, WARNING or ERROR.
LOG_LEVEL = os.environ.get("ASTHRA_LOG_LEVEL", "INFO")

# Skills (Phase 3): instruction bundles. Each skill is a folder with instruction.md
# or a single .md file under this directory (see skills/).
SKILLS_DIR = os.environ.get("ASTHRA_SKILLS_DIR", os.path.join(PROJECT_ROOT, "skills"))

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(PROJECT_UPLOAD_DIR, exist_ok=True)
