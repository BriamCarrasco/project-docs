"""Python: requirements*.txt, pyproject.toml, Pipfile (dependencies, console scripts, required version)."""
from __future__ import annotations

import re

from .base import Context, Finding

try:
    import tomllib
except ImportError:  # Python 3.10
    tomllib = None

NAME = "python"


def parse_manifest(name: str, text: str, info: dict) -> None:
    """Fill dependency names and console scripts (used by scan_project's generic pass)."""
    if name.startswith("requirements") or name == "Pipfile":
        for line in text.splitlines():
            m = re.match(r"\s*([A-Za-z0-9_.\-\[\]]+)\s*([=<>~!].*)?$", line)
            if m and not line.strip().startswith(("#", "-", "[")):
                info["deps"][m.group(1).lower().split("[")[0]] = (m.group(2) or "").strip()
    elif name == "pyproject.toml":
        for m in re.finditer(r"['\"]([A-Za-z0-9_.\-]+)\s*([<>=~!][^'\"]*)?['\"]", text):
            info["deps"].setdefault(m.group(1).lower(), (m.group(2) or "").strip())
        scripts = re.search(r"\[(?:project\.scripts|tool\.poetry\.scripts)\]\s*\n((?:.+\n?)+?)(?:\n\[|\Z)", text)
        if scripts:
            info["py_scripts"].extend(l.strip() for l in scripts.group(1).splitlines() if "=" in l)


def applies(ctx: Context) -> bool:
    return bool(ctx.by_name("pyproject.toml", "setup.py", "Pipfile", ".python-version") or
                [f for f in ctx.files if re.search(r"(^|/)requirements[^/]*\.txt$", f)])


def scan(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    for py in ctx.by_name("pyproject.toml"):
        mod = ctx.module_of(py)
        text = ctx.read(py)
        data = {}
        if tomllib is not None:
            try:
                data = tomllib.loads(text)
            except tomllib.TOMLDecodeError:
                data = {}
        proj = data.get("project") or {}
        req = proj.get("requires-python") or (re.search(r"requires-python\s*=\s*['\"]([^'\"]+)", text) or [None, None])[1]
        out.append(Finding("stack", f"Python package {proj.get('name', '')}".strip(), py, status="confirmed" if data else "heuristic",
                           module=mod, notes=f"version {proj.get('version', '-')}; requires-python {req or '-'}", scanner=NAME))
        for dep in proj.get("dependencies") or []:
            name = re.split(r"[<>=~!;\[ ]", dep, 1)[0]
            out.append(Finding("dependency", name.lower(), py, status="confirmed", module=mod, notes=dep, scanner=NAME))
    for f in ctx.by_name(".python-version"):
        out.append(Finding("stack", f"Python {ctx.read(f).strip()[:20]}", f, status="confirmed", module=ctx.module_of(f), scanner=NAME))
    return out
