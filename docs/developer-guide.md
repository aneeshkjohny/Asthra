# Developer Guide

How to run Asthra from its source, test it and change it. [Architecture](architecture.md) says how the parts fit together, and [CONTRIBUTING.md](https://github.com/aneeshkjohny/Asthra/blob/development/CONTRIBUTING.md) how to propose a change.

## Set Up

You need Python 3.11 or newer and Node.js 20 or newer (18 is enough to build the page, but not for its tests). The tests need neither Ollama nor a model.

```bash
git clone https://github.com/aneeshkjohny/Asthra.git
cd Asthra
python3 -m venv .venv && . .venv/bin/activate
pip install -r backend/requirements-dev.txt
cd frontend && npm ci
```

## Run

```bash
./start.sh --dev
```

Open <http://localhost:5173>. A change to the page shows at once. After a change to the server, start it again.

Your own chats are in `backend/`. To try something without touching them, use another folder:

```bash
ASTHRA_DATA_DIR=/tmp/asthra-try ./start.sh --dev
```

## Check

CI runs all of these for every pull request:

| What | Where | Command |
|---|---|---|
| Server tests | `backend/` | `python -m pytest -q` |
| Lint | `backend/` | `ruff check .` |
| Types | Project folder | `mypy backend/app backend/*.py` |
| Page: types and tests | `frontend/` | `npm test` |
| Page: build | `frontend/` | `npm run build` |
| Browser tests | `backend/` | `python -m pytest e2e -q` |
| Documentation | Project folder | `zensical build --strict` |

The browser tests use the built page, so build it first. Once, they also need:

```bash
pip install -r backend/requirements-e2e.txt
python -m playwright install chromium
```

## Where Things Are

```
backend/
  main.py              starts the server
  backup.py            back up and restore
  cleanup.py           remove files that nothing refers to
  models.json          the models that Asthra suggests, with their context and licence
  picture_kinds.json   how to recognise models for pictures and video, and what they need
  programs.json        programs that can be downloaded, with versions and checksums
  app/
    controllers/       the addresses of the API
    services/          what the app does
    models/            reading and writing the database
    providers/         the model server: one interface, and Ollama behind it
    extractors/        read the text of a file, in a process of its own
    onnx/              run ONNX models, in a process of its own
    views/             the form of the answers, and the export
  tests/               server tests, with a stand-in for Ollama
  e2e/                 browser tests
  evals/               ask models 45 questions through the app
frontend/src/
  App.tsx              puts the features together
  api.ts               every call to the server
  features/            chat, models, playground, projects, settings, skills
  styles.css           colours, sizes and the style of all parts
docs/                  these pages
skills/                the skills that come with Asthra
start.sh, release.sh   start Asthra, build a release
```

## How the Tests Work

- **No test starts or calls a real server.** The fixture `ollama` in `backend/tests/conftest.py` is a stand-in. Set what it answers, and read `ollama.requests` to see what the app sent. The fixture `client` is the app with an empty data folder.
- **Models for tests are made by hand:** `onnx_files.py` and `whisper_files.py` write tiny ones, and `drawing_program.py` stands in for stable-diffusion.cpp.
- **Browser tests** open the built page, and also check each view for problems with accessibility (axe). In `frontend/`, the tests are for logic without a browser.
- Write the test first, and see it fail. A test that passes without your change says nothing about it.

## Common Changes

### Add a Setting

1. Read it in `backend/app/config.py`, with `_number` if it is a number. Nothing else reads the environment.
2. Describe it in [Configuration](reference/configuration.md). A test fails if it is missing there.

### Change the Database

Add a function at the end of `MIGRATIONS` in `backend/app/database.py`. Never change one that was released: other people's databases have already run it.

### Read Another Kind of File

Add an extractor in `backend/app/extractors/` and list it in its `__init__.py`. It runs in a process of its own, so it must not use the settings or the database.

### Add a Test to the Playground

1. **Server:** add its name to `task` in `RunIn` (`schemas.py`), with checks of its input. Then either tell a chat model what to do, as for `make`, or write a service that gives events, as `detection.py` does.
2. **Page:** add an entry to `TASKS` in `features/playground/tasks.ts`, and a view for its result.
3. New kinds of events go into [The Stream of a Reply](reply-stream.md). A test compares that page with the code.

### Add an Address to the API

Write it in `controllers/`, and describe it in [API](reference/api.md). A test fails if it is missing there.

### Change What a Model Gets to Read

Did you change `models.json`, the prompt, the context window, or how files are read? Then answers may change too. Run the [evaluation](https://github.com/aneeshkjohny/Asthra/blob/development/backend/evals/README.md) and put its result into the pull request.

## Style

- **Python:** ruff and mypy decide. A comment says why, not what.
- **Text in the app:** simple English. Buttons, menus, tabs, headings and names of fields are in Title Case, sentences are not. A test checks this.
- **Icons:** from `Icon.tsx`. No emojis: they look different on every computer.
- **Dependencies:** only if there is no reasonable way without one.

## Update Dependencies

Both halves install exact versions with checksums.

**Python:** change `backend/requirements.txt`, then write the lock again with [uv](https://docs.astral.sh/uv/). `--upgrade` also moves the indirect ones.

```bash
uv pip compile backend/requirements.txt --generate-hashes --universal --python-version 3.11 -o backend/requirements.lock
```

**Page:** `npm install <package>@<version>` in `frontend/`, and commit `package-lock.json` too. For `vitest`, npm 10 stops with `Cannot read properties of null`: use `npx npm@11 install` for that one.

Then update the lists in [THIRD-PARTY-NOTICES.md](https://github.com/aneeshkjohny/Asthra/blob/development/THIRD-PARTY-NOTICES.md). It says how.

## Documentation

These pages are Markdown in `docs/`, made into a website by [Zensical](https://zensical.org):

```bash
pip install -r backend/requirements-docs.txt
zensical serve            # http://localhost:8000, follows your changes
zensical build --strict   # writes site/, and fails if a link leads nowhere
```

`site/` and `.cache/` are not committed.

- The pages are also read on GitHub. So use only what works in both: tables, `> [!NOTE]` and Mermaid.
- Pictures are in `docs/images/`: WebP, a window of 1280 × 800 at double size, in the light theme, with made-up data only. Describe each one in its alternative text.

## Release

1. In a pull request, set the version in `backend/app/__init__.py`, the only place that has it. In `CHANGELOG.md`, rename "Unreleased" to that version with the date, such as `## 0.3.0 (2027-01-15)`.
2. After it is merged, tag that commit on `development` and push the tag: `git tag v0.3.0 && git push origin v0.3.0`.
3. The release workflow builds the app, checks that the archive runs, and makes a **draft** with the archive, the lists of its components (CycloneDX) and SHA-256 checksums. Read it, then publish it on GitHub.

`./release.sh` does the same on your computer, without publishing anything.
