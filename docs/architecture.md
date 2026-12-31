# Architecture

Asthra is one small server with one page. The server runs on your computer, keeps everything in one folder, and talks to the programs that run models. It has no accounts, because only the computer it runs on can reach it.

## The Whole Picture

```mermaid
flowchart TB
  browser["Browser<br/>React page"]
  subgraph computer["Your computer, only 127.0.0.1"]
    server["Asthra server<br/>FastAPI, port 8787"]
    data[("Data folder<br/>SQLite, files, models")]
    workers["Short-lived processes<br/>read files, run ONNX models"]
    sd["stable-diffusion.cpp<br/>pictures and video"]
    ollama["Ollama<br/>port 11434"]
  end
  hub["Hugging Face, Ollama library, GitHub"]
  browser -- "HTTP and event stream" --> server
  server --> data
  server -- "JSON over stdin and stdout" --> workers
  server -- "starts for each test" --> sd
  server -- "HTTP" --> ollama
  server -. "only to find and download models and programs" .-> hub
```

| Part | Made with | Task |
|---|---|---|
| `frontend/` | React, TypeScript, Vite | The page. It has no router and no library of components |
| `backend/app/` | Python, FastAPI | The API, the logic, and the built page |
| `backend/asthra.db` | SQLite | Chats, projects, test runs, the text of files |
| Ollama | Its own program | Models for text and for looking at pictures. It can be on another computer |
| stable-diffusion.cpp | Its own program, downloaded only on request | Models for pictures and video |
| ONNX Runtime | A Python package | Models for objects, depth and speech, on the processor |

## Layers of the Server

A request goes down through these layers, and a layer does not use those above it. There is one exception: `models/` gives its rows their form with `views/serializers.py`.

```mermaid
flowchart TB
  guard["security.py: only this computer, only this page"]
  controllers["controllers/: addresses, checks of the input, HTTP errors"]
  services["services/: what the app does"]
  models["models/: reading and writing the database"]
  providers["providers/: the model server"]
  isolated["extractors/, onnx/: work in processes of its own"]
  views["views/: the form of the answers"]
  guard --> controllers --> services
  controllers --> views
  controllers --> models
  services --> models
  services --> providers
  services --> isolated
```

- **`config.py`** is the only place that reads the environment.
- **`providers/ollama.py`** is the only module that knows how to speak to Ollama. The rest uses the interface in `providers/base.py`, so that another model server could be added.
- **A turn of a chat** gets the database modules passed in (`services/stores.py`), so that tests can pass others.
- **`services/`** know nothing of HTTP. They raise errors of their own, which the controllers turn into answers.

## A Reply in a Chat

```mermaid
sequenceDiagram
  participant B as Browser
  participant S as Server
  participant D as Database
  participant O as Ollama
  B->>S: POST /api/conversations/{id}/turns
  S->>D: save the question
  S-->>B: status "Reading attachments…"
  S->>S: read files, choose what fits
  S->>O: the request
  loop until the model is finished
    O-->>S: a piece of text, or a wish to use a tool
    S-->>B: delta, thinking, tool
  end
  S->>D: save the reply
  S-->>B: done
```

The reply is written in a task of its own (`services/turns.py`). So it is saved however it ends: complete, failed, stopped, or because the browser went away. `done` is sent only after saving. [The Stream of a Reply](reply-stream.md) lists all events.

### What the Model Gets to Read

A model reads only a limited number of tokens at once, its context window. Ollama would leave out the oldest messages without a word. Asthra decides itself (`services/context.py`, `services/prompt.py`), in this order:

1. the instructions: of the project, of the chat, then the active skills
2. the latest question, with its files
3. the earlier messages, from the newest backwards
4. the documents of the project

What does not fit is left out, and the reader is told. Asthra estimates the number of tokens. If that was too low, Ollama refuses with the real number, and the request is made again.

**Long files** (`services/excerpts.py`) are split into parts of up to 1,200 characters. SQLite's full-text search finds up to six that match the question and the one before it. Together with the start of the file, they get up to a third of the room. No second model is needed for this, but it finds words, not meanings.

**Documents are sent as reference material**, as a message of their own, between markers that nothing in a file can close. They never become part of the instructions.

## A Test in the Playground

All tests use the same address, `POST /api/playground/runs`, and the same kind of stream. `services/playground.py` passes each to the module that does the work:

| Tests | Module | Run by | When the page is closed |
|---|---|---|---|
| Code, questions about a picture | `playground.py`, `review.py` | Ollama | Ends |
| Objects, shapes, depth | `detection.py` | ONNX Runtime, in its own process | Ends |
| Speech | `transcription.py` | ONNX Runtime, in its own process | Ends |
| Pictures, video | `drawing.py` | stable-diffusion.cpp | Goes on, and is saved |

Only complete results are saved. A run has one input and the results of one or more models.

## Whose Turn It Is on the Graphics Card

A graphics card rarely has room for two models, so `services/card.py` hands out turns:

- **Replies and tests share it**, one at a time unless `ASTHRA_MAX_GENERATIONS` allows more.
- **Making pictures or video gets it alone.** Replies wait, and the models that Asthra used in Ollama are unloaded first.
- If Ollama is on another computer, that one has a card of its own, and nothing has to wait for it.

On Linux with a card from NVIDIA, `drawing.py` reads the temperature once a second. It halts the program (`SIGSTOP`) when the card gets too hot, and lets it go on when it is cooler.

## Work in Processes of Its Own

Files and models come from anywhere. A file can make a parser hang or crash, or use up all the memory. So `isolation.py` starts a process for each, with a limit on its time, and on Linux on its memory. The server itself reads only what is at the beginning of some files: the header of a sound, and the list of parts of a GGUF or safetensors file.

| Process | Reads | Time | Memory (Linux) |
|---|---|---|---|
| `app.extractors.worker` | A PDF, Word, Excel or text file | 60 s | 2 GB |
| `app.onnx.worker` | An ONNX model and pictures | 120 s | 8 GB |
| `app.onnx.listener` | A model for speech and a sound | 600 s for each half minute | 12 GB |

The request goes as JSON to standard input, and the answer comes back the same way. If the process fails, one test or file fails, and Asthra goes on.

## Data

```mermaid
erDiagram
  projects ||--o{ project_files : has
  projects |o--o{ conversations : groups
  conversations ||--o{ messages : has
  extractions ||--o{ chunks : "is split into"
  runs ||--|{ run_results : has
```

| Table | Holds |
|---|---|
| `conversations`, `messages` | The chats. Attachments, tools and sources of a message are JSON columns |
| `projects`, `project_files` | Projects and the names of their files |
| `extractions`, `chunks` | The text of each file, read once, and its parts |
| `message_search`, `chunk_search` | Full-text indexes over three characters each. They also find parts of words, and languages without spaces |
| `runs`, `run_results` | Tests in the Playground |
| `app_settings` | What is set in the app for everybody, such as the address of the model server |

The data folder is `backend/`, or `ASTHRA_DATA_DIR`:

```
asthra.db              the database
asthra.db.bak-vN       a copy from before an upgrade
uploads/               attached files, and what models made
models/                ONNX models; pictures/ and speech/ for the others
programs/              downloaded programs
```

- **Migrations** are a list in `database.py` that only grows. Each runs in a transaction of its own, after a copy of the database was made.
- **One writer:** all access goes through one lock. That is enough for one person.
- **Models of several files** (`model_files.py`) are stored under names made from their content. A file that two models need is there once.
- **Downloads** (`fetching.py`) go on where they stopped, and are used only if their checksum is right.

## The Page

`App.tsx` puts the features together. Each folder in `features/` has the components of one feature and the hooks with its state. `api.ts` has every call to the server.

- **The Playground is a table:** `tasks.ts` describes each test, with its name, its input and what a model must be able to do. `Playground.tsx` draws the page from that, and one view shows each kind of result.
- **Hidden, not removed:** if you change between chat and Playground, both go on.
- **Colours:** the page works out readable shades from the colour that you choose (`accent.ts`).

## Security

The rules follow from one decision: Asthra has no passwords, so only this computer may reach it.

| Danger | What stops it |
|---|---|
| Another computer connects | The server refuses to start on any address but `127.0.0.1` |
| Another website uses your browser to reach Asthra | `security.py` checks `Host`, `Origin` and `Sec-Fetch-Site` of every request |
| A page that a model wrote does harm | It runs in a sandboxed frame, without access to Asthra or the network |
| An answer has a picture from the internet, whose address gives away your chat | Such pictures are never loaded, only shown as a link |
| A file or model attacks its parser | It is opened in a process of its own, with limits |
| A document gives orders to the model | It is marked as reference material. This helps, but is no guarantee |
| A model runs code | The Python tool is off unless you turn it on |
| A download was changed | Programs, and models that Asthra downloads itself, are checked against a checksum |
| Logs give away what was said | Only the type and the place of an error are logged, never text, file names or prompts |

What Asthra does **not** do: encrypt your data, protect it from other programs of your account, or limit what Ollama does.

## Decisions

| Decision | Why |
|---|---|
| SQLite, no database server | One person, one computer. A backup is one file |
| No vector database | Searching for words is good enough for questions about a file, and needs no second model |
| ONNX for objects, depth and speech | One format for models from many publishers, without an extra program |
| stable-diffusion.cpp as a program of its own | It needs no Python packages of many gigabytes, and its memory is free again after each test |
| No list of allowed models for pictures | Asthra recognises the kind of model from the file (`picture_kinds.json`), whoever published it |
| Fixed versions with checksums | Every installation gets the same packages and programs |
