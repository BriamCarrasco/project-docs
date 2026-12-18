"""Node.js: package.json (scripts, engines, workspaces, dependencies), package manager, Node version files."""
from __future__ import annotations

import json

from .base import Context, Finding

NAME = "nodejs"
LOCKFILES = {"package-lock.json": "npm", "pnpm-lock.yaml": "pnpm", "yarn.lock": "yarn", "bun.lockb": "bun", "bun.lock": "bun"}


def parse_package_json(rel: str, text: str, info: dict) -> None:
    """Fill the inventory's package metadata and dependency list (used by scan_project's generic pass)."""
    try:
        data = json.loads(text or "{}")
    except json.JSONDecodeError:
        return
    info["packages"].append({
        "file": rel, "name": data.get("name"), "version": data.get("version"),
        "description": data.get("description"), "scripts": data.get("scripts", {}),
        "engines": data.get("engines"), "main": data.get("main"), "bin": data.get("bin"),
        "license": data.get("license"),
    })
    for sec in ("dependencies", "devDependencies", "peerDependencies"):
        for dep, ver in (data.get(sec) or {}).items():
            info["deps"][dep] = ver


def applies(ctx: Context) -> bool:
    return bool(ctx.by_name("package.json"))


def scan(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    for pkg in ctx.by_name("package.json"):
        mod = ctx.module_of(pkg)
        try:
            data = json.loads(ctx.read(pkg) or "{}")
        except json.JSONDecodeError:
            out.append(Finding("stack", "package.json not parsed", pkg, status="unsupported", module=mod, scanner=NAME))
            continue
        if (data.get("engines") or {}).get("node"):
            out.append(Finding("stack", f"Node {data['engines']['node']}", pkg, status="confirmed", module=mod, notes="engines.node", scanner=NAME))
        ws = data.get("workspaces")
        ws = ws.get("packages") if isinstance(ws, dict) else ws
        for w in ws or []:
            out.append(Finding("workspace", w, pkg, status="confirmed", module=mod, notes="npm/yarn workspaces", scanner=NAME))
        if data.get("packageManager"):
            out.append(Finding("stack", f"package manager {data['packageManager']}", pkg, status="confirmed", module=mod, scanner=NAME))
    for lock, pm in LOCKFILES.items():
        for f in ctx.by_name(lock):
            out.append(Finding("stack", f"package manager {pm}", f, status="confirmed", module=ctx.module_of(f), notes="lockfile", scanner=NAME))
    for f in ctx.by_name(".nvmrc", ".node-version"):
        out.append(Finding("stack", f"Node {ctx.read(f).strip()[:20]}", f, status="confirmed", module=ctx.module_of(f), scanner=NAME))
    for f in ctx.by_name("pnpm-workspace.yaml"):
        out.append(Finding("workspace", "pnpm workspace", f, status="confirmed", module=ctx.module_of(f), notes="see packages: globs", scanner=NAME))
    return out
