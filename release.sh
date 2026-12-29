#!/bin/sh
# Builds what a release consists of, from the last commit, into release/:
# the app with its UI already built, the lists of its components, and checksums.
#
#   ./release.sh           to try it out
#   ./release.sh v0.3.0    for this tag. Refuses if something is not ready for it
#
# Needs git, GNU tar, Python, Node and pipx. It publishes nothing: .github/workflows/release.yml
# calls it when somebody pushes a tag, and makes a draft of the result.

set -eu
cd "$(dirname "$0")"
TAG="${1:-}"
VERSION="$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' backend/app/__init__.py)"
NAME="asthra-$VERSION"
OUT="$PWD/release"
CYCLONEDX="cyclonedx-bom==9.0.2"

fail() { printf 'Not released: %s\n' "$1" >&2; exit 1; }
# What CHANGELOG.md says about this version.
changes() { awk -v start="## $VERSION " 'index($0, "## ") == 1 { on = index($0 " ", start) == 1; next } on' CHANGELOG.md; }

if [ -n "$TAG" ]; then
  [ "$TAG" = "v$VERSION" ] || fail "the tag is $TAG, but backend/app/__init__.py says $VERSION."
  [ -n "$(changes)" ] || fail "CHANGELOG.md has nothing about $VERSION."
  [ -f LICENSE ] || fail "there is no LICENSE, so nobody would be allowed to use it."
fi

WORK="$(mktemp -d)"
OLLAMA=""
trap '[ -z "$OLLAMA" ] || kill "$OLLAMA"; rm -rf "$WORK"' EXIT
rm -rf "$OUT"
mkdir -p "$OUT" "$WORK/ollama/api" "$WORK/build" "$WORK/list" "$WORK/check" "$WORK/bin"

# The launcher wants a running Ollama with a model: two static answers are enough.
echo '{"version": "0.40.0"}' > "$WORK/ollama/api/version"
echo '{"models": [{"name": "llama3.2:3b"}]}' > "$WORK/ollama/api/tags"
python3 -u -m http.server 0 --bind 127.0.0.1 --directory "$WORK/ollama" > "$WORK/ollama.log" 2>&1 &
OLLAMA=$!
until OLLAMA_URL="$(sed -n 's/.*(\(http:[^)]*\)\/).*/\1/p' "$WORK/ollama.log")"; [ -n "$OLLAMA_URL" ]; do
  kill -0 "$OLLAMA" || fail "the stand-in for Ollama did not start."
  sleep 0.2
done
export OLLAMA_URL

echo "Building $NAME…"
git archive --prefix="$NAME/" HEAD | tar -x -C "$WORK/build"
cd "$WORK/build/$NAME"
./start.sh --setup > "$WORK/log" 2>&1 || { cat "$WORK/log"; fail "the setup failed."; }
cp frontend/package.json frontend/package-lock.json "$WORK/list/"
(cd "$WORK/list" && npm pkg set version="$VERSION" &&
  npm sbom --package-lock-only --sbom-format cyclonedx --omit dev) > "$OUT/$NAME-frontend.cdx.json"
pipx run --spec "$CYCLONEDX" cyclonedx-py requirements backend/requirements.lock \
  --output-reproducible --of JSON -o "$OUT/$NAME-backend.cdx.json"
rm -rf .venv frontend/node_modules
tar --sort=name --owner=0 --group=0 --numeric-owner --mtime="@$(git -C "$OUT/.." log -1 --format=%ct)" \
  -C "$WORK/build" -cf - "$NAME" | gzip -n > "$OUT/$NAME.tar.gz"

echo "Checking that the archive runs, on a computer without Node…"
for tool in /usr/bin/*; do
  case "${tool##*/}" in node | nodejs | npm | npx) ;; *) ln -s "$tool" "$WORK/bin/" ;; esac
done
PYTHON="$(dirname "$(command -v python3)")"
[ ! -e "$PYTHON/node" ] && PATH="$PYTHON:$WORK/bin" || PATH="$WORK/bin"
tar -xzf "$OUT/$NAME.tar.gz" -C "$WORK/check"
"$WORK/check/$NAME/start.sh" --setup > "$WORK/log" 2>&1 || { cat "$WORK/log"; fail "the archive does not run."; }
grep -q "the built UI is up to date" "$WORK/log" || { cat "$WORK/log"; fail "the archive has no built UI."; }

cd "$OUT"
sha256sum -- * > SHA256SUMS
cd ..
changes > "$OUT/notes.md"
echo "In release/:"
ls -l release
