#!/usr/bin/env python3
"""Validate the Markdown documentation of a project. Read-only: it never modifies the project.

Usage:
    python check_docs.py <project_root> [--files a.md b.md ...] [--bilingual]
                         [--viewer auto|github|docsify|mkdocs] [--json [PATH]] [--summary]

--summary keeps every error in full and groups the warnings by code (count and the first 3), for a short report
during a run; the checks and the exit code are the same.

Checks every README*/CHANGELOG*/CONTRIBUTING*/SECURITY* (up to 3 folders deep) and every .md under a docs/ folder.

ERRORS (exit code 1)
  - broken relative links and images (inline, reference-style and HTML src/href), percent-encoding decoded
  - #anchors that no viewer generates for the target heading (see --viewer)
  - unclosed code fences (CommonMark rules: ```` can wrap ```; ~~~ and ``` do not close each other)
  - `npm|pnpm|yarn|bun run <script>`, `npm test|start`, `yarn|pnpm <script>` and `make [-C dir] <target>` that do not
    exist in the package.json / Makefile of the folder where the command runs (`cd`, --prefix, -C, --workspace,
    yarn workspace). Static check only: the command is never executed.
  - text that looks like a real secret (the value is never printed)
  - EN/ES pair with different structure; with --bilingual, a document without its pair
  - coverage inventories (docs/**/.inventario-*.md), item by item — see "Inventories" below
WARNINGS
  - an anchor that works in another viewer but not in the one the project uses
  - TODO, "Pendiente de confirmar" and pending screenshots ([CAPTURA: …]); a TODO or pending note without
    "responde: <rol>" gets its own code (todo-no-owner, pending-no-owner). A word only mentioned in `code` or in
    quotes ("los `TODO`") is not a marker, unless the quoted text is a full one (`TODO: …`); "Pendiente de
    confirmar" counts only as the marker, with its colon
  - published *Inferido* claims and sections that collect unconfirmed assumptions ("Supuestos sin confirmar");
    the SRS section "Supuestos y dependencias" is not flagged
  - documents loose in docs/ when the project uses numbered folders (docs/NN-tema/)
  - empty sections; `path/file.ext` references to source files that do not exist
  - a script that exists only in another folder's package.json than the one the command runs in
  - EN/ES pair without a language switcher in the first lines

Inventories (`.inventario-*.md`). Each item: `- [x] <ID opcional> Descripción — `ruta/archivo.ext` → [§N](DOC.md#ancla)`
  States: [x] covered · [ ] pending · [-] excluded (needs "Excluido: <motivo>") · [?] not verifiable
  (needs "No verificable: <motivo>"). Sources: repo-relative files that must exist inside the root (names without
  extension, like Makefile, are fine), optionally with `:42`, `:42-60` (line range, checked against the file length)
  or `::Simbolo` (checked as plain text in the file: no semantic resolution). A covered item must link a section
  (#anchor) of a real Markdown document of the docs set. Duplicate IDs are errors; apparent duplicates and items that
  bundle several things are warnings. The declared "Total: N" must match. COMPLETE = no pending, no "not verifiable",
  no invalid items. This is STRUCTURAL coverage: the script also warns when the linked section does not mention the
  item (heuristic), but it cannot prove the section explains the behaviour, nor that the inventory is exhaustive.

--files: per-file checks only run on those files; inventories only if they are listed; the folder-layout check is
global and is skipped. Links are still resolved against the whole project.

Exit codes: 0 no errors · 1 errors found (or no documentation to check) · 2 bad arguments, invalid root, a file
passed with --files that does not exist, or an internal error.
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import posixpath
import re
import shlex
import sys
import urllib.parse
from fnmatch import fnmatch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import markdown as md  # noqa: E402
from common import paths, reporting, security  # noqa: E402
from common.reporting import UsageError  # noqa: E402

INVENTORY_GLOB = ".inventario-*.md"
DOCS_ROOT_OK = {"readme.md", "_sidebar.md", "_navbar.md", "_coverpage.md", "index.md", "home.md"}
ROOT_DOC_RE = re.compile(r"(readme|changelog|contributing|security|code_of_conduct)", re.I)
TODO_RE = re.compile(r"\bTODO\b|\bPENDIENTE:")  # case-sensitive: "todo"/"Pendiente" are normal Spanish words
SHOT_RE = re.compile(r"\[(CAPTURA|SCREENSHOT)\s*:", re.I)
PENDING_RE = re.compile(r"Pendiente de confirmar\s*:|To be confirmed\s*:", re.I)   # the marker, not the phrase
# Text that only mentions a marker ("los `TODO`", "el aviso \"Pendiente de confirmar\"") is not a marker.
MENTION_RE = re.compile(r"`[^`]*`|\"[^\"\n]*\"|«[^»\n]*»|“[^”\n]*”")
# …unless the quoted or code text is itself a full marker: `TODO: confirmar … — responde: …`.
MARKER_START_RE = re.compile(r"[`\"«“]\s*(?:TODO\s*:|PENDIENTE:|(?:⚠️\s*)?(?:Pendiente de confirmar|To be confirmed)\s*:)", re.I)
OWNER_RE = re.compile(r"\b(responde|responsable|owner|answers?)\s*:", re.I)
# The evidence level, capitalised as the skill writes it; lowercase "inferido" is ordinary Spanish.
INFERRED_RE = re.compile(r"\bInferid[oa]s?\b|\bInferred\b")
LEVELS_RE = re.compile(r"\b(Verificad[oa]|Observad[oa]|Confirmad[oa]|Inferid[oa]|Propuest[oa]|No verificable|"
                       r"Verified|Observed|Confirmed|Inferred|Proposed|Not verifiable)\b")
# A section that collects unconfirmed assumptions. The SRS section "Supuestos y dependencias" is legitimate.
ASSUMPTIONS_HEADING_RE = re.compile(r"^(?:[\d.]+\s*)?(?:supuestos|assumptions)\b(?!\s+(?:y|and)\s+dependencias|\s+and\s+dependencies)", re.I)
LINK_RE = re.compile(r"!?\[(?:[^\]\[]|\[[^\]]*\])*\]\(\s*<?([^)\s>]*)>?(?:\s+\"[^\"]*\")?\s*\)")
REF_DEF_RE = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*<?(\S+?)>?(?:\s|$)")
HTML_LINK_RE = re.compile(r"<(?:a|img)\b[^>]*?\b(?:href|src)=\"([^\"]+)\"", re.I)
ITEM_RE = re.compile(r"^\s*[-*]\s+\[([ xX?\-])\]\s+(.*)$")
ITEM_ID_RE = re.compile(r"^(?:\*\*|`)?([A-Z][A-Z0-9]{0,9}-\d{1,5}[A-Za-z0-9.\-]*)(?:\*\*|`)?(?=[:.\s]|$)")
SRC_SPEC_RE = re.compile(r"^(?P<path>.+?)(?:(?::|#L)(?P<l1>\d+)(?:-L?(?P<l2>\d+))?|::(?P<sym>[A-Za-z_][\w.$]*))?$")
MD_LINK_IN_ITEM = re.compile(r"\[[^\]]*\]\(\s*<?([^)\s>]*)>?\s*\)")
# A code citation in prose: a path (full or partial, e.g. `servicios/escanear.ts`) with optional lines `:12`,
# `:12-20`, `:12,40` or `:12-20,40`. Partial paths are resolved against the repository by suffix.
CITE_RE = re.compile(r"^(?P<path>[\w@.\-\[\]()]+(?:/[\w@.\-\[\]()]+)*\.[A-Za-z0-9]{1,8})"
                     r"(?::(?P<lines>\d+(?:-\d+)?(?:,\s*\d+(?:-\d+)?)*))?$")
SHELL_INFO = {"", "bash", "sh", "shell", "zsh", "console", "terminal", "powershell", "ps1", "pwsh", "cmd", "bat", "batch"}
LANG_SUFFIX = re.compile(r"\.(es|en)\.md$", re.I)
PM_BUILTINS = {"install", "i", "add", "remove", "rm", "up", "update", "upgrade", "dlx", "exec", "create", "init", "why",
               "list", "ls", "outdated", "audit", "publish", "link", "unlink", "store", "config", "set", "import",
               "rebuild", "prune", "patch", "patch-commit", "info", "workspace", "workspaces", "global", "cache",
               "dedupe", "licenses", "login", "logout", "pack", "version", "versions", "help", "node", "env", "fetch",
               "deploy", "setup", "bin", "root", "server", "self-update", "policies", "plugin", "constraints", "npm",
               "explain", "search", "doctor", "approve-builds", "completion", "x", "ci"}
STOPWORDS = {"desde", "hasta", "sobre", "entre", "cuando", "donde", "puede", "pueden", "tiene", "tienen", "según",
             "también", "solo", "sólo", "están", "estas", "estos", "otros", "otras", "cada", "todas", "todos",
             "with", "from", "that", "this", "which", "their", "there", "pantalla", "botón", "campo", "mensaje",
             "acción", "opción", "sección", "lista", "muestra", "permite"}


class Report:
    def __init__(self) -> None:
        self.errors: list[dict] = []
        self.warnings: list[dict] = []

    def _add(self, bucket: list, code: str, file: str, line: int | None, msg: str) -> None:
        bucket.append({"code": code, "file": file, "line": line, "message": security.redact(msg)})

    def error(self, code: str, file: str, line: int | None, msg: str) -> None:
        self._add(self.errors, code, file, line, msg)

    def warn(self, code: str, file: str, line: int | None, msg: str) -> None:
        self._add(self.warnings, code, file, line, msg)


def fmt(f: dict) -> str:
    loc = f"{f['file']}:{f['line']}" if f.get("line") else f["file"]
    return f"{loc}: {f['message']}"


# --------------------------------------------------------------------------- project facts

def collect_files(root: Path, files: list[str], max_depth: int = 3) -> list[Path]:
    """README/CHANGELOG/CONTRIBUTING… at any level up to max_depth (monorepos) + every .md under a docs/ folder."""
    out = []
    for rel in files:
        if not rel.lower().endswith(".md"):
            continue
        parts = rel.split("/")
        name = parts[-1]
        if len(parts) - 1 <= max_depth and ROOT_DOC_RE.match(name):
            out.append(root / rel)
        elif "docs" in parts[:-1]:
            out.append(root / rel)
    return sorted(out)


def detect_viewer(root: Path, files: list[str]) -> str:
    if (root / "mkdocs.yml").is_file() or (root / "mkdocs.yaml").is_file():
        return "mkdocs"
    for rel in files:
        parts = rel.split("/")
        if "docs" not in parts[:-1]:
            continue
        if parts[-1] == "_sidebar.md":
            return "docsify"
        if parts[-1] == "index.html":
            try:
                if "docsify" in (root / rel).read_text(encoding="utf-8", errors="ignore"):
                    return "docsify"
            except OSError:
                pass
    return "github"


class CodeIndex:
    """Repository files by name, to resolve partial citations (`odoo/movimientos.ts:91`) and check their lines."""

    def __init__(self, root: Path, files: list[str]) -> None:
        self.root = root
        self.by_name: dict[str, list[str]] = {}
        for rel in files:
            self.by_name.setdefault(rel.rsplit("/", 1)[-1], []).append(rel)
        self._lines: dict[str, int] = {}

    def candidates(self, path_s: str) -> list[str]:
        p = paths.safe_join(self.root, path_s)
        if p is not None and p.is_file():   # also files the walker skips (generated, ignored), if present on disk
            return [path_s]
        name = path_s.rsplit("/", 1)[-1]
        return [r for r in self.by_name.get(name, []) if r == path_s or r.endswith("/" + path_s)]

    def line_count(self, rel: str) -> int:
        if rel not in self._lines:
            try:
                self._lines[rel] = len((self.root / rel).read_text(encoding="utf-8", errors="ignore").splitlines())
            except OSError:
                self._lines[rel] = 0
        return self._lines[rel]


def check_citation(span: str, root: Path, index: CodeIndex, rep: "Report", rel: str, ln: int) -> None:
    """A cited line outside its file is an ERROR: it is the cheapest false claim to catch before a review."""
    m = CITE_RE.match(span)
    if not m or re.search(r"[*{}<>$ ]", span):
        return
    path_s, lines = m.group("path"), m.group("lines")
    cands = index.candidates(path_s)
    if not cands:
        first = path_s.split("/")[0]
        if "/" in path_s and (root / first).is_dir() and paths.safe_join(root, path_s) is not None:
            rep.warn("source-ref-missing", rel, ln, f"`{span}` does not exist in the repository")
        elif "/" in path_s and lines:
            rep.warn("source-ref-unresolved", rel, ln, f"`{span}`: no repository file ends with `{path_s}`")
        return
    if not lines:
        return
    top = max(int(x) for x in re.findall(r"\d+", lines))
    if all(index.line_count(c) < top for c in cands):
        sizes = ", ".join(f"`{c}` {index.line_count(c)}" for c in cands[:3])
        rep.error("source-line-out-of-range", rel, ln,
                  f"`{span}` cites line {top}, but the file is shorter ({sizes} lines) — open it and fix the citation")


class Commands:
    """package.json scripts and Makefile targets per folder, to check documented commands statically."""

    def __init__(self, root: Path, files: list[str]) -> None:
        self.pkgs: dict[str, dict] = {}
        self.makes: dict[str, tuple[set[str], bool]] = {}
        for rel in files:
            name = rel.rsplit("/", 1)[-1]
            d = rel.rsplit("/", 1)[0] if "/" in rel else ""
            if name == "package.json":
                try:
                    data = json.loads((root / rel).read_text(encoding="utf-8", errors="ignore") or "{}")
                except (json.JSONDecodeError, OSError):
                    continue
                self.pkgs[d] = {"name": data.get("name"), "scripts": set((data.get("scripts") or {}).keys()),
                                "has_server_js": (root / d / "server.js").is_file()}
            elif name in ("Makefile", "makefile", "GNUmakefile"):
                text = (root / rel).read_text(encoding="utf-8", errors="ignore")
                targets = set()
                for m in re.finditer(r"^([A-Za-z0-9_\-./%$(){}]+(?:[ \t]+[A-Za-z0-9_\-./%$(){}]+)*)[ \t]*:(?!=)", text, re.M):
                    targets |= set(m.group(1).split())
                dynamic = bool(re.search(r"^\s*-?include\b|^%[^:]*:", text, re.M)) or any("$" in t or "%" in t for t in targets)
                self.makes[d] = (targets, dynamic)

    def where_script(self, script: str) -> list[str]:
        return sorted(d or "." for d, p in self.pkgs.items() if script in p["scripts"])

    def pkg_for_workspace(self, ws: str, cwd: str) -> str | None:
        for d, p in self.pkgs.items():
            if p.get("name") == ws:
                return d
        cand = norm_rel(posixpath.join(cwd, ws))
        return cand if cand in self.pkgs else None


def norm_rel(p: str) -> str | None:
    p = posixpath.normpath(p.replace("\\", "/")) if p else ""
    if p in (".", ""):
        return ""
    if p.startswith("..") or p.startswith("/"):
        return None
    return p


# --------------------------------------------------------------------------- command checks

def tokens_of(segment: str) -> list[str]:
    try:
        return shlex.split(segment, posix=True)
    except ValueError:
        return segment.split()


def check_command_line(line: str, state: dict, cmds: Commands, rep: Report, rel: str, ln: int, lenient: bool) -> None:
    """state['cwd']: folder (repo-relative) where the block runs; None = unknown."""
    line = re.sub(r"^\s*(?:\$|>|PS[^>]*>|#)\s+", "", line)
    for segment in re.split(r"&&|\|\||;|\|", line):
        toks = tokens_of(segment.strip())
        if not toks:
            continue
        head = toks[0]
        if head == "cd" and len(toks) > 1:
            target = toks[1]
            if re.search(r"[$~%<{]", target) or os.path.isabs(target) or re.match(r"^[A-Za-z]:", target):
                state["cwd"] = None
            elif state["cwd"] is not None:
                state["cwd"] = norm_rel(posixpath.join(state["cwd"], target))
            continue
        if head in ("npm", "pnpm", "yarn", "bun") and cmds.pkgs:
            check_pm(head, toks[1:], state, cmds, rep, rel, ln, lenient)
        elif head in ("make", "gmake") and cmds.makes:
            check_make(toks[1:], state, cmds, rep, rel, ln, lenient)


def check_pm(pm: str, args: list[str], state: dict, cmds: Commands, rep: Report, rel: str, ln: int, lenient: bool) -> None:
    prefix = workspace = None
    recursive = False
    pos: list[str] = []
    i = 0
    while i < len(args):
        a = args[i]
        if a in ("--prefix", "-C", "--dir", "--cwd") and i + 1 < len(args):
            prefix = args[i + 1]
            i += 2
            continue
        if a.startswith(("--prefix=", "--dir=", "--cwd=")):
            prefix = a.split("=", 1)[1]
        elif a in ("-w", "--workspace", "--filter", "-F") and i + 1 < len(args):
            workspace = args[i + 1]
            i += 2
            continue
        elif a.startswith(("--workspace=", "--filter=")):
            workspace = a.split("=", 1)[1]
        elif a in ("-r", "--recursive", "--workspaces", "-ws", "--if-present"):
            recursive = recursive or a != "--if-present"
        elif a.startswith("-"):
            pass
        else:
            pos.append(a)
        i += 1
    if pm == "yarn" and len(pos) >= 2 and pos[0] == "workspace":
        workspace, pos = pos[1], pos[2:]
    if not pos:
        return
    script = None
    if pos[0] in ("run", "run-script"):
        script = pos[1] if len(pos) > 1 else None
    elif pm == "npm" and pos[0] in ("test", "t", "tst", "start", "stop", "restart"):
        script = "test" if pos[0] in ("t", "tst", "test") else pos[0]
    elif pm in ("yarn", "pnpm") and pos[0] not in PM_BUILTINS and re.match(r"^[\w:.\-]+$", pos[0]):
        script = pos[0]
    if not script or re.search(r"[$<{*]", script) or recursive:
        return
    if workspace and re.search(r"[*{]|^\.\.\.", workspace):
        return  # glob filter: cannot resolve statically
    found_in = cmds.where_script(script)
    if lenient or state.get("cwd") is None and not prefix and not workspace:
        if not found_in and not (script == "start" and any(p["has_server_js"] for p in cmds.pkgs.values())):
            rep.error("command-not-found", rel, ln, f"`{pm} … {script}`: script `{script}` not found in any package.json")
        return
    base = state["cwd"] or ""
    if prefix:
        target = norm_rel(posixpath.join(base, prefix))
    elif workspace:
        target = cmds.pkg_for_workspace(workspace, base)
        if target is None:
            rep.error("workspace-not-found", rel, ln, f"`{pm}` workspace `{workspace}` not found (no package with that name or folder)")
            return
    else:
        target = base
    if target is None:
        return
    shown = target or "."
    pkg = cmds.pkgs.get(target)
    if pkg is not None:
        if script not in pkg["scripts"] and not (script == "start" and pkg["has_server_js"]):
            extra = f" (it exists in: {', '.join(found_in)})" if found_in else ""
            rep.error("command-not-found", rel, ln, f"`{pm} … {script}` runs in `{shown}`, whose package.json has no script `{script}`{extra}")
    elif found_in:
        rep.warn("command-other-folder", rel, ln, f"`{pm} … {script}` runs in `{shown}`, which has no package.json; `{script}` is defined in: {', '.join(found_in)} — add the `cd` or --prefix")
    else:
        rep.error("command-not-found", rel, ln, f"`{pm} … {script}`: script `{script}` not found in any package.json")


def check_make(args: list[str], state: dict, cmds: Commands, rep: Report, rel: str, ln: int, lenient: bool) -> None:
    d = None
    targets = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "-C" and i + 1 < len(args):
            d = args[i + 1]
            i += 2
            continue
        if a == "-f":
            return  # another makefile: cannot resolve
        if not a.startswith("-") and "=" not in a:
            targets.append(a)
        i += 1
    base = "" if lenient or state.get("cwd") is None else state["cwd"]
    folder = norm_rel(posixpath.join(base, d)) if d else base
    for t in targets:
        if re.search(r"[$<{]", t):
            continue
        if folder in cmds.makes:
            known, dynamic = cmds.makes[folder]
            if t not in known:
                (rep.warn if dynamic else rep.error)("make-target-not-found", rel, ln,
                                                     f"make target `{t}` not found in {(folder or '.')}/Makefile" + (" (it includes other makefiles or pattern rules: check by hand)" if dynamic else ""))
        elif any(t in k for k, _ in cmds.makes.values()):
            rep.warn("command-other-folder", rel, ln, f"`make {t}` runs in `{folder or '.'}`, which has no Makefile")
        else:
            rep.error("make-target-not-found", rel, ln, f"make target `{t}` not found in any Makefile")


# --------------------------------------------------------------------------- links and anchors

class Anchors:
    def __init__(self, viewer: str) -> None:
        self.viewer = viewer
        self.cache: dict[Path, dict[str, set[str]]] = {}
        self.text: dict[Path, str] = {}

    def of(self, p: Path) -> dict[str, set[str]]:
        if p not in self.cache:
            self.text[p] = p.read_text(encoding="utf-8", errors="ignore")
            self.cache[p] = md.anchors_by_viewer(self.text[p])
        return self.cache[p]

    def check(self, p: Path, anchor: str) -> tuple[str, list[str]]:
        """('ok' | 'other-viewer' | 'missing', viewers where it works)."""
        a = anchor.lower()
        by_viewer = self.of(p)
        ok = [v for v, s in by_viewer.items() if a in s]
        if self.viewer in ok:
            return "ok", ok
        return ("other-viewer", ok) if ok else ("missing", ok)


def docs_base(root: Path, f: Path) -> Path:
    for parent in f.parents:
        if parent.name == "docs" and paths.is_within(root, parent):
            return parent
    return root


def resolve_target(root: Path, f: Path, target: str, viewer: str) -> tuple[Path | None, str, str]:
    """(destination, anchor, kind): kind = 'external' | 'route' | 'self' | 'file'."""
    if re.match(r"^[a-z][a-z0-9+.\-]*:", target, re.I) or target.startswith("//"):
        return None, "", "external"
    path_part, _, anchor = target.partition("#")
    path_part = urllib.parse.unquote(path_part.split("?", 1)[0])
    anchor = urllib.parse.unquote(anchor)
    if anchor.startswith("/"):
        return None, anchor, "route"   # Docsify route (#/page), not a heading anchor
    if not path_part:
        return f, anchor, "self"
    if path_part.startswith("/"):
        base = docs_base(root, f) if viewer == "docsify" else root
        dest = base / path_part.lstrip("/")
    else:
        dest = f.parent / path_part
    try:
        dest = dest.resolve()
    except OSError:
        return None, anchor, "file"
    return dest, anchor, "file"


def links_in(line: str) -> list[str]:
    plain = md.strip_inline_code(line)
    out = [m.group(1) for m in LINK_RE.finditer(plain)]
    m = REF_DEF_RE.match(plain)
    if m:
        out.append(m.group(1))
    out += [m.group(1) for m in HTML_LINK_RE.finditer(plain)]
    return [t for t in out if t]


# --------------------------------------------------------------------------- inventories

def norm_text(s: str) -> str:
    s = re.sub(r"\*\*|__|`|\[([^\]]*)\]\([^)]*\)", lambda m: m.group(1) or "", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def item_terms(desc: str) -> tuple[list[str], bool]:
    """Terms the linked section should mention: explicit ones (bold, quoted, code) or significant words."""
    explicit = re.findall(r"\*\*([^*]+)\*\*", desc) + re.findall(r"[\"“]([^\"”]+)[\"”]", desc) + re.findall(r"`([^`]+)`", desc)
    explicit = [norm_text(t).strip(" .:…") for t in explicit if len(t.strip()) >= 2]
    plain = re.sub(r"`[^`]*`", " ", desc)   # code (routes, identifiers) need not appear in a user-facing section
    words = [w for w in re.findall(r"[^\W\d_]{5,}", plain.lower()) if w not in STOPWORDS]
    return explicit + words, bool(explicit)


def check_source(root: Path, spec: str) -> tuple[str | None, str | None]:
    """(error, warning) for one source reference of an inventory item."""
    spec = spec.strip()
    m = SRC_SPEC_RE.match(spec)
    path_s = m.group("path") if m else spec
    if any(ch in path_s for ch in "*?[]{}") :
        return f"source must be a concrete file, not a glob (`{spec[:60]}`)", None
    if path_s.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", path_s):
        return f"source must be relative to the repository root, not absolute (`{spec[:60]}`)", None
    p = paths.safe_join(root, path_s)
    if p is None:
        return f"source points outside the repository root or through a symlink (`{spec[:60]}`)", None
    if p.is_dir():
        return f"source must be a concrete file, not a folder (`{spec[:60]}`)", None
    if not p.is_file():
        return f"source file does not exist (`{spec[:60]}`)", None
    if m and m.group("l1"):
        try:
            n = len(p.read_text(encoding="utf-8", errors="ignore").splitlines())
        except OSError:
            n = 0
        l1, l2 = int(m.group("l1")), int(m.group("l2") or m.group("l1"))
        if not (1 <= l1 <= l2 <= n):
            return f"source line {l1}{'-' + str(l2) if l2 != l1 else ''} is outside `{path_s}` ({n} lines)", None
    if m and m.group("sym"):
        try:
            if m.group("sym").split(".")[-1] not in p.read_text(encoding="utf-8", errors="ignore"):
                return None, f"symbol `{m.group('sym')}` does not appear in `{path_s}` (plain-text check)"
        except OSError:
            pass
    return None, None


def check_inventories(root: Path, inventories: list[Path], doc_set: set[Path], anchors: Anchors, rep: Report) -> list[dict]:
    coverage = []
    for inv in inventories:
        rel = inv.relative_to(root).as_posix()
        text = inv.read_text(encoding="utf-8", errors="ignore")
        n_err_before = len(rep.errors)
        stats = {"file": rel, "total": 0, "covered": 0, "pending": 0, "excluded": 0, "not_verifiable": 0,
                 "invalid": 0, "weak_mentions": 0}
        ids: dict[str, int] = {}
        seen: dict[str, int] = {}
        fences = md.scan_fences(text)
        for line_obj in fences.lines:
            if line_obj.in_code:
                continue
            ln, line = line_obj.no, line_obj.text
            m = ITEM_RE.match(line)
            if not m:
                continue
            stats["total"] += 1
            mark, item = m.group(1).lower(), m.group(2).strip()
            errs_here = len(rep.errors)
            idm = ITEM_ID_RE.match(item)
            if idm:
                if idm.group(1) in ids:
                    rep.error("inventory-duplicate-id", rel, ln, f"duplicate ID {idm.group(1)} (also line {ids[idm.group(1)]})")
                ids.setdefault(idm.group(1), ln)
            desc, sep, rest = item.partition(" — ")
            key = norm_text(item)
            if key in seen:
                rep.warn("inventory-apparent-duplicate", rel, ln, f"same text, sources and link as line {seen[key]} — merge them if they are the same thing")
            seen.setdefault(key, ln)
            src_part = rest.split("→")[0] if sep else ""
            sources = re.findall(r"`([^`]+)`", src_part)
            if not sources:
                rep.error("inventory-no-source", rel, ln, f"item without the source file where it was found (`ruta/archivo.ext`) — {item[:90]}")
            for s in sources:
                err, warn = check_source(root, s)
                if err:
                    rep.error("inventory-bad-source", rel, ln, f"{err} — {desc[:70]}")
                if warn:
                    rep.warn("inventory-symbol", rel, ln, warn)
            quoted = re.findall(r'"[^"]+"', desc)
            if len(quoted) >= 3 or re.search(r"\(([^()]*,){2,}[^()]*\)", desc):
                rep.warn("inventory-bundled", rel, ln, f"item bundles several things — split it (one verifiable thing per item): {desc[:90]}")

            if mark == " ":
                stats["pending"] += 1
                rep.error("inventory-pending", rel, ln, f"inventory item not documented — {item[:100]}")
                continue
            if mark == "-":
                if not re.search(r"\b(excluido|excluded)\s*:\s*\S", item, re.I):
                    rep.error("inventory-exclusion-reason", rel, ln, f"[-] needs a reason: \"Excluido: <motivo>\" — {item[:80]}")
                    stats["invalid"] += 1
                elif len(rep.errors) > errs_here:
                    stats["invalid"] += 1
                else:
                    stats["excluded"] += 1
                continue
            if mark == "?":
                if not re.search(r"\b(no verificable|not verifiable)\s*:\s*\S", item, re.I):
                    rep.error("inventory-unverifiable-reason", rel, ln, f"[?] needs a reason: \"No verificable: <motivo>\" — {item[:80]}")
                stats["not_verifiable"] += 1
                continue

            link_part = rest.split("→", 1)[1] if "→" in rest else rest
            targets = MD_LINK_IN_ITEM.findall(link_part)
            if not targets:
                rep.error("inventory-no-link", rel, ln, f"item marked [x] without a link to the section that documents it — {item[:100]}")
            valid_links = []
            for t in targets:
                dest, anchor, kind = resolve_target(root, inv, t, anchors.viewer)
                if kind != "file" or dest is None:
                    rep.error("inventory-bad-link", rel, ln, f"link must point to a section of a Markdown document of the docs (got `{t or '(empty)'}`)")
                    continue
                if not paths.is_within(root, dest) or not dest.is_file():
                    rep.error("inventory-bad-link", rel, ln, f"linked document does not exist → {t}")
                    continue
                if dest.suffix.lower() != ".md" or fnmatch(dest.name, INVENTORY_GLOB) or dest not in doc_set:
                    rep.error("inventory-bad-link", rel, ln, f"link must point to a documentation .md file (not `{dest.name}`)")
                    continue
                if not anchor:
                    rep.error("inventory-no-anchor", rel, ln, f"link points to the whole document; link the section that documents it (`{dest.name}#ancla`)")
                    continue
                status, ok_in = anchors.check(dest, anchor)
                if status == "missing":
                    rep.error("inventory-bad-anchor", rel, ln, f"anchor #{anchor} not found in {dest.name}")
                    continue
                if status == "other-viewer":
                    rep.warn("anchor-viewer", rel, ln, f"anchor #{anchor} works in {', '.join(ok_in)} but not in {anchors.viewer}")
                valid_links.append((dest, anchor))
            if len(rep.errors) > errs_here or not valid_links:
                stats["invalid"] += 1
                continue
            stats["covered"] += 1
            terms, explicit = item_terms(desc)
            if terms:
                bodies = []
                for dest, anchor in valid_links:
                    sec = md.section_for_anchor(anchors.text.get(dest) or dest.read_text(encoding="utf-8", errors="ignore"), anchor)
                    bodies.append(norm_text(sec.body) if sec else "")
                body = " ".join(bodies)
                if not any(t in body for t in terms):
                    stats["weak_mentions"] += 1
                    what = "the item's quoted/bold/code terms nor its significant words" if explicit else "any significant word of the item"
                    rep.warn("inventory-weak-mention", rel, ln, f"the linked section does not mention {what} (heuristic): {desc[:80]}")
        declared = re.search(r"Total:\s*(\d+)", text)
        if declared and int(declared.group(1)) != stats["total"]:
            rep.error("inventory-total", rel, None, f"header says Total: {declared.group(1)} but the list has {stats['total']} items — update it")
        if stats["total"] == 0:
            rep.error("inventory-empty", rel, None, "inventory has no checklist items (- [ ] …)")
        complete = (stats["total"] > 0 and stats["pending"] == 0 and stats["not_verifiable"] == 0
                    and stats["invalid"] == 0 and len(rep.errors) == n_err_before)
        stats["status"] = "COMPLETE" if complete else "INCOMPLETE"
        coverage.append(stats)
    return coverage


def check_layout(root: Path, rep: Report) -> None:
    """With the numbered layout (docs/01-requisitos/…), every document lives in its folder."""
    for docs in [root / "docs"] + [p for p in root.glob("*/docs")] + [p for p in root.glob("*/*/docs")]:
        if not docs.is_dir() or not paths.is_within(root, docs):
            continue
        if not any(c.is_dir() and re.match(r"\d{2}-", c.name) for c in docs.iterdir()):
            continue
        for f in sorted(docs.glob("*.md")):
            if f.name.lower() not in DOCS_ROOT_OK:
                rep.warn("loose-document", f.relative_to(root).as_posix(), None,
                         "loose document in docs/ — move it to its folder (docs/NN-tema/) and update the links")


# --------------------------------------------------------------------------- bilingual

def counterpart(p: Path) -> tuple[Path | None, bool]:
    """(counterpart, is_translation). The original keeps the plain name (X.md); the translation adds .es/.en."""
    m = LANG_SUFFIX.search(p.name)
    if m:
        return p.with_name(p.name[: m.start()] + ".md"), True
    for suf in (".es.md", ".en.md"):
        cand = p.with_name(p.name[:-3] + suf)
        if cand.exists():
            return cand, False
    return None, False


def structure(text: str) -> dict:
    fences = md.scan_fences(text)
    s = {"h1": 0, "h2": 0, "h3": 0, "h4": 0, "code_blocks": fences.blocks, "mermaid": fences.mermaid, "tables": 0}
    prev_sep = False
    for ln in fences.lines:
        if ln.in_code:
            continue
        m = md.HEADING_RE.match(ln.text)
        if m and len(m.group(1)) <= 4:
            s[f"h{len(m.group(1))}"] += 1
        is_sep = bool(re.match(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$", ln.text))
        if is_sep and not prev_sep:
            s["tables"] += 1
        prev_sep = is_sep
    return s


# --------------------------------------------------------------------------- main

def check_file(root: Path, f: Path, rel: str, text: str, ctx: dict, rep: Report) -> None:
    fences = md.scan_fences(text)
    if fences.unclosed:
        rep.error("unclosed-fence", rel, fences.unclosed, "code block opened here is never closed (``` / ~~~ of the same length or longer)")
    is_inventory = fnmatch(f.name, INVENTORY_GLOB)
    history_doc = bool(re.search(r"(^|/)(changelog[^/]*|decisiones|adr|informes)(/|$)", rel, re.I))
    cmds: Commands = ctx["commands"]
    anchors: Anchors = ctx["anchors"]
    state = {"cwd": ""}
    prev_heading = None
    in_block = False
    for ln_obj in fences.lines:
        ln, line = ln_obj.no, ln_obj.text
        kind = security.has_secret(line)
        if kind:
            rep.error("possible-secret", rel, ln, f"possible real secret ({kind}) — replace it with a placeholder")
        if ln_obj.in_code:
            if not in_block:
                in_block = True
                state = {"cwd": ""}
                prev_heading = None   # a code block counts as section content
                continue  # the opening fence line
            if ln_obj.fence_info in SHELL_INFO and not md.FENCE_OPEN_RE.match(line):
                check_command_line(line, state, cmds, rep, rel, ln, lenient=False)
            continue
        in_block = False
        for span in md.inline_code_spans(line):
            if re.match(r"^(npm|pnpm|yarn|bun|make)\s", span):
                check_command_line(span, {"cwd": None}, cmds, rep, rel, ln, lenient=True)
            elif not history_doc and not is_inventory:
                check_citation(span, root, ctx["code"], rep, rel, ln)
        no_owner = "" if OWNER_RE.search(line) else " (no owner: add 'responde: <rol>')"
        prose = MENTION_RE.sub(lambda m: m.group(0) if MARKER_START_RE.match(m.group(0)) else "", line)
        if TODO_RE.search(prose):
            rep.warn("todo" if not no_owner else "todo-no-owner", rel, ln, f"TODO{no_owner} — {line.strip()[:100]}")
        if PENDING_RE.search(prose) and not is_inventory:
            rep.warn("pending" if not no_owner else "pending-no-owner", rel, ln,
                     f"pendiente de confirmar{no_owner} — {line.strip()[:100]}")
        if (not is_inventory and not history_doc and INFERRED_RE.search(line)
                and len(set(LEVELS_RE.findall(line))) < 3):   # a line naming several levels explains the convention
            rep.warn("inferred", rel, ln, "published 'Inferido' claim — confirm it, or rewrite it as No verificable / "
                     f"TODO with an owner (evidence.md) — {line.strip()[:100]}")
        if SHOT_RE.search(line):
            rep.warn("pending-screenshot", rel, ln, f"pending screenshot — {line.strip()[:100]}")
        m = md.HEADING_RE.match(line)
        if m:
            level = len(m.group(1))
            if not is_inventory and not history_doc and ASSUMPTIONS_HEADING_RE.match(m.group(2).strip().strip("*_ ")):
                rep.warn("assumptions-section", rel, ln, f"section of unconfirmed assumptions '{m.group(2).strip()}' — "
                         "move each point where it applies, classified as in evidence.md § Cuando no se puede preguntar")
            if prev_heading and level <= prev_heading[1]:
                rep.warn("empty-section", rel, prev_heading[0], f"empty section '{prev_heading[2]}'")
            prev_heading = (ln, level, m.group(2))
        elif line.strip():
            prev_heading = None
        for target in links_in(line):
            dest, anchor, kind = resolve_target(root, f, target, anchors.viewer)
            if kind in ("external", "route"):
                continue
            if dest is None or not dest.exists():
                rep.error("broken-link", rel, ln, f"broken link → {target}")
                continue
            if not paths.is_within(root, dest):
                rep.error("link-outside-root", rel, ln, f"link leaves the repository → {target}")
                continue
            if anchor and dest.suffix.lower() == ".md" and dest.is_file():
                status, ok_in = anchors.check(dest, anchor)
                if status == "missing":
                    rep.error("broken-anchor", rel, ln, f"anchor #{anchor} not found in {dest.name}")
                elif status == "other-viewer":
                    rep.warn("anchor-viewer", rel, ln, f"anchor #{anchor} works in {', '.join(ok_in)} but not in {anchors.viewer}")
    if ctx["bilingual"]:
        other, is_translation = counterpart(f)
        if other is None or not other.exists():
            if ctx["require_pairs"]:
                expected = other.name if other else f"{f.name[:-3]}.es.md / {f.name[:-3]}.en.md"
                rep.error("missing-translation", rel, None, f"missing language counterpart {expected}")
        else:
            if not is_translation:
                a, b = structure(text), structure(other.read_text(encoding="utf-8", errors="ignore"))
                diffs = [f"{k}: {a[k]} vs {b[k]}" for k in a if a[k] != b[k]]
                if diffs:
                    rep.error("translation-structure", rel, None, f"↔ {other.name}: structure differs ({'; '.join(diffs)})")
            if other.name not in "\n".join(text.splitlines()[:8]):
                rep.warn("translation-switcher", rel, None, f"no language switcher linking to {other.name} in the first lines")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--files", nargs="*", help="only check these files (paths relative to root or absolute)")
    ap.add_argument("--bilingual", action="store_true", help="require an EN/ES pair for every checked document")
    ap.add_argument("--viewer", choices=["auto", "github", "docsify", "mkdocs"], default="auto",
                    help="how anchors are generated (default: detect mkdocs.yml / Docsify / GitHub)")
    ap.add_argument("--json", nargs="?", const="-", metavar="PATH", help="structured output: to stdout, or to PATH")
    ap.add_argument("--summary", action="store_true",
                    help="compact text output: every error in full, warnings grouped by code with a few examples "
                         "(same checks and exit code)")
    args = ap.parse_args()

    root = reporting.resolve_root(args.root)
    walker = paths.Walker(root)
    all_files = list(walker.files())
    doc_set = {p.resolve() for p in collect_files(root, all_files)}
    scope_notes = []
    if args.files is not None:
        if not args.files:
            raise UsageError("--files needs at least one file")
        files = []
        for f in args.files:
            p = Path(f) if Path(f).is_absolute() else root / f
            if not p.is_file():
                raise UsageError(f"file passed with --files does not exist: {f}")
            if not paths.is_within(root, p):
                raise UsageError(f"file passed with --files is outside the root: {f}")
            files.append(p.resolve())
        scope_notes.append("--files: folder-layout check skipped (global); inventories checked only if listed")
    else:
        files = sorted(doc_set)
    viewer = detect_viewer(root, all_files) if args.viewer == "auto" else args.viewer
    rep = Report()
    if not files:
        result = {"root": str(root), "viewer": viewer, "files_checked": 0, "coverage": [], "errors": [], "warnings": [],
                  "notes": ["No Markdown documentation found: nothing was verified."], "exit_code": reporting.EXIT_FINDINGS}
        if args.json:
            reporting.write_json(result, args.json)
        else:
            print("No Markdown documentation found: nothing was verified.")
        return reporting.EXIT_FINDINGS

    auto_bilingual = any(LANG_SUFFIX.search(f.name) for f in files)
    ctx = {"commands": Commands(root, all_files), "anchors": Anchors(viewer), "code": CodeIndex(root, all_files),
           "bilingual": args.bilingual or auto_bilingual, "require_pairs": args.bilingual}
    for f in files:
        rel = f.relative_to(root).as_posix()
        check_file(root, f, rel, f.read_text(encoding="utf-8", errors="ignore"), ctx, rep)

    inventories = [f for f in files if fnmatch(f.name, INVENTORY_GLOB)]
    coverage = check_inventories(root, inventories, doc_set, ctx["anchors"], rep)
    if args.files is None:
        check_layout(root, rep)

    code = reporting.EXIT_FINDINGS if rep.errors else reporting.EXIT_OK
    if args.json:
        reporting.write_json({"root": str(root), "viewer": viewer, "files_checked": len(files), "coverage": coverage,
                              "errors": rep.errors, "warnings": rep.warnings, "notes": scope_notes,
                              "skipped": walker.skipped_summary(), "exit_code": code}, args.json)
        if args.json != "-":
            print(f"{len(rep.errors)} error(s), {len(rep.warnings)} warning(s) — JSON written to {args.json}")
        return code

    print(f"Checked {len(files)} file(s) in {root} (anchors: {viewer})")
    for n in scope_notes:
        print(f"Note: {n}")
    for c in coverage:
        print(f"Coverage ({c['file']}): {c['covered']}/{c['total']} items documented — {c['status']}"
              f" [pending {c['pending']} · excluded {c['excluded']} · not verifiable {c['not_verifiable']}"
              f" · invalid {c['invalid']} · weak mentions {c['weak_mentions']}]")
    if coverage:
        print("  (structural coverage: markers, sources and links. It does not prove the sections explain each item,"
              " nor that the inventory lists everything.)")
    for e in rep.errors:
        print(f"ERROR   {fmt(e)}")
    if args.summary:
        print_warning_summary(rep.warnings)
    else:
        for w in rep.warnings:
            print(f"WARN    {fmt(w)}")
    print(f"\n{len(rep.errors)} error(s), {len(rep.warnings)} warning(s)")
    return code


SUMMARY_EXAMPLES = 3


def print_warning_summary(warnings: list[dict]) -> None:
    """Warnings grouped by code, most frequent first, with the first few of each in full. Errors are never grouped:
    each one needs fixing. The full list is still available without --summary or with --json."""
    groups: dict[str, list[dict]] = {}
    for w in warnings:
        groups.setdefault(w["code"], []).append(w)
    for code_, items in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        print(f"WARN    {code_} ×{len(items)}")
        for w in items[:SUMMARY_EXAMPLES]:
            print(f"          {fmt(w)}")
        if len(items) > SUMMARY_EXAMPLES:
            print(f"          … {len(items) - SUMMARY_EXAMPLES} more (run without --summary, or with --json, to list them)")


if __name__ == "__main__":
    sys.exit(reporting.run(main))
