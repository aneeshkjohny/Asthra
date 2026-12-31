<p align="center">
  <img src="assets/logo.svg" alt="Asthra logo" width="72" height="72"/>
</p>

<h1 align="center">Asthra</h1>

<p align="center">
  <strong>A clean, minimal chat for fully local LLMs.</strong><br/>
  Every request runs on <em>your</em> machine via <a href="https://ollama.com">Ollama</a> — no cloud, no API keys, works offline.
</p>

<p align="center">
  <a href="#"><img src="https://img.shields.io/badge/local%20LLM-Ollama-7a1f35?style=flat-square" alt="Local LLM via Ollama"/></a>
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
- **Vision** — attach images for vision-capable models (the attach button, or drop them on the message box)
- **Documents** — attach text and code files, CSV, PDF (scanned pages too), Word and Excel: see [Attachments](#-attachments)
- **Tools** — models that support tools can use a calculator and a clock. A Python tool exists but is off by default because it is not sandboxed (`ASTHRA_ENABLE_PYTHON_TOOL=1`)
- **Skills** — reusable instruction bundles: pin them to a chat, or invoke any time with `/name`
- **Artifacts** — a generated HTML or SVG page opens in an interactive side pane when you click it; the preview is sandboxed
- **Playground** (the flask at the top) — test a model with one input, outside of any chat: describe a page and use it right there, let the model review a piece of code or a file and read its comments at the lines (you choose what it looks for, and can change its instructions), let it make pictures from a description, ask about a picture, or see which objects a model of your own finds in pictures, with a frame or with their shape, or how far away everything is, or let it write down what is said in a recording. Compare two models side by side, and open earlier tests again (the clock beside the flask). Each test with a model of Ollama gets the graphics card to itself: other models are unloaded first, so the next reply in a chat takes a little longer to begin
- **Search & export** — find any message across all chats; download a conversation as Markdown or HTML
- **Multiple models** — switch between any Ollama model on the fly, on this computer or on another one
- **Get models in the app** (**Settings → Models**) — search Hugging Face or paste a link, take one from the Ollama library, or add a model of your own: see [Models](#-models)
- **Conversations** — sidebar history, auto-titled, persisted in SQLite, rename/delete
- **Projects** — group related chats, each group with its own instructions, default skills, and shared documents the model draws on; move any existing chat in or out from the menu beside its name
- **Stop, regenerate, edit** — stop a running reply, redo the last answer, or edit your last question
- **Light & dark themes and your own colour** (**Settings → Appearance**), keyboard-first (Enter to send, Shift+Enter for newline, **Ctrl/⌘+K** or **N** for a new chat)

## 🧠 Models

**Settings → Models** lists the models that are installed, and adds and removes them.

- **From Hugging Face:** search, or paste the link of a model. Asthra shows what the model can do (pictures, tools, thinking), the scores that were published for it, and the versions that can be downloaded, with their sizes. It leaves out those that are split into several files. For a private model of your own, or one whose publisher wants to be asked first, [give Hugging Face the key of your Ollama](https://huggingface.co/docs/hub/ollama#run-private-ggufs-from-the-hugging-face-hub) and enter its name with a version, such as `hf.co/you/your-model:Q4_K_M`.
- **Does it fit?** Asthra compares each version with the memory of this computer and its graphics card (from NVIDIA, on Linux also from AMD, or a Mac with an Apple chip). It is an estimate, and it does not know what else is running. If your models are on another computer, Asthra cannot tell.
- **From the Ollama library:** enter a name with its version, such as `gemma4:12b`.
- **Your own:** a GGUF file with the whole model. After training, convert it with [`convert_hf_to_gguf.py`](https://github.com/ggml-org/llama.cpp) of llama.cpp, and join a separate adapter (LoRA) with its model first. Asthra needs as much free space as the file is large, for a copy that it deletes afterwards. Models that read pictures from a second file (`mmproj`) can only be added through Hugging Face.
- **Your own, for objects in pictures:** one ONNX file of up to 2 GB, for example from `yolo export format=onnx`. Asthra guesses from the file whether the model detects objects, outlines them or estimates depth, and what the objects are called; you can correct both. **Detect Objects** in the Playground then shows on your pictures what it finds. It knows the forms in which YOLO (5, 8 and newer) and the DETR family (such as RT-DETR and D-FINE) give their results. **Outline Objects** shows the shape of each object (YOLO "seg"), or what each part of the picture is (YOLO "sem", SegFormer and similar models). Such a model that is not from Ultralytics gets its pictures as SegFormer does, with the colours of ImageNet as their middle; one that was trained in another way finds less. **Estimate Depth** shows what is near and what is far (Depth Anything, MiDaS, YOLO "depth"). ONNX models do not need Ollama: Asthra keeps them in `backend/models/` and runs them itself, on the processor. They are not available with Python 3.15 or newer and on Macs with Intel processors.
- **For pictures and video:** Ollama cannot make them, so Asthra uses [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp) (by leejet, MIT licence). It does not come with Asthra: **Settings → Models → Programs** downloads it if you want (23 to 48 MB), and can remove it. It needs Linux with glibc 2.38 or newer (such as Ubuntu 24.04 or Debian 13) and Vulkan, Windows, or macOS 26 on a Mac with an Apple chip. For any other computer, [build it yourself](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/build.md) and set `ASTHRA_SD_CLI` to where `sd-cli` is. Find the models like any other: search for `z-image turbo` or `sdxl`, for example. Asthra recognises from the file what kind of model it is, whoever published it, and downloads the other files that this kind needs as well. It can use Z-Image, FLUX.2 Klein 4B, Stable Diffusion 1.5 and XL for pictures, and Wan 2.1 1.3B for video, as one GGUF or safetensors file that is open to everyone. Fast variants of Stable Diffusion are known by their name (Turbo, Lightning, Hyper, LCM, DMD) and then get only the few steps that they need. They are kept in `backend/models/pictures/`, and a file that two models need is there once. A download that was stopped goes on from there. **Generate Pictures** and **Generate Video** in the Playground use them. They start the program for each test and end it afterwards. The description is not written into the pictures and videos: only Asthra keeps it, with the test. A video has 1 to 5 seconds, no sound, and is a WebM file. On an NVIDIA RTX A5000, 2 seconds took about a minute and a half, and 5 seconds about 5 minutes, with up to 7 GB of its memory. **Heat:** on Linux with a card from NVIDIA, the program is halted when the card reaches 84 °C, until it is 10 °C cooler, or for a minute if that is not possible. `ASTHRA_MAX_GPU_TEMPERATURE` changes that. On Windows, on a Mac and with other cards, only the protection of the card itself works.
- **For speech:** search for `whisper base`, for example. Asthra can use Whisper models in ONNX files, from any publisher (those with an encoder and a "merged" decoder of up to 2 GB each), and runs them itself, on the processor, like other ONNX models. They are kept in `backend/models/speech/`. **Transcribe Speech** in the Playground then writes down what is said in a sound file or in what you record, in about 100 languages, with the times: click a sentence to hear it. With two models, the words that differ are marked. The sound stays on this computer. In a recording of nearly 4 minutes in English, `whisper-base` got 8 of 100 words wrong, `whisper-small` 5 and `whisper-large-v3-turbo` 3; with 16 threads of a Xeon Gold 6246R they took 16, 28 and 50 seconds, and up to 0.6, 1.3 and 4 GB of memory. Silence and even noise are passed over, because these models make up words for them. For music they may still do that. Distil-Whisper models before large-v3 repeat some words in recordings longer than half a minute.

A download goes on when you close the window, but not when Asthra stops. Start it again then, and it goes on from where it was. Models are made by many people, and Asthra was only tried with the few it suggests: read what the publisher says before you rely on one.

## 📎 Attachments

| Files | What the model gets |
|---|---|
| Images | The picture, for models with vision |
| Text and code files, CSV | Their text |
| PDF | Its text. Scanned pages are read by the OCR model; if that fails and the PDF has next to no text, a vision model gets the pages as pictures |
| Word (`.docx`), Excel (`.xlsx`) | Their text and tables |
| `.doc`, `.xls`, `.ppt`, `.pptx`, `.odt`, `.ods`, `.parquet` | Refused: save them as PDF, `.docx`, `.xlsx` or `.csv` |

**Scanned pages** need a model that reads text from pictures. `start.sh` does not download it. To get it (2.7 GB):

```bash
ollama pull glm-ocr
```

- **Without it**, the app says that scanned pages could not be read. If a PDF has next to no other text, the model you chat with gets the pages as pictures, and only one with vision can use them.
- **Time:** a page takes about a second on a good graphics card, and two minutes on an older computer without one.
- **Quality:** it was tried on made-up pages in English (a table, a form, two columns, a photo of a notice), and read all of them without a mistake. For **Malayalam** it wrote words that look right but are not on the page, so do not rely on it for a language that its [publisher](https://huggingface.co/zai-org/GLM-OCR) does not list.

Uploads over 100 MB are refused. The first 2,000,000 characters of a file and its first 6 scanned pages are read, and the app says when something was left out. These limits are settings, listed under Configuration.

**Long files.** A model can only read so much at once. A file of up to 20,000 characters (about ten pages) is given to it whole. Of a longer one it gets the start, and the parts that best match your question and the one before it. The same goes for the files of a project when they are too long together, but without their starts. The reply says which parts were read, with page numbers for a PDF.

That works well for a question about something particular, best with words that are in the file. It does not work for "summarise all of it" or "how many times…": for these the model would need the whole file.

Each file is read once and its text is kept in the database until the file is deleted. Reading also stops after 500 PDF pages, 1,000,000 spreadsheet cells or 30 seconds, and a Word or Excel file that unpacks to more than 200 MB is refused. A process of its own reads each file, so that a file which makes a parser hang or crash does not stop Asthra. That process is ended after 60 seconds; on Linux it also gets no more than 2 GB of memory, a limit that macOS and Windows do not enforce.

## 🚀 Getting Started

**Prerequisites**

- Python 3.11+ (on Debian or Ubuntu also the `python3-venv` package)
- Node.js 18+ (only needed to build the frontend)
- Ollama 0.35.0 or newer (the app warns about older ones, which have known security flaws) — not required yet; `./start.sh` can install it (it asks first) and pull a model for you.

**One command**

```bash
./start.sh
```

That's it. On first run, `start.sh` walks you through setup step by step:

1. Installs the **Python** dependencies into `.venv` in the project folder and, when the UI has to be built, the **Node** dependencies (both again whenever they change)
2. Checks **Ollama** — starts it if it's installed but stopped, or offers to install it, showing the command first
3. Checks for a **model** — if you don't have one, offers to download one (or pick a custom one)
4. Builds the web UI (again whenever its sources change), then launches it

Then open **http://localhost:8787** in your browser.

> **Already have everything?** `start.sh` is idempotent — it detects what's already installed and skips straight to launching. Re-run it any time to bring the app up.

### Useful Flags

```bash
./start.sh --dev      # Vite dev server on :5173 (hot reload) + backend on :8787
./start.sh --setup    # run the setup steps only, then stop (don't launch)
./start.sh --yes      # no prompts or software installs; gets a small model if you have none
./start.sh --help     # show all options
```

### Development Mode (Hot Reload)

`./start.sh --dev` runs the backend on `:8787` plus the Vite dev server with HMR on `:5173`.

### Updating Dependencies

Both halves install exact, checksummed versions.

- **Python:** `backend/requirements.txt` lists the direct dependencies. `backend/requirements.lock` is generated from it, with hashes, and is what `start.sh` installs. Don't edit the lock by hand: change a version in `requirements.txt`, then regenerate it with [uv](https://docs.astral.sh/uv/):

  ```bash
  uv pip compile backend/requirements.txt --generate-hashes --universal --python-version 3.11 -o backend/requirements.lock
  ```

  Add `--upgrade` to also move the indirect dependencies to newer releases.

- **Frontend:** `frontend/package-lock.json` is the lock, installed with `npm ci`. Change a version with `npm install <package>@<version>` in `frontend/` and commit both files. For `vitest`, npm 10 stops with `Cannot read properties of null`; use `npx npm@11 install ...` for that one.

After adding or changing a package, update the lists in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md); it says how.

### Checks

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r backend/requirements-dev.txt
cd backend
python -m pytest -q   # tests
ruff check .          # lint
mypy app *.py         # types (settings: ../mypy.ini)

cd ../frontend
npm ci
npm test              # type check of the tests, then the tests (needs Node 20 or newer)
npm run build         # type check and build

cd ../backend         # browser tests: the built UI in a real browser, with a stand-in Ollama
pip install -r requirements-e2e.txt && python -m playwright install chromium   # once
python -m pytest e2e -q
```

CI runs these, and checks for known vulnerabilities, on every pull request. [CONTRIBUTING.md](CONTRIBUTING.md) says how to propose a change.

## ⚙️ Configuration

| Env var | Default | Purpose |
|---|---|---|
| `OLLAMA_URL` | `http://localhost:11434` | Where the backend finds Ollama. An address saved in the app (**Settings → Models**, under Model Server) wins over it |
| `ASTHRA_PORT` | `8787` | Port for the FastAPI server |
| `ASTHRA_HOST` | `127.0.0.1` | Bind address. Loopback only: there is no authentication |
| `ASTHRA_DATA_DIR` | `backend/` | Where the database and uploaded files are kept |
| `ASTHRA_SKILLS_DIR` | `skills/` | Where skills are kept |
| `ASTHRA_SD_CLI` | — | Your own build of `sd-cli` from stable-diffusion.cpp, used instead of a downloaded one |
| `ASTHRA_OCR_MODEL` | the one in `backend/models.json` | Model that reads scanned PDF pages |
| `ASTHRA_MAX_OCR_PAGES` | `6` | Scanned pages read per PDF |
| `ASTHRA_MAX_FILE_CHARS` | `2000000` | Characters read from each file |
| `ASTHRA_MAX_EXTRACT_CHARS` | `20000` | A file of up to this many characters is given to the model whole |
| `ASTHRA_PROJECT_DOCS_LIMIT` | `120000` | Files of a project are given to the model whole if they have up to this many characters together |
| `ASTHRA_CONTEXT_WINDOW` | per model, in `backend/models.json` (8192 if not listed) | Tokens a model reads and writes at once. What does not fit is left out, and Asthra says so. More needs more memory |
| `ASTHRA_MAX_GPU_TEMPERATURE` | `84` | At how many °C a program that makes pictures or video is halted, until the graphics card is cooler. `0`: never. Only on Linux, with cards from NVIDIA |
| `ASTHRA_MAX_GENERATIONS` | `1` | How many replies are written at the same time, over all chats. The others wait. Each needs memory of its own |
| `ASTHRA_MAX_UPLOAD_MB` | `100` | Largest file that can be attached |
| `ASTHRA_RETENTION_DAYS` | off | Chats not updated, and test runs not used, for this many days are removed when the app starts |
| `ASTHRA_LOG_LEVEL` | `INFO` | How much the server logs. Logs never hold what was said, or file names |
| `ASTHRA_ENABLE_PYTHON_TOOL` | off | `1` lets models run Python code on your computer, with your permissions |
| `ASTHRA_ALLOW_CLOUD_MODELS` | off | `1` shows Ollama cloud models. Chats and files sent to them leave your computer |

## 💾 Backup and Recovery

```bash
python3 backend/backup.py backup  ~/asthra-backup    # safe while Asthra is running
python3 backend/backup.py restore ~/asthra-backup    # stop Asthra first
```

Pictures and videos that a model made are in `uploads/` too, and go with their test. Files that were attached but never sent, and pictures and sounds that were chosen for tests that were not saved, stay in `uploads/`. `python3 backend/cleanup.py` lists the files that no chat or test run refers to, and `--delete` removes them.

A backup holds the database, uploaded files and skills, with a checksum of each. **It contains your chats, test runs and files**: keep it as carefully as the originals, outside the project folder. Restoring checks every file first and deletes nothing: what it replaces is moved to `backend/replaced-<date>`.

If something goes wrong:

- **The database is damaged** (`database disk image is malformed`): stop Asthra and restore your latest backup.
- **An upgrade failed:** before upgrading the database, the app copies it to `backend/asthra.db.bak-vN`. Stop Asthra, move `asthra.db`, `asthra.db-wal` and `asthra.db-shm` out of `backend/`, copy `asthra.db.bak-vN` to `asthra.db`, and run the version you had before.
- **The disk is full:** free some space and restart Asthra. A change that was being saved is undone as a whole, so the last message may be missing.
- **A model download was interrupted:** run `ollama pull <model>` again; it carries on where it stopped.
- **Moving to a new computer:** install Asthra there, copy the backup over and restore it before you start chatting. Models are not in the backup: pull them again, and copy `backend/models/` if you added ONNX models or downloaded some for pictures, video or speech. Programs can be downloaded again.

## 🧹 Export, Delete and Retention

**Settings → Data** downloads a zip of every chat (readable and JSON), test run (JSON), project and attached file, or deletes all of them. Deleting also removes the copies kept from upgrades and restores; your models, skills, the model server address, and backups you saved elsewhere, stay.

With `ASTHRA_RETENTION_DAYS` set, chats not updated and test runs not used for that long are removed at startup, and the log says how many. Backups and the copies kept from upgrades and restores still hold them.

## 🔌 API (If You Want to Script Against It)

- `GET|DELETE /api/models` — list all models + capabilities, or remove one of Ollama (`?name=`). `program` says what runs a model: `ollama` or `onnx`
- `GET /api/models/find?q=` — search Hugging Face, or see what a model there can do, its scores and versions
- `GET /api/models/device` — the memory and graphics cards of the computer that Ollama runs on, or with `?this=true` of the one that Asthra runs on
- `GET|POST /api/models/downloads`, `DELETE /api/models/downloads/{id}` — download a model, see how far it is, cancel it
- `POST /api/models/own?name=` — add a model; the body is a GGUF file
- `GET /api/models/onnx` — the ONNX models, also when Ollama is not running · `POST …?name=` — add one; the body is the file · `PUT …?name=` with `{"does": "detect"|"outline"|"depth", "names"}` — say what it does, and what its objects are called · `DELETE …?name=`
- `GET /api/models/pictures` — the models for pictures and video that were added, and how much of each is there · `POST …?name=hf.co/publisher/model:file` — download one with all files that it needs, or go on with it; how far it is, is in `/api/models/downloads` · `DELETE …?name=` — remove those of its files that no other model needs
- `GET|POST|DELETE /api/models/speech` — the same for models for speech, with names such as `hf.co/publisher/model:int8`
- `GET /api/programs` — programs that do not come with Asthra, whether they are there and whether this computer can use them · `POST /api/programs/{name}` — download one; how far it is, is in `/api/models/downloads` · `DELETE /api/programs/{name}`
- `POST /api/conversations/{id}/turns` with `{"content", "attachments", "model", "think", "tools"}` — add a message and stream the reply (SSE). Asthra saves both. `{"regenerate": true}` answers the last message again, and `"replaces": "<message id>"` puts the message in the place of an earlier one. [The events](docs/reply-stream.md) are described separately. A chat gets one reply at a time: 409 while it is being written
- `POST /api/conversations/{id}/stop` — end the reply that is being written; what there is of it is saved
- `POST /api/playground/runs` with `{"task", "model", "text", "temperature"}` — give one input to a model, outside of any chat, and stream the result (SSE). The task `make` asks for a web page. `review` asks for comments on the code in `text`, as JSON: `{"comments": [{"line", "quote", "kind", "comment", "fix"}]}`. Go by the `quote` of the line if the number does not fit: small models miscount. The name of the file it is from can be in `"file"`. Its settings can be in `"review"`: `{"kinds": ["bug", "security", "speed", "clarity"], "depth": "serious"|"normal"|"thorough", "first_line", "last_line", "instructions"}`, all optional. A model may still name other kinds. `picture` asks the question in `text` about an uploaded picture, whose ID is in `"picture"`. `detect` finds objects with an ONNX model: up to 20 IDs of pictures are in `"pictures"`, there is no `text`, and the result is one `objects` event for each. `outline` is the same with the shapes of the objects. `depth` takes the same and gives one `depth` event for each picture. `draw` makes pictures from the description in `text`; its settings can be in `"draw"`: `{"shape": "square"|"landscape"|"portrait", "count": 1 to 4, "steps", "seed"}`, all optional. `film` makes a video from it, with `"film"`: `{"shape", "seconds": 1 to 5, "steps", "seed"}`. Both go on when the connection is closed. `transcribe` writes down what is said in an uploaded sound, whose ID is in `"sound"`, and gives one `heard` event for each sentence; the language can be in `"hear"`: `{"language": "en"}`. A complete result is saved, and `done` has the ID of its run
- `POST /api/playground/instructions` with the same settings of a review — what a model would be told (`whole`), and the part that `instructions` replaces (`usual`)
- `POST /api/playground/runs/{id}/results` with `{"model"}` — give the same input to another model · `GET /api/playground/runs` — the latest 50 · `GET|DELETE /api/playground/runs/{id}`
- `GET /api/playground/times` — how long the latest videos took · `GET /api/playground/tests` — the tests that go on without a connection, and what each is doing · `POST /api/playground/tests/{id}/stop` — end one
- `GET /api/search?q=` — full-text search across all conversations
- `POST /api/upload` — multipart file upload (images / documents / PDFs) · `POST /api/upload/sound` — a WAV file with one channel, 16,000 values a second and 16 bits, of at most 30 minutes, for the playground · `GET /api/uploads/{name}`
- `GET /api/conversations/{id}/export?format=md|html` — download a conversation
- `GET|POST|PATCH|DELETE /api/conversations[/{id}]` — conversation CRUD
- `POST /api/conversations/{id}/messages` · `DELETE …/messages/{message_id}` — add a message of yours without asking for a reply, or remove one and all after it
- `GET|POST|PATCH|DELETE /api/projects[/{id}]` — projects (groups of chats)
- `POST /api/projects/{id}/files` · `GET /api/projects/{id}/files` · `DELETE …/files/{fid}` — shared project documents
- `GET|POST|PUT|DELETE /api/skills[/{name}]` — skill management
- `GET|PUT|DELETE /api/model-server` with `{"url"}` — which Ollama is used · `POST /api/model-server/test` — try an address without saving it
- `GET /api/data` — where everything is kept, and what the settings let leave this computer
- `GET /api/export` — a zip of everything · `DELETE /api/data` with `{"confirm": "DELETE"}` — delete everything
- `GET /api/health` — is the server up, and is Ollama recent enough
- `GET /api/ready` — can it answer a chat: database, Ollama, a model, a writable data folder (503 if not)

## 📁 Project Layout

```
assets/logo.svg        # the logo, as in the app and this README
skills/                # bundled instruction skills (code-review, summarize, …)
backend/
  main.py              # FastAPI entrypoint
  backup.py            # back up and restore your data
  cleanup.py           # remove uploads that no chat or test run refers to
  asthra.db            # SQLite (created at first run; a copy, asthra.db.bak-vN, is made before an upgrade)
  uploads/             # uploaded files (created at first run)
  models.json          # the models Asthra suggests or relies on: build, context, licence
  picture_kinds.json   # the kinds of models for pictures and video: how to recognise them, and what they need
  app/
    models/            # data access + migrations (conversations, projects, skills, …)
    controllers/       # routers (chat, conversations, projects, skills, uploads)
    services/          # a turn of a chat: the prompt, what fits the model, tools, the text of files
    providers/         # the model server: one interface, and Ollama behind it
    extractors/        # read the text of a file, in a process of its own, within limits
    views/             # serializers + export (md / html)
    tools.py           # local tool functions (calculator, clock, optional Python)
docs/                  # the format of a reply's stream
frontend/
  src/
    App.tsx            # the page: puts the features together
    api.ts             # typed API client (same-origin, no CORS)
    workspaces.ts      # the two places at the top: chat and playground
    accent.ts          # works out readable shades from the chosen colour
    Icon.tsx           # all icons
    styles.css         # design tokens + component styles (light/dark)
    features/          # chat, playground, projects, skills and settings: the components and hooks of each
start.sh               # interactive first-run setup + one-command launcher
release.sh             # builds a release: see CONTRIBUTING.md
```

## 🔒 Privacy

- **Chats, test runs and files stay on your computer**, in a local SQLite file and folder, as long as the models run on this computer and cloud models stay off (both are the defaults). If you set another computer's address in **Settings → Models** or `OLLAMA_URL`, chats, tests and attached documents are sent there, unencrypted unless the address is `https` or your network encrypts it.
- There are no API keys and no telemetry: the server talks only to Ollama, to Hugging Face or the Ollama library when you look for a model there, to Hugging Face also when you download a model for pictures or video, and to GitHub when you download a program. They then get what you typed and your internet address, and nothing from your chats.
- Installing downloads open-source libraries (`pip`, `npm`) and, only if you agree, Ollama and models. Models that you add in the app are downloaded by Ollama, from Hugging Face or its own library. Programs and the models for pictures and video are downloaded by Asthra, and are only used if their checksum is right. Programs, and the files that a kind of model needs besides its own, are fixed versions (`backend/programs.json`, `backend/picture_kinds.json`).
- The server only listens on `127.0.0.1` and rejects requests from other websites.
- Only your account can open the data folder (on macOS and Linux), but Asthra does not encrypt it: turn on full-disk encryption to protect it if the computer is lost. **Settings → Data** says where it is and what your settings let leave this computer.

## 📜 Licences of What Asthra Uses

[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) lists the packages Asthra uses. Models are not part of Asthra: you download them, and each has its own licence. These are the ones Asthra suggests or uses, as their pages said on 28 December 2026:

| Model | Licence |
|---|---|
| [`llama3.2:3b`](https://ollama.com/library/llama3.2:3b) | Llama 3.2 Community License, with an acceptable use policy |
| [`gemma4:12b`](https://ollama.com/library/gemma4:12b) | Apache 2.0 |
| [`qwen3.8`](https://ollama.com/library/qwen3.8:latest) | Apache 2.0 |
| [`glm-ocr`](https://ollama.com/library/glm-ocr), for scanned pages | MIT |
