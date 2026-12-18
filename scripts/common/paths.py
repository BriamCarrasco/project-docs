"""Safe, bounded walking of the analysed project.

- Never follows symbolic links, and never reads a path that resolves outside the root.
- Skips dependency folders, caches, build output and VCS folders (IGNORE_DIRS), plus the project's
  .gitignore rules. The .gitignore support is a documented subset (see IgnoreRules); it is NOT
  equivalent to Git: no global excludes, no core.excludesFile.
- Sensitive files are listed by name (so the docs can warn about them) but their content is never read.
- Files over the size limit are skipped and reported; nothing is silently dropped: see Walker.skipped.
"""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path, PurePosixPath
from typing import Iterator

from . import security

IGNORE_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "bower_components", "vendor", ".venv", "venv",
    "env", "__pycache__", ".mypy_cache", ".pytest_cache", ".tox", "dist", "build", "out",
    "target", "bin", "obj", ".next", ".nuxt", ".svelte-kit", ".angular", ".gradle", ".idea",
    ".vscode", "coverage", ".cache", ".parcel-cache", ".turbo", "storage", "logs", "tmp",
    ".terraform", "Pods", "DerivedData", ".dart_tool", "packages", "cobertura", "htmlcov",
    "lcov-report", "playwright-report", "test-results", "uploads", ".expo", ".pub-cache",
    ".fvm", "Debug", "Release", ".cxx", ".externalNativeBuild",
}
KEEP_DOT_DIRS = {".github", ".gitlab", ".circleci"}
# Names that are build output or runtime data in some stacks but real code in others (Rust `src/bin/`, Flutter
# `lib/data/storage/`). Inside a source folder they are kept; elsewhere they are skipped AND reported.
AMBIGUOUS_DIRS = {"storage", "logs", "tmp", "bin", "out", "env", "uploads", "build", "Debug", "Release"}
SOURCE_DIRS = {"src", "lib", "app", "apps", "source", "sources", "Sources", "packages", "internal", "pkg", "cmd"}
MANIFEST_NAMES = ("package.json", "pyproject.toml", "setup.py", "Cargo.toml", "go.mod", "composer.json",
                  "pubspec.yaml", "pom.xml", "build.gradle", "build.gradle.kts")
MAX_BYTES = 1_000_000
CODE_EXTS = {".py", ".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".java", ".kt", ".cs", ".go", ".rs", ".php", ".rb",
             ".swift", ".dart", ".c", ".h", ".cpp", ".vue", ".svelte", ".scala", ".lua", ".ex", ".exs", ".vb",
             ".razor", ".cshtml", ".sql", ".sh", ".ps1", ".md"}


def ignored_dir(d: Path, ignore_dirs: set[str] = IGNORE_DIRS, rel: str | None = None) -> bool:
    """`packages/` is a dependency cache in .NET/NuGet and Dart, but in a monorepo it holds the project's own code.
    An AMBIGUOUS_DIRS name under a source folder (rel path, from the project root) is code, not output; `storage/`
    is skipped only in a Laravel project (an `artisan` file next to it)."""
    if d.name in KEEP_DOT_DIRS:
        return False
    if d.name.startswith("."):
        return True
    if d.name == "packages":
        try:
            return not any((c / m).exists() for c in d.iterdir() if c.is_dir() for m in MANIFEST_NAMES)
        except OSError:
            return True
    if d.name in AMBIGUOUS_DIRS and ignore_dirs is IGNORE_DIRS:
        if rel is not None and any(part in SOURCE_DIRS for part in rel.split("/")[:-1]):
            return False
        if d.name == "storage":
            return (d.parent / "artisan").exists()
    return d.name in ignore_dirs


def is_within(root: Path, p: Path) -> bool:
    try:
        return p.resolve().is_relative_to(root.resolve())
    except (OSError, ValueError):
        return False


def safe_join(root: Path, rel: str) -> Path | None:
    """root/rel only if rel is relative, has no drive, and resolves inside root without passing a symlink."""
    if not rel or rel.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", rel) or "\x00" in rel:
        return None
    candidate = root / Path(*PurePosixPath(rel.replace("\\", "/")).parts)
    if not is_within(root, candidate):
        return None
    # A symlink anywhere on the way could point outside; refuse it.
    cur = root
    for part in candidate.relative_to(root).parts:
        cur = cur / part
        if cur.is_symlink():
            return None
    return candidate


def rel_posix(root: Path, p: Path) -> str:
    return p.relative_to(root).as_posix()


def _glob_to_regex(pat: str) -> str:
    out, i = "", 0
    while i < len(pat):
        c = pat[i]
        if pat.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
            continue
        if pat.startswith("/**", i) and i + 3 == len(pat):
            out += "(?:/.*)?"
            i += 3
            continue
        if pat.startswith("**", i):
            out += ".*"
            i += 2
            continue
        if c == "*":
            out += "[^/]*"
        elif c == "?":
            out += "[^/]"
        elif c == "[":
            j = pat.find("]", i + 1)
            if j == -1:
                out += re.escape(c)
            else:
                body = pat[i + 1:j].replace("\\", "\\\\")
                if body.startswith("!"):
                    body = "^" + body[1:]
                out += f"[{body}]"
                i = j
        else:
            out += re.escape(c)
        i += 1
    return out


def glob_to_regex(pattern: str) -> re.Pattern:
    """A repo-relative glob (`lib/**`, `src/*.ts`, `pubspec.yaml`, `docs/`) as an anchored regex.
    A pattern ending in `/` or naming a folder matches everything under it."""
    p = pattern.strip().replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    if p.endswith("/"):
        p += "**"
    rx = _glob_to_regex(p)
    if not any(ch in p for ch in "*?["):
        rx += "(?:/.*)?"  # a plain folder name covers its content; a plain file matches itself
    return re.compile("^" + rx + "$")


class IgnoreRules:
    """Subset of .gitignore: comments, blank lines, `!` negation, trailing `/` (folders only), leading or inner
    `/` (anchored to the .gitignore's folder), `*`, `?`, `[…]` and `**`. Nested .gitignore files apply to their
    own folder. Not supported: global excludes and core.excludesFile; escaped trailing spaces."""

    def __init__(self) -> None:
        self.rules: list[tuple[re.Pattern, bool, bool]] = []

    def add(self, base_rel: str, text: str) -> None:
        prefix = re.escape(base_rel.strip("/") + "/") if base_rel.strip("/") else ""
        for raw in text.splitlines():
            line = raw.rstrip()
            if not line or line.startswith("#"):
                continue
            negate = line.startswith("!")
            if negate:
                line = line[1:]
            if line.startswith("\\"):
                line = line[1:]
            dir_only = line.endswith("/")
            line = line.rstrip("/")
            if not line:
                continue
            anchored = "/" in line
            line = line.lstrip("/")
            body = _glob_to_regex(line)
            rx = "^" + prefix + ("" if anchored else "(?:.*/)?") + body + "$"
            self.rules.append((re.compile(rx), negate, dir_only))

    def ignored(self, rel: str, is_dir: bool) -> bool:
        result = False
        for rx, negate, dir_only in self.rules:
            if dir_only and not is_dir:
                continue
            if rx.match(rel):
                result = not negate
        return result


class Walker:
    """Walk `root` safely. `files()` yields repo-relative POSIX paths of regular files that may be inspected
    (sensitive ones included, so their NAMES can be reported: use `read()` to get content, which refuses them).
    Everything left out is recorded in `skipped` as (path, reason)."""

    def __init__(self, root: Path, ignore_dirs: set[str] | None = None, respect_gitignore: bool = True,
                 max_bytes: int = MAX_BYTES, extra_skip: re.Pattern | None = None) -> None:
        self.root = root.resolve()
        self.ignore_dirs = IGNORE_DIRS if ignore_dirs is None else ignore_dirs
        self.respect_gitignore = respect_gitignore
        self.max_bytes = max_bytes
        self.extra_skip = extra_skip
        self.skipped: list[tuple[str, str]] = []
        self.rules = IgnoreRules()
        self._seen_dirs: set[tuple[int, int]] = set()
        self.ignored_listed: set[str] = set()      # gitignored files still listed by name (sensitive or data)
        self.tracked_ignored: set[str] = set()     # versioned files that a .gitignore pattern matches: git keeps them
        self.tracked_dirs: set[str] = set()
        if respect_gitignore and (self.root / ".git").exists():
            self._load_tracked_ignored()
        if respect_gitignore:
            excl = self.root / ".git" / "info" / "exclude"
            if excl.is_file():
                self.rules.add("", excl.read_text(encoding="utf-8", errors="ignore"))

    def _load_tracked_ignored(self) -> None:
        """Ask git (read-only) which versioned files match an ignore pattern. Without git, patterns alone decide."""
        try:
            out = subprocess.run(["git", "-C", str(self.root), "ls-files", "-ci", "--exclude-standard", "-z"],
                                 capture_output=True, timeout=20, check=False)
        except (OSError, subprocess.SubprocessError):
            return
        if out.returncode != 0:
            return
        for rel in out.stdout.decode("utf-8", errors="replace").split("\0"):
            if rel:
                self.tracked_ignored.add(rel)
                parts = rel.split("/")[:-1]
                for i in range(1, len(parts) + 1):
                    self.tracked_dirs.add("/".join(parts[:i]))

    def _skip(self, rel: str, reason: str) -> None:
        self.skipped.append((rel, reason))

    def files(self) -> Iterator[str]:
        for dirpath, dirnames, filenames in os.walk(self.root, followlinks=False):
            d = Path(dirpath)
            rel_dir = "" if d == self.root else d.relative_to(self.root).as_posix()
            try:
                st = d.stat()
                key = (st.st_dev, st.st_ino)
                if key in self._seen_dirs and st.st_ino:
                    dirnames[:] = []
                    continue
                self._seen_dirs.add(key)
            except OSError:
                pass
            if self.respect_gitignore and ".gitignore" in filenames:
                try:
                    self.rules.add(rel_dir, (d / ".gitignore").read_text(encoding="utf-8", errors="ignore"))
                except OSError:
                    pass
            keep = []
            for name in sorted(dirnames):
                sub = d / name
                rel = f"{rel_dir}/{name}" if rel_dir else name
                if sub.is_symlink():
                    self._skip(rel + "/", "symlink (not followed)")
                elif ignored_dir(sub, self.ignore_dirs, rel):
                    if name in AMBIGUOUS_DIRS:
                        self._skip(rel + "/", "ignored folder name (build output or runtime data in most stacks)")
                    continue  # dependency/cache/build folder: expected, not reported one by one
                elif self.respect_gitignore and self.rules.ignored(rel, True) and rel not in self.tracked_dirs:
                    self._skip(rel + "/", "gitignored")
                else:
                    keep.append(name)
            dirnames[:] = keep
            for name in sorted(filenames):
                p = d / name
                rel = f"{rel_dir}/{name}" if rel_dir else name
                if p.is_symlink():
                    self._skip(rel, "symlink (not followed)")
                    continue
                if self.extra_skip and self.extra_skip.search(rel):
                    continue
                if self.respect_gitignore and self.rules.ignored(rel, False) and rel not in self.tracked_ignored:
                    if security.is_sensitive(name) or security.is_data_file(name):
                        self.ignored_listed.add(rel)
                        yield rel  # still listed by name: the docs must warn about it
                    else:
                        self._skip(rel, "gitignored")
                    continue
                yield rel

    def read(self, rel: str, allow_example: bool = True) -> str | None:
        """Content of a file, or None (and a `skipped` entry) when it must not or cannot be read."""
        name = rel.rsplit("/", 1)[-1]
        if security.is_data_file(name):
            return None
        if security.is_sensitive(name) and Path(name).suffix.lower() not in CODE_EXTS:
            return None   # .env, keys, certificates… Source code named "password.ts" is logic: readable, printed redacted
        if security.is_example(name) and not allow_example:
            return None
        p = safe_join(self.root, rel)
        if p is None or not p.is_file():
            self._skip(rel, "outside the root or not a regular file")
            return None
        try:
            size = p.stat().st_size
            if size > self.max_bytes:
                self._skip(rel, f"over the size limit ({size} bytes > {self.max_bytes})")
                return None
            return p.read_text(encoding="utf-8", errors="ignore")
        except OSError as e:
            self._skip(rel, f"unreadable ({type(e).__name__})")
            return None

    def skipped_summary(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for _, reason in self.skipped:
            key = reason.split(" (")[0]
            out[key] = out.get(key, 0) + 1
        return out
