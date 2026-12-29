"""Settings are read in one place, and a bad number is explained instead of crashing."""
import os
import pathlib
import subprocess
import sys

import pytest

BACKEND = pathlib.Path(__file__).resolve().parent.parent


def load(tmp_path, **settings):
    """Import the settings in a new process, as starting the server would."""
    code = ("from app import config as c; print(c.PORT, c.MAX_UPLOAD_MB, c.MAX_EXTRACT_CHARS, "
            "c.MAX_OCR_PAGES, c.PROJECT_DOCS_LIMIT, c.OCR_MODEL)")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("ASTHRA_", "OLLAMA_"))}
    env.update(ASTHRA_DATA_DIR=str(tmp_path), **settings)
    return subprocess.run([sys.executable, "-c", code], cwd=BACKEND,  # noqa: S603 - our own code
                          env=env, capture_output=True, text=True, timeout=60)


def test_defaults(tmp_path):
    result = load(tmp_path, ASTHRA_PORT="")  # set but empty counts as not set
    assert result.stdout.split() == ["8787", "100", "20000", "6", "120000",
                                     "glm-ocr:latest"], result.stderr


def test_values_are_read(tmp_path):
    result = load(tmp_path, ASTHRA_PORT="9000", ASTHRA_MAX_UPLOAD_MB="5", ASTHRA_MAX_EXTRACT_CHARS="10",
                  ASTHRA_MAX_OCR_PAGES="0", ASTHRA_PROJECT_DOCS_LIMIT="80", ASTHRA_OCR_MODEL="reader:1b")
    assert result.stdout.split() == ["9000", "5", "10", "0", "80", "reader:1b"], result.stderr


@pytest.mark.parametrize("name, value, said", [
    ("ASTHRA_PORT", "abc", "ASTHRA_PORT must be a number (got 'abc')"),
    ("ASTHRA_PORT", "70000", "ASTHRA_PORT must be between 1 and 65535 (got 70000)"),
    ("ASTHRA_MAX_UPLOAD_MB", "1.5", "ASTHRA_MAX_UPLOAD_MB must be a number (got '1.5')"),
    ("ASTHRA_MAX_UPLOAD_MB", "0", "ASTHRA_MAX_UPLOAD_MB must be between 1 and"),
    ("ASTHRA_MAX_EXTRACT_CHARS", "-1", "ASTHRA_MAX_EXTRACT_CHARS must be between"),
    ("ASTHRA_MAX_FILE_CHARS", "0", "ASTHRA_MAX_FILE_CHARS must be between"),
    ("ASTHRA_MAX_OCR_PAGES", "many", "ASTHRA_MAX_OCR_PAGES must be a number"),
    ("ASTHRA_PROJECT_DOCS_LIMIT", "x", "ASTHRA_PROJECT_DOCS_LIMIT must be a number"),
])
def test_a_bad_number_says_what_is_wrong(tmp_path, name, value, said):
    result = load(tmp_path, **{name: value})
    assert result.returncode == 1
    assert said in result.stderr
    assert "Traceback" not in result.stderr


def test_only_config_reads_the_environment():
    readers = [p.relative_to(BACKEND).as_posix() for p in (BACKEND / "app").rglob("*.py")
               if "os.environ" in p.read_text() or "getenv" in p.read_text()]
    assert readers == ["app/config.py"]
