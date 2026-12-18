"""Rust: Cargo.toml (package, edition, workspace members, dependencies, binaries), modules, entry points,
candidate public API, web routes (axum/actix) and tests. Uses tomllib (Python 3.11+); on 3.10 a conservative
line reading is used and reported as heuristic."""
from __future__ import annotations

import re

from .base import Context, Finding, lineno

try:
    import tomllib
except ImportError:  # Python 3.10
    tomllib = None

NAME = "rust"
NOTABLE = {"tokio": "async runtime: Tokio", "axum": "web: Axum", "actix-web": "web: Actix Web", "rocket": "web: Rocket",
           "clap": "CLI: clap", "serde": "serialization: serde", "diesel": "database: Diesel", "sqlx": "database: SQLx",
           "rusqlite": "database: rusqlite (SQLite)", "sea-orm": "database: SeaORM", "tauri": "desktop: Tauri",
           "egui": "GUI: egui", "iced": "GUI: iced", "reqwest": "http client: reqwest"}
PUB_RE = re.compile(r"^pub\s+(?:async\s+)?(fn|struct|enum|trait|type|const|static|mod)\s+(\w+)", re.M)
MOD_RE = re.compile(r"^\s*(?:pub(?:\([^)]*\))?\s+)?mod\s+(\w+)\s*;", re.M)
AXUM_RE = re.compile(r"\.route\(\s*\"([^\"]+)\"\s*,\s*(get|post|put|patch|delete|any)\b")
ACTIX_RE = re.compile(r"#\[(get|post|put|patch|delete)\(\s*\"([^\"]+)\"")


def applies(ctx: Context) -> bool:
    return bool(ctx.by_name("Cargo.toml"))


def _toml(text: str) -> tuple[dict, bool]:
    if tomllib is not None:
        try:
            return tomllib.loads(text), True
        except tomllib.TOMLDecodeError:
            return {}, False
    data: dict = {}
    section = None
    for line in text.splitlines():
        s = line.split("#", 1)[0].strip()
        m = re.match(r"^\[+([\w.\-]+)\]+$", s)
        if m:
            section = data.setdefault(m.group(1), {})
            continue
        m = re.match(r"^([\w\-]+)\s*=\s*(.+)$", s)
        if m and section is not None:
            section[m.group(1)] = m.group(2).strip().strip('"')
    return data, False


def scan(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    for cargo in ctx.by_name("Cargo.toml"):
        base = cargo.rsplit("/", 1)[0] if "/" in cargo else ""
        mod = base
        data, parsed = _toml(ctx.read(cargo))
        status = "confirmed" if parsed else "heuristic"
        pkg = data.get("package") or {}
        if pkg:
            out.append(Finding("stack", f"Rust crate {pkg.get('name', '')}", cargo, status=status, module=mod,
                               notes=f"version {pkg.get('version')}; edition {pkg.get('edition')}; rust-version {pkg.get('rust-version', '-')}", scanner=NAME))
        ws = data.get("workspace") or {}
        for member in ws.get("members", []) if isinstance(ws.get("members"), list) else []:
            out.append(Finding("workspace", member, cargo, status=status, module=mod, notes="workspace member (may be a glob)", scanner=NAME))
        for sec in ("dependencies", "dev-dependencies", "build-dependencies", "workspace.dependencies"):
            table = data.get(sec) if "." not in sec else (data.get("workspace") or {}).get("dependencies")
            for dep, spec in (table or {}).items():
                ver = spec if isinstance(spec, str) else (spec.get("version") or ("workspace" if spec.get("workspace") else "path/git")) if isinstance(spec, dict) else ""
                out.append(Finding("dependency", dep, cargo, status=status, module=mod, notes=f"{sec} {ver}", scanner=NAME))
                if dep in NOTABLE and sec != "dev-dependencies":
                    out.append(Finding("stack", NOTABLE[dep], cargo, status=status, module=mod, notes=f"dependency {dep}", scanner=NAME))
        for b in data.get("bin", []) if isinstance(data.get("bin"), list) else []:
            out.append(Finding("entry", f"bin {b.get('name')}", cargo, status=status, module=mod, notes=b.get("path", ""), scanner=NAME))
        for entry in ("src/main.rs", "src/lib.rs"):
            rel = f"{base}/{entry}" if base else entry
            if rel in ctx.files:
                out.append(Finding("entry", entry, rel, status="confirmed", module=mod, notes="binary" if entry.endswith("main.rs") else "library", scanner=NAME))
    for rel in ctx.by_ext(".rs"):
        text = ctx.read(rel)
        if not text:
            continue
        mod = ctx.module_of(rel)
        n_tests = len(re.findall(r"#\[(?:tokio::)?test\]", text))
        if n_tests or "/tests/" in f"/{rel}":
            out.append(Finding("test", rel, rel, status="confirmed", module=mod, notes=f"{n_tests} #[test]", scanner=NAME))
        if "/tests/" in f"/{rel}" or "/benches/" in f"/{rel}":
            continue
        for m in MOD_RE.finditer(text):
            out.append(Finding("other", f"mod {m.group(1)}", rel, lineno(text, m.start()), "confirmed", mod, "module declaration", NAME))
        if rel.endswith("lib.rs") or re.search(r"src/[^/]+\.rs$", rel):
            for m in list(PUB_RE.finditer(text))[:60]:
                out.append(Finding("public_api", f"pub {m.group(1)} {m.group(2)}", rel, lineno(text, m.start()), "heuristic", mod,
                                   "candidate public surface (re-exports and visibility not resolved)", NAME))
        for m in AXUM_RE.finditer(text):
            out.append(Finding("route", f"{m.group(2).upper()} {m.group(1)}", rel, lineno(text, m.start()), "heuristic", mod, "axum", NAME))
        for m in ACTIX_RE.finditer(text):
            out.append(Finding("route", f"{m.group(1).upper()} {m.group(2)}", rel, lineno(text, m.start()), "heuristic", mod, "actix", NAME))
    return out
