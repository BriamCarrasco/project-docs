"""Shared contract for stack scanners.

Every scanner module exposes:
    NAME: str                         e.g. "flutter"
    applies(ctx) -> bool              cheap check: does the project use this stack?
    scan(ctx) -> list[Finding]        findings with their evidence

A Finding is one fact about the project, with where it comes from and how sure we are:
    status = "confirmed"    read from a manifest or a declarative file (pubspec.yaml, pom.xml, Cargo.toml, a CREATE TABLE)
             "heuristic"    matched by a pattern in code: verify before documenting it as a fact
             "unsupported"  the format was found but is not parsed (reported so nobody assumes it was analysed)
Categories used by scan_project.py to merge findings into its sections: stack, dependency, route, ui_route,
screen, model, env, test, i18n, platform, permission, config, migration, workspace, entry, public_api, other.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from common import paths, security


@dataclass
class Finding:
    category: str
    id: str
    source: str
    line: int | None = None
    status: str = "heuristic"
    module: str = ""
    notes: str = ""
    scanner: str = ""

    def to_dict(self) -> dict:
        d = asdict(self)
        d["notes"] = security.redact(d["notes"])
        return d

    @property
    def loc(self) -> str:
        return f"{self.source}:{self.line}" if self.line else self.source


@dataclass
class Context:
    root: Path
    walker: paths.Walker
    files: list[str]
    flags: dict = field(default_factory=dict)
    _cache: dict = field(default_factory=dict)
    _manifest_dirs: set | None = None

    def read(self, rel: str) -> str:
        if rel not in self._cache:
            self._cache[rel] = self.walker.read(rel) or ""
        return self._cache[rel]

    def by_name(self, *names: str) -> list[str]:
        return [f for f in self.files if f.rsplit("/", 1)[-1] in names]

    def by_ext(self, *exts: str) -> list[str]:
        return [f for f in self.files if f.lower().endswith(exts)]

    def under(self, folder: str) -> list[str]:
        folder = folder.strip("/") + "/" if folder.strip("/") else ""
        return [f for f in self.files if f.startswith(folder)]

    def module_of(self, rel: str) -> str:
        """Nearest folder with a manifest: the package/service the file belongs to ('' = root)."""
        if self._manifest_dirs is None:
            self._manifest_dirs = {(f.rsplit("/", 1)[0] if "/" in f else "") for f in self.by_name(*paths.MANIFEST_NAMES, "angular.json")}
        d = rel.rsplit("/", 1)[0] if "/" in rel else ""
        while True:
            if d in self._manifest_dirs:
                return d
            if not d:
                return ""
            d = d.rsplit("/", 1)[0] if "/" in d else ""


def lineno(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def is_test_path(rel: str) -> bool:
    return bool(re.search(r"(^|/)(tests?|__tests__|spec|e2e|cypress|pruebas|fixtures|__mocks__|integration_test)(/|$)|"
                          r"\.(test|spec)\.\w+$|_test\.(py|go|dart)$|(^|/)test_[^/]*\.py$|(Tests?|IT)\.(java|kt)$", rel))


def simple_yaml_sections(text: str) -> dict[str, dict[str, str]]:
    """Conservative YAML reading for manifests like pubspec.yaml: top-level keys and their direct children
    (`key: value`), nothing deeper. Not a YAML parser: anchors, flow style and multi-line values are ignored."""
    out: dict[str, dict[str, str]] = {}
    top = None
    child_indent = None
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        line = raw.split(" #", 1)[0].rstrip()
        indent = len(line) - len(line.lstrip(" "))
        m = re.match(r"^\s*([\w.\-/]+)\s*:\s*(.*)$", line)
        if indent == 0:
            child_indent = None
            if m:
                top = m.group(1)
                out.setdefault(top, {})
                if m.group(2).strip():
                    out[top]["__value__"] = m.group(2).strip().strip("'\"")
            else:
                top = None
            continue
        if top is None or not m:
            continue
        if child_indent is None:
            child_indent = indent
        if indent == child_indent:
            out[top][m.group(1)] = m.group(2).strip().strip("'\"")
    return out
