"""Central configuration / settings for the Asthra backend."""
import os

# Path layout (this file lives at backend/app/config.py)
_APP_DIR = os.path.dirname(os.path.abspath(__file__))       # backend/app
BACKEND_DIR = os.path.dirname(_APP_DIR)                     # backend/
PROJECT_ROOT = os.path.dirname(BACKEND_DIR)                 # project root

# Where the database and uploads live. Overridable so tests never touch real data.
DATA_DIR = os.environ.get("ASTHRA_DATA_DIR", BACKEND_DIR)
DB_PATH = os.path.join(DATA_DIR, "asthra.db")
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
# Project-scoped files (Phase 4) live under their own subfolder, per project.
PROJECT_UPLOAD_DIR = os.path.join(UPLOAD_DIR, "projects")
DIST_DIR = os.environ.get("ASTHRA_DIST_DIR", os.path.join(PROJECT_ROOT, "frontend", "dist"))

# Network / runtime (all overridable per-machine via env vars)
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
PORT = int(os.environ.get("ASTHRA_PORT", "8787"))
# Loopback only: there is no authentication, so other addresses are refused at startup.
HOST = os.environ.get("ASTHRA_HOST", "127.0.0.1")

# Limits (overridable per-machine via env var, in megabytes)
MAX_UPLOAD_MB = int(os.environ.get("ASTHRA_MAX_UPLOAD_MB", "100"))
MAX_UPLOAD = MAX_UPLOAD_MB * 1024 * 1024

# The `python` tool runs model-written code with your user account. Off unless you opt in.
ENABLE_PYTHON_TOOL = os.environ.get("ASTHRA_ENABLE_PYTHON_TOOL") == "1"

# Cloud models send your chats and files to ollama.com. Hidden unless you opt in.
ALLOW_CLOUD_MODELS = os.environ.get("ASTHRA_ALLOW_CLOUD_MODELS") == "1"

# How much the server logs: DEBUG, INFO, WARNING or ERROR.
LOG_LEVEL = os.environ.get("ASTHRA_LOG_LEVEL", "INFO")

# Skills (Phase 3): instruction bundles. Each skill is a folder with instruction.md
# or a single .md file under this directory (see skills/).
SKILLS_DIR = os.environ.get("ASTHRA_SKILLS_DIR", os.path.join(PROJECT_ROOT, "skills"))

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(PROJECT_UPLOAD_DIR, exist_ok=True)
