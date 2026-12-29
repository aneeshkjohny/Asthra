#!/bin/sh
# Asthra — interactive first-run setup + one-command launcher.
#
#   ./start.sh            set up (Ollama + a model), build, and serve on :8787
#   ./start.sh --dev      dev mode: Vite on :5173 (HMR) + backend on :8787
#   ./start.sh --setup    run the setup steps only, then stop (don't launch)
#   ./start.sh --yes      no prompts, and no software installed
#   ./start.sh --help     show this help
#
# POSIX-sh compatible: works under dash, bash, or `./start.sh`.
# Prompts only appear on an interactive terminal; piped / CI runs use defaults.

set -u
cd "$(dirname "$0")" || exit 1

# --------------------------------------------------------------- settings --
PORT="${ASTHRA_PORT:-8787}"
OLLAMA_URL="${OLLAMA_URL:-http://localhost:11434}"

# ------------------------------------------------------------------ flags --
DEV=0
SETUP_ONLY=0
ASSUME_YES=0
for a in "$@"; do
  case "$a" in
    --dev) DEV=1 ;;
    --setup) SETUP_ONLY=1 ;;
    --yes|-y) ASSUME_YES=1 ;;
    --help|-h)
      printf '%s\n' \
        "Asthra — a clean, private chat for fully local LLMs (Ollama)." \
        "" \
        "Usage: ./start.sh [options]" \
        "  (no options)   set up Ollama + a model, build the UI, serve on :$PORT" \
        "  --dev          dev mode: Vite :5173 (hot reload) + backend :$PORT" \
        "  --setup        run the setup steps only, then stop (don't launch)" \
        "  --yes, -y      no prompts or software installs (gets a small model if you have none)" \
        "  --help, -h     show this help" \
        "" \
        "Environment:" \
        "  ASTHRA_PORT   backend port            (default 8787)" \
        "  ASTHRA_HOST   bind address            (loopback only: 127.0.0.1 or localhost)" \
        "  OLLAMA_URL    where Ollama is running (default http://localhost:11434)"
      exit 0 ;;
    *) printf 'Unknown option: %s   (try --help)\n' "$a" >&2; exit 2 ;;
  esac
done

INTERACTIVE=0
[ -t 0 ] && [ -t 1 ] && INTERACTIVE=1

# --------------------------------------------------------------------- ui --
if [ -t 1 ]; then
  B="$(printf '\033[1m')"; G="$(printf '\033[32m')"; R="$(printf '\033[31m')"
  Y="$(printf '\033[33m')"; Z="$(printf '\033[0m')"
else
  B=""; G=""; R=""; Y=""; Z=""
fi
step() { printf '\n%s==>%s %s\n' "$B" "$Z" "$1"; }
ok()   { printf '   %s[ok]%s  %s\n' "$G" "$Z" "$1"; }
warn() { printf '   %s[!!]%s  %s\n' "$Y" "$Z" "$1"; }
err()  { printf '   %s[xx]%s  %s\n' "$R" "$Z" "$1"; }
info() { printf '      %s\n' "$1"; }

# confirm "question" -> exit 0 only when a person at the keyboard answers yes
confirm() {
  [ "$INTERACTIVE" = 1 ] && [ "$ASSUME_YES" = 0 ] || return 1
  printf '   %s%s%s [y/N]: ' "$B" "$1" "$Z"
  read -r ans || ans=""
  case "$ans" in
    [Yy] | [Yy][Ee][Ss]) return 0 ;;
    *) return 1 ;;
  esac
}

# -------------------------------------------------- Ollama helpers ---------
# The address saved in the app (Settings, Model server), which the app uses before OLLAMA_URL.
saved_model_server() {
  python3 - "${ASTHRA_DATA_DIR:-backend}/asthra.db" <<'PY' 2>/dev/null
import pathlib, sqlite3, sys
try:
    database = pathlib.Path(sys.argv[1]).resolve().as_uri() + "?mode=ro"
    row = sqlite3.connect(database, uri=True).execute(
        "SELECT value FROM app_settings WHERE key='model_server'").fetchone()
    print(row[0] if row else "")
except sqlite3.Error:
    pass  # no database or table yet: nothing is saved
PY
}

# Whether MODEL_SERVER is the Ollama that 'ollama serve' and 'ollama pull' would reach. It is not on
# another computer, nor on a saved port of its own, which can be an SSH tunnel to one.
model_server_is_ours() {
  python3 - "$MODEL_SERVER" "$OLLAMA_URL" <<'PY' 2>/dev/null
import sys
from urllib.parse import urlsplit
used, default = (urlsplit(address) for address in sys.argv[1:])
sys.exit(used.hostname not in ("localhost", "127.0.0.1", "::1") or used.port != default.port)
PY
}

ollama_server_up() {
  python3 - "$MODEL_SERVER" <<'PY' 2>/dev/null
import sys, urllib.request
try:
    urllib.request.urlopen(sys.argv[1].rstrip('/') + '/api/version', timeout=3)
    sys.exit(0)
except Exception:
    sys.exit(1)
PY
}
ollama_installed() { command -v ollama >/dev/null 2>&1; }

model_names() {
  python3 - "$MODEL_SERVER" <<'PY' 2>/dev/null
import sys, json, urllib.request
try:
    d = json.load(urllib.request.urlopen(sys.argv[1].rstrip('/') + '/api/tags', timeout=5))
    for m in d.get('models', []):
        if m.get('name'):
            print(m['name'])
except Exception:
    pass
PY
}

wait_for_ollama() {
  i=0
  while [ "$i" -lt "$1" ]; do
    ollama_server_up && return 0
    i=$((i + 1))
    sleep 1
  done
  ollama_server_up
}

start_ollama() {
  OLLAMA_LOG_DIR="${XDG_STATE_HOME:-${HOME:?is not set}/.local/state}/asthra"
  OLLAMA_LOG="$OLLAMA_LOG_DIR/ollama.log"
  (umask 077 && mkdir -p "$OLLAMA_LOG_DIR") && chmod 700 "$OLLAMA_LOG_DIR" || return 1
  info "Starting 'ollama serve'  (logs: $OLLAMA_LOG)"
  # Ollama's cloud features stay off, unless cloud models are switched on for Asthra.
  if [ "${ASTHRA_ALLOW_CLOUD_MODELS:-}" = 1 ]; then
    nohup ollama serve >"$OLLAMA_LOG" 2>&1 &
  else
    OLLAMA_NO_CLOUD=1 nohup ollama serve >"$OLLAMA_LOG" 2>&1 &
  fi
  wait_for_ollama 30
}

# Every command is shown before it runs, and runs only after a yes.
install_ollama() {
  if [ "$INTERACTIVE" = 1 ] && [ "$ASSUME_YES" = 0 ]; then
    if command -v brew >/dev/null 2>&1; then
      info "Homebrew can install it:  brew install ollama"
      if confirm "Run that now?" && brew install ollama; then
        return 0
      fi
    fi
    if command -v curl >/dev/null 2>&1; then
      info "Ollama's installer, from ollama.com (it may ask for your password):"
      info "    curl -fsSL https://ollama.com/install.sh | sh"
      if confirm "Run that now?"; then
        curl -fsSL https://ollama.com/install.sh | sh
        return
      fi
    fi
  fi
  info "To install Ollama yourself, see https://ollama.com/download, then re-run ./start.sh"
  return 1
}

pull_model() {
  info "Pulling '$1' — this can take a few minutes…"
  if ollama pull "$1"; then
    ok "Installed '$1'."
  else
    warn "Pull failed. Retry later with:  ollama pull $1"
  fi
}

# The models backend/models.json suggests, smallest first: name, size in GB and what it is good at.
suggested_models() {
  python3 - backend/models.json <<'PY'
import json, sys
for m in json.load(open(sys.argv[1], encoding="utf-8"))["models"]:
    if m["suggested"]:
        print(m["name"], m["suggested"]["download_gb"], m["suggested"]["why"], sep="\t")
PY
}
suggested() { suggested_models | sed -n "$1p" | cut -f "$2"; }  # suggested LINE FIELD

choose_and_pull() {
  info "Pick a model to download (or type a custom Ollama model name):"
  suggested_models | awk -F '\t' -v b="$B" -v z="$Z" \
    '{ printf "   %s %d)%s  %-15s %-36s (~%s GB)\n", b, NR, z, $1, $3, $2 }'
  custom=$(($(suggested_models | wc -l) + 1))
  printf '   %s %d)%s  %-15s %s\n' "$B" "$custom" "$Z" "custom…" "e.g. mistral, phi3, llama3.1"
  printf '   Choose [1-%d, default 1]: ' "$custom"
  if ! read -r choice; then
    warn "Nothing chosen — nothing downloaded."
    return 1
  fi
  case "$choice" in
    "") target="$(suggested 1 1)" ;;
    "$custom")
      printf '   Model name: '
      read -r target || target=""
      if [ -z "$target" ]; then
        warn "No model name given — nothing pulled."
        return 1
      fi
      ;;
    [1-9]) target="$(suggested "$choice" 1)" ;;
    *) target="$choice" ;;
  esac
  if [ -z "$target" ]; then
    warn "There is no choice $choice — nothing pulled."
    return 1
  fi
  pull_model "$target"
}

# =============================================================== banner ====
printf '\n%sAsthra%s — a clean, private chat for local LLMs (Ollama)\n' "$B" "$Z"

# -------------------------------------------------------- 1. python ========
step "1/5  Python backend"
NEED_PYTHON="Install Python 3.11 or newer (Debian or Ubuntu: sudo apt install python3 python3-venv), then re-run."
if ! command -v python3 >/dev/null 2>&1; then
  err "python3 not found. $NEED_PYTHON"
  exit 1
fi
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
  err "$(python3 --version 2>&1) is too old. $NEED_PYTHON"
  exit 1
fi

# The backend runs from its own environment, so nothing is installed into the system's Python.
VENV=".venv"
VENV_PY="$VENV/bin/python"
venv_runs() { "$VENV_PY" -c 'import sys; sys.exit(sys.version_info < (3, 11))' >/dev/null 2>&1; }
venv_has_pip() { "$VENV_PY" -m pip --version >/dev/null 2>&1; }

if ! venv_runs || ! venv_has_pip; then
  info "Setting up the Python environment in $VENV…"
  # One that runs but has no pip (made by another tool) only needs pip added. Else rebuild it.
  venv_runs && "$VENV_PY" -m ensurepip >/dev/null 2>&1
  venv_has_pip || python3 -m venv --clear "$VENV"
  if ! venv_has_pip; then
    err "Could not create the Python environment in $VENV."
    info "On Debian or Ubuntu: sudo apt install python3-venv, then re-run."
    exit 1
  fi
fi

# Install again when the lock file or the Python version changes.
STAMP="$VENV/.requirements.sha256"
wanted="$("$VENV_PY" -c 'import hashlib, sys
print("%d.%d" % sys.version_info[:2], hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest())' \
  backend/requirements.lock)"
if [ "$(cat "$STAMP" 2>/dev/null)" = "$wanted" ]; then
  ok "backend dependencies present"
else
  info "Installing backend dependencies…"
  if "$VENV_PY" -m pip install --require-hashes -r backend/requirements.lock; then
    printf '%s\n' "$wanted" > "$STAMP"
    ok "backend dependencies installed"
  else
    err "Could not install backend dependencies (see backend/requirements.lock)."
    exit 1
  fi
fi

# ------------------------------------------------------ 2. frontend dep ====
step "2/5  Frontend (Node.js)"
digest() {  # one checksum over the given files and everything in the given folders
  python3 - "$@" <<'PY'
import hashlib, pathlib, sys
files = []
for name in sys.argv[1:]:
    path = pathlib.Path(name)
    files += [f for f in path.rglob("*") if f.is_file()] if path.is_dir() else [path] if path.is_file() else []
checksum = hashlib.sha256()
for f in sorted(files):
    data = f.read_bytes()
    checksum.update(f"{f.as_posix()}\0{len(data)}\0".encode() + data)
print(checksum.hexdigest())
PY
}

# The UI is built again whenever something it is built from has changed.
UI_BUILT="frontend/dist/index.html"
UI_STAMP="frontend/dist/.source.sha256"
ui_sum="$(digest frontend/src frontend/public frontend/index.html frontend/package.json \
  frontend/package-lock.json frontend/vite.config.ts frontend/tsconfig.json)"
BUILD=0
if [ "$DEV" = 1 ] || [ ! -f "$UI_BUILT" ] || [ "$(cat "$UI_STAMP" 2>/dev/null)" != "$ui_sum" ]; then
  BUILD=1
fi

node_version="$(node --version 2>/dev/null)"
node_major="$(printf '%s\n' "$node_version" | sed -n 's/^v\([0-9][0-9]*\)\..*/\1/p')"
NEED_NODE="Install Node 18 or newer to build the UI."
if [ "$BUILD" = 0 ]; then
  ok "the built UI is up to date"
elif [ -z "$node_version" ]; then
  if [ "$DEV" = 0 ] && [ -f "$UI_BUILT" ]; then
    warn "node not found: serving the UI built earlier, which may be older than its sources."
    BUILD=0
  else
    err "node not found. $NEED_NODE"
    exit 1
  fi
elif [ "${node_major:-0}" -lt 18 ]; then
  err "Node $node_version is too old. $NEED_NODE"
  exit 1
else
  DEPS_STAMP="frontend/node_modules/.lock.sha256"
  lock_sum="$(digest frontend/package-lock.json)"
  if [ "$(cat "$DEPS_STAMP" 2>/dev/null)" != "$lock_sum" ]; then
    info "Installing npm dependencies…"
    if (cd frontend && npm ci --no-audit --no-fund); then
      printf '%s\n' "$lock_sum" > "$DEPS_STAMP"
    else
      err "Could not install the frontend packages (see above)."
      exit 1
    fi
  fi
  ok "node $node_version present"
fi

# ----------------------------------------------------------- 3. ollama =====
step "3/5  Ollama (local model runtime)"
SAVED_SERVER="$(saved_model_server)"
MODEL_SERVER="${SAVED_SERVER:-$OLLAMA_URL}"
OURS=0
model_server_is_ours && OURS=1
CHANGE_IT="change the address in the app: Settings, Model server."
if ollama_server_up; then
  ok "Ollama is running at $MODEL_SERVER"
elif [ "$OURS" = 0 ]; then
  : # nothing here can start it
elif ollama_installed; then
  info "Ollama is installed but not running — starting it (local prerequisite)…"
  if start_ollama; then
    ok "Ollama is up"
  else
    warn "Ollama is still starting — check $OLLAMA_LOG"
  fi
else
  warn "Ollama was not found on this system."
  if install_ollama; then
    hash -r 2>/dev/null || true
    if start_ollama; then
      ok "Ollama is up"
    else
      warn "Ollama is still starting — check $OLLAMA_LOG"
    fi
  fi
fi

UP=1
if ! ollama_server_up; then
  UP=0
  if [ "$OURS" = 1 ] && [ -z "$SAVED_SERVER" ]; then
    err "Ollama is not reachable at $MODEL_SERVER."
    info "Start it ('ollama serve') or point OLLAMA_URL at a running instance, then re-run."
    exit 1
  fi
  warn "Ollama does not answer at $MODEL_SERVER. Starting Asthra anyway."
  info "Start Ollama there, or $CHANGE_IT"
fi

# ---------------------------------------------------------------- 4. model =
step "4/5  Model"
count="$(model_names | grep -c . || true)"
if [ "$UP" = 0 ]; then
  warn "Skipped: Ollama does not answer."
elif [ "${count:-0}" -ge 1 ] 2>/dev/null; then
  ok "Found $count model(s) you can chat with:"
  model_names | while IFS= read -r n; do
    if [ -n "$n" ]; then
      info "  • $n"
    fi
  done
  info "You can switch models anytime in the app (top-right corner)."
elif [ "$OURS" = 0 ]; then
  warn "There are no models at $MODEL_SERVER yet. Get one there with:  ollama pull $(suggested 1 1)"
else
  warn "No models are installed yet — you'll need at least one to chat."
  if [ "$ASSUME_YES" = 1 ]; then
    info "Downloading $(suggested 1 1), the smallest suggested model (about $(suggested 1 2) GB)."
    pull_model "$(suggested 1 1)"
  elif [ "$INTERACTIVE" = 1 ]; then
    choose_and_pull
  else
    info "Non-interactive: skipped. Grab one later with:  ollama pull <name>"
  fi
fi

# ------------------------------------------------------------ 5. build =====
step "5/5  Frontend build"
if [ "$DEV" = 1 ]; then
  ok "dev mode: Vite serves the UI from its sources"
elif [ "$BUILD" = 0 ]; then
  ok "nothing to build"
else
  info "Building the UI…"
  if (cd frontend && npm run build); then
    printf '%s\n' "$ui_sum" > "$UI_STAMP"
    ok "frontend built"
  else
    err "The UI did not build (see above). Not starting with an out of date one."
    exit 1
  fi
fi

# ----------------------------------------------------------------- summary =
printf '\n%sSetup complete.%s\n' "$B" "$Z"
if [ "$SETUP_ONLY" = 1 ]; then
  info "Stopped here (--setup). Launch with './start.sh' whenever you're ready."
  exit 0
fi

# ------------------------------------------------------------- launch ======
BACKEND_PID=""
FRONT_PID=""
cleanup() {
  trap - EXIT
  [ -n "$BACKEND_PID" ] && kill "$BACKEND_PID" 2>/dev/null
  [ -n "$FRONT_PID" ] && kill "$FRONT_PID" 2>/dev/null
  wait 2>/dev/null
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# Waits for the server to answer, then says what, if anything, stops it answering a chat.
report_readiness() {
  tries=0
  while kill -0 "$BACKEND_PID" 2>/dev/null && [ "$tries" -lt 60 ]; do
    if missing=$("$VENV_PY" - "$PORT" <<'PY'
import json, sys, urllib.error, urllib.request

opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # never through a proxy
try:
    try:
        body = opener.open(f"http://127.0.0.1:{sys.argv[1]}/api/ready", timeout=10).read()
    except urllib.error.HTTPError as e:  # 503: running, and the body says why it is not ready
        body = e.read()
    print(" ".join(name for name, passed in json.loads(body)["checks"].items() if not passed))
except (OSError, ValueError, KeyError):
    sys.exit(1)  # not answering yet
PY
    ); then
      if [ -z "$missing" ]; then
        ok "Asthra is ready"
        return
      fi
      warn "Asthra is running, but cannot answer yet:"
      for check in $missing; do
        case "$check" in
          ollama)
            if [ "$OURS" = 1 ]; then
              info "Ollama is not answering. Start it with: ollama serve"
            else
              info "Ollama is not answering at $MODEL_SERVER. Start it there, or $CHANGE_IT"
            fi ;;
          model) info "There is no model to chat with. Get one with: ollama pull $(suggested 1 1)" ;;
          database) info "The database cannot be read. See 'Backup and Recovery' in README.md" ;;
          data_folder) info "The data folder cannot be written to" ;;
          *) info "$check" ;;
        esac
      done
      return
    fi
    tries=$((tries + 1))
    sleep 0.5
  done
}

if [ "$DEV" = 1 ]; then
  step "Launching (dev mode)"
  info "Backend  →  http://localhost:$PORT"
  info "Frontend →  http://localhost:5173   (Vite hot reload)"
  info "Open the frontend URL above.  Ctrl-C to stop both."
  "$VENV_PY" backend/main.py &
  BACKEND_PID=$!
  report_readiness
  # Vite itself rather than through npm, so that stopping this process stops it.
  (cd frontend && exec node_modules/.bin/vite) &
  FRONT_PID=$!
  wait
else
  step "Launching"
  "$VENV_PY" backend/main.py &
  BACKEND_PID=$!
  report_readiness
  info "Open http://localhost:$PORT in your browser.  Ctrl-C to stop."
  wait "$BACKEND_PID"
fi
