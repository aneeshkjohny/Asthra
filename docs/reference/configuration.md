# Configuration

Asthra needs no configuration. These environment variables change how it works. They count from the next start:

```bash
ASTHRA_PORT=8790 ASTHRA_RETENTION_DAYS=90 ./start.sh
```

## Network and Folders

| Variable | Default | What it does |
|---|---|---|
| `OLLAMA_URL` | `http://localhost:11434` | Where Ollama is. An address saved in **Settings → Models**, under **Model Server**, comes first |
| `ASTHRA_PORT` | `8787` | The port of Asthra |
| `ASTHRA_HOST` | `127.0.0.1` | The address it listens on. Only this computer is allowed, because there are no passwords |
| `ASTHRA_DATA_DIR` | `backend/` | Where the database, files, models and programs are kept |
| `ASTHRA_SKILLS_DIR` | `skills/` | Where skills are kept |
| `ASTHRA_DIST_DIR` | `frontend/dist/` | Where the built page is |

## Models

| Variable | Default | What it does |
|---|---|---|
| `ASTHRA_CONTEXT_WINDOW` | For each model, in `backend/models.json`, or 8192 | How many tokens a model reads and writes at once. More needs more memory |
| `ASTHRA_MAX_GENERATIONS` | `1` | How many replies are written at the same time. Each needs memory of its own |
| `ASTHRA_OCR_MODEL` | `glm-ocr` | The model that reads scanned pages |
| `ASTHRA_SD_CLI` | | Your own build of `sd-cli` from stable-diffusion.cpp, instead of a downloaded one |
| `ASTHRA_MAX_GPU_TEMPERATURE` | `84` | At how many °C making pictures and video is halted, until the card is cooler. `0`: never. Only on Linux, with cards from NVIDIA |

## Files

| Variable | Default | What it does |
|---|---|---|
| `ASTHRA_MAX_UPLOAD_MB` | `100` | The largest file that can be attached |
| `ASTHRA_MAX_FILE_CHARS` | `2000000` | How many characters of a file are read |
| `ASTHRA_MAX_OCR_PAGES` | `6` | How many scanned pages of a PDF are read |
| `ASTHRA_MAX_EXTRACT_CHARS` | `20000` | Up to this length, a file is given to the model whole |
| `ASTHRA_PROJECT_DOCS_LIMIT` | `120000` | The same for all files of a project together |

## Privacy and Safety

| Variable | Default | What it does |
|---|---|---|
| `ASTHRA_RETENTION_DAYS` | Off | Chats that were not changed, and tests that were not used, for this many days are removed at the next start |
| `ASTHRA_LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING` or `ERROR`. The log never has what was said, or the names of files |
| `ASTHRA_ENABLE_PYTHON_TOOL` | Off | `1` lets models run Python code on your computer. It is not locked in: it can do whatever you can |
| `ASTHRA_ALLOW_CLOUD_MODELS` | Off | `1` shows the cloud models of Ollama. What you send to one leaves your computer |
