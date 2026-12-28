<p align="center">
  <img src="assets/logo.svg" alt="Asthra logo" width="72" height="72"/>
</p>

<h1 align="center">Asthra</h1>

<p align="center">
  <strong>A clean, minimal chat for fully local LLMs.</strong><br/>
  Every request runs on <em>your</em> machine via <a href="https://ollama.com">Ollama</a> — no cloud, no API keys, works offline.
</p>

<p align="center">
  <a href="#"><img src="https://img.shields.io/badge/local%20LLM-Ollama-d97757?style=flat-square" alt="Local LLM via Ollama"/></a>
  <a href="#"><img src="https://img.shields.io/badge/stack-React%20%2B%20FastAPI-4b5563?style=flat-square" alt="Stack: React and FastAPI"/></a>
  <a href="#"><img src="https://img.shields.io/badge/private-by%20default-111827?style=flat-square" alt="Private by default"/></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11+-3776ab?logo=python&style=flat-square" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/Node-18+-339933?logo=node.js&style=flat-square" alt="Node 18+" />
  <img src="https://img.shields.io/badge/storage-SQLite-003b57?style=flat-square" alt="SQLite storage" />
</p>

<br/>

```
Browser  →  http://localhost:8787 (FastAPI backend)
         →  http://localhost:11434 (Ollama, your process)
         →  your GPUs / CPU
```

## ✨ Features

- **Streaming** token output with tok/s + duration stats
- **Thinking mode** — collapsible "thought process" blocks for reasoning models (qwen3.8, gemma4)
- **Vision** — attach images (drag files into the upload button) for vision-capable models
- **Documents & PDFs** — attach text/code files, and scanned PDFs (auto-OCR'd with a local model)
- **Tools** — the model can call a calculator and a clock. A Python tool exists but is off by default because it is not sandboxed (`ASTHRA_ENABLE_PYTHON_TOOL=1`)
- **Skills** — reusable instruction bundles: pin them to a chat, or invoke any time with `/name`
- **Artifacts** — generated HTML/SVG pages render in a live, interactive side pane
- **Search & export** — find any message across all chats; download a conversation as Markdown or HTML
- **Multiple models** — switch between any Ollama model on the fly
- **Conversations** — sidebar history, auto-titled, persisted in SQLite, rename/delete
- **Projects** — group related chats under a workspace, each with its own system prompt, default skills, and shared documents the model draws on; move any existing chat in or out from its ⋯ menu
- **Stop / Regenerate** — abort a running generation, or redo the last answer
- **Light & dark themes**, keyboard-first (Enter to send, Shift+Enter for newline, **Ctrl/⌘+K** or **N** for a new chat)

## 🚀 Getting started

**Prerequisites**

- Python 3.11+ (on Debian or Ubuntu also the `python3-venv` package)
- Node.js 18+ (only needed to build the frontend)
- Ollama — not required yet; `./start.sh` can install it (it asks first) and pull a model for you.

**One command**

```bash
./start.sh
```

That's it. On first run, `start.sh` walks you through setup step by step:

1. Installs the **Python** dependencies into `.venv` in the project folder (again whenever they change) and the **Node** dependencies (if missing)
2. Checks **Ollama** — starts it if it's installed but stopped, or offers to install it, showing the command first
3. Checks for a **model** — if you don't have one, offers to download one (or pick a custom one)
4. Builds the web UI (again whenever its sources change), then launches it

Then open **http://localhost:8787** in your browser.

> **Already have everything?** `start.sh` is idempotent — it detects what's already installed and skips straight to launching. Re-run it any time to bring the app up.

### Useful flags

```bash
./start.sh --dev      # Vite dev server on :5173 (hot reload) + backend on :8787
./start.sh --setup    # run the setup steps only, then stop (don't launch)
./start.sh --yes      # no prompts or software installs; gets a small model if you have none
./start.sh --help     # show all options
```

### Development mode (hot reload)

`./start.sh --dev` runs the backend on `:8787` plus the Vite dev server with HMR on `:5173`.

### Updating dependencies

Both halves install exact, checksummed versions.

- **Python:** `backend/requirements.txt` lists the direct dependencies. `backend/requirements.lock` is generated from it, with hashes, and is what `start.sh` installs. Don't edit the lock by hand: change a version in `requirements.txt`, then regenerate it with [uv](https://docs.astral.sh/uv/):

  ```bash
  uv pip compile backend/requirements.txt --generate-hashes --universal --python-version 3.11 -o backend/requirements.lock
  ```

  Add `--upgrade` to also move the indirect dependencies to newer releases.

- **Frontend:** `frontend/package-lock.json` is the lock, installed with `npm ci`. Change a version with `npm install <package>@<version>` in `frontend/` and commit both files. For `vitest`, npm 10 stops with `Cannot read properties of null`; use `npx npm@11 install ...` for that one.

### Checks

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r backend/requirements-dev.txt
cd backend
python -m pytest -q   # tests
ruff check .          # lint
mypy app              # types (settings: ../mypy.ini)

cd ../frontend
npm ci
npm test              # type check of the tests, then the tests (needs Node 20 or newer)
npm run build         # type check and build
```

CI runs these, and checks for known vulnerabilities, on every pull request.

## ⚙️ Configuration

| Env var | Default | Purpose |
|---|---|---|
| `OLLAMA_URL` | `http://localhost:11434` | Where the backend finds Ollama |
| `ASTHRA_PORT` | `8787` | Port for the FastAPI server |
| `ASTHRA_HOST` | `127.0.0.1` | Bind address. Loopback only: there is no authentication |
| `ASTHRA_OCR_MODEL` | local OCR model | Dedicated local model used for scanned-PDF OCR |

## 🔌 API (if you want to script against it)

- `GET /api/models` — list Ollama models + capabilities
- `POST /api/chat` — SSE stream: `{model, messages, system, temperature, max_tokens, think, tools, conversation_id}`
- `POST /api/chat/persist` — save the assistant turn after streaming
- `GET /api/search?q=` — full-text search across all conversations
- `POST /api/upload` — multipart file upload (images / documents / PDFs)
- `GET /api/conversations/{id}/export?format=md|html` — download a conversation
- `GET|POST|PATCH|DELETE /api/conversations[/{id}]` — conversation CRUD
- `GET|POST|PATCH|DELETE /api/projects[/{id}]` — projects (workspaces that group chats)
- `POST /api/projects/{id}/files` · `GET /api/projects/{id}/files` · `DELETE …/files/{fid}` — shared project documents
- `GET|POST|PUT|DELETE /api/skills[/{name}]` — skill management

## 📁 Project layout

```
assets/logo.svg        # Asthra mark (used in the UI + this README)
skills/                # bundled instruction skills (code-review, summarize, …)
backend/
  main.py              # FastAPI entrypoint
  asthra.db            # SQLite (created at first run)
  uploads/             # uploaded files (created at first run)
  app/
    models/            # data access + migrations (conversations, projects, skills, …)
    controllers/       # routers (chat, conversations, projects, skills, uploads)
    views/             # serializers + export (md / html)
    tools.py           # local tool functions (calculator, clock, optional Python)
    ingest.py          # text / PDF / OCR extraction
frontend/
  src/
    App.tsx            # state, chat loop, streaming
    api.ts             # typed API client (same-origin, no CORS)
    styles.css         # design tokens + component styles (light/dark)
    components/        # Sidebar, Message, Markdown, Composer, Settings, Skills, Projects, Artifacts
start.sh               # interactive first-run setup + one-command launcher
```

## 🔒 Privacy

- **Chat data never leaves your machine** — it lives in a local SQLite file.
- Inference is 100% local through Ollama; there are no API keys or telemetry.
- The only network use is the one-time `npm ci` / `pip install` for open-source libraries.
- The server only listens on `127.0.0.1` and rejects requests from other websites.
