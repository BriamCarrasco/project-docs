"""Shared helpers: build throw-away projects, run the scripts as a user would, and prove they changed nothing."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
SCRIPTS = SKILL / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

# Fake secrets are assembled at run time so the skill's own repository never contains a token-shaped string.
FAKE_GITHUB_TOKEN = "gh" + "p_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"
FAKE_PASSWORD = "Sup3r" + "-S3cret!" + "2026"


def write_tree(root: Path, files: dict[str, str | bytes]) -> None:
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            p.write_bytes(content)
        else:
            p.write_text(content, encoding="utf-8")


def snapshot(root: Path) -> dict[str, str]:
    """Hash of every file (including .git) — to prove a script did not modify the project."""
    out = {}
    for dirpath, _, filenames in os.walk(root):
        for f in filenames:
            p = Path(dirpath) / f
            out[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def run(script: str, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    return subprocess.run([sys.executable, str(SCRIPTS / script), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", cwd=cwd, env=env, timeout=120)


def run_json(script: str, *args: str) -> tuple[int, dict]:
    r = run(script, *args, "--json")
    try:
        return r.returncode, json.loads(r.stdout)
    except json.JSONDecodeError as e:
        raise AssertionError(f"not JSON (exit {r.returncode}): {r.stdout[:400]} {r.stderr[:400]}") from e


def git_available() -> bool:
    return shutil.which("git") is not None


def git(root: Path, *args: str) -> str:
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@example.com")
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, env=env)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr}")
    return r.stdout


class ProjectCase(unittest.TestCase):
    """A test with a fresh temporary project in self.root."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="pdocs-test-")
        self.root = Path(self._tmp.name) / "proyecto"
        self.root.mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def files(self, tree: dict[str, str | bytes]) -> None:
        write_tree(self.root, tree)
