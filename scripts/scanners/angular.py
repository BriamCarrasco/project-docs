"""Angular: angular.json (projects, output, i18n), routes and lazy routes (candidates), components, guards,
services, reactive forms, i18n files and tests."""
from __future__ import annotations

import json
import re

from .base import Context, Finding, is_test_path, lineno

NAME = "angular"
ROUTE_PATH_RE = re.compile(r"\bpath\s*:\s*['\"`]([^'\"`]*)['\"`]")
LAZY_RE = re.compile(r"load(Children|Component)\s*:\s*\(\)\s*=>\s*import\(\s*['\"]([^'\"]+)['\"]")
COMPONENT_RE = re.compile(r"@Component\(\s*\{[^}]*?selector\s*:\s*['\"]([^'\"]+)['\"]", re.S)
GUARD_RE = re.compile(r"\b(CanActivateFn|CanActivateChildFn|CanMatchFn|CanDeactivateFn|implements\s+CanActivate\w*)\b|\bcan(Activate|Match|ActivateChild|Deactivate)\s*:\s*\[([^\]]*)\]")
SERVICE_RE = re.compile(r"@Injectable\([^)]*\)\s*export\s+class\s+(\w+)", re.S)
IT_RE = re.compile(r"\bit\(")
FORM_RE = re.compile(r"\b(FormGroup|FormBuilder|FormControl|NonNullableFormBuilder)\b|Validators\.(\w+)")


def applies(ctx: Context) -> bool:
    if ctx.by_name("angular.json"):
        return True
    return any('"@angular/core"' in ctx.read(p) for p in ctx.by_name("package.json"))


def scan(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    for aj in ctx.by_name("angular.json"):
        mod = ctx.module_of(aj)
        try:
            data = json.loads(ctx.read(aj) or "{}")
        except json.JSONDecodeError:
            out.append(Finding("stack", "Angular (angular.json not parsed)", aj, status="unsupported", module=mod, scanner=NAME))
            continue
        for name, proj in (data.get("projects") or {}).items():
            build = ((proj.get("architect") or proj.get("targets") or {}).get("build") or {}).get("options") or {}
            out.append(Finding("stack", f"Angular project {name}", aj, status="confirmed", module=mod,
                               notes=f"type {proj.get('projectType')}; sourceRoot {proj.get('sourceRoot')}; outputPath {build.get('outputPath')}", scanner=NAME))
            if proj.get("i18n"):
                locales = ", ".join((proj["i18n"].get("locales") or {}).keys())
                out.append(Finding("i18n", f"Angular i18n {proj['i18n'].get('sourceLocale', '')} → {locales}", aj, status="confirmed", module=mod, scanner=NAME))
    for pkg in ctx.by_name("package.json"):
        try:
            deps = {**(json.loads(ctx.read(pkg) or "{}").get("dependencies") or {})}
        except json.JSONDecodeError:
            continue
        if "@angular/core" in deps:
            out.append(Finding("stack", "Angular", pkg, status="confirmed", module=ctx.module_of(pkg), notes=f"@angular/core {deps['@angular/core']}", scanner=NAME))
    for rel in ctx.by_ext(".xlf", ".xliff") + [f for f in ctx.files if re.search(r"(^|/)assets/i18n/[^/]+\.json$", f)]:
        out.append(Finding("i18n", rel.rsplit("/", 1)[-1], rel, status="confirmed", module=ctx.module_of(rel), notes="translation file", scanner=NAME))
    for rel in ctx.by_ext(".ts"):
        text = ctx.read(rel)
        if not text:
            continue
        mod = ctx.module_of(rel)
        if is_test_path(rel):
            n_it = len(IT_RE.findall(text))
            out.append(Finding("test", rel, rel, status="confirmed", module=mod, notes=f"{n_it} it()", scanner=NAME))
            continue
        if re.search(r"(routes|routing\.module|\.routes)\.ts$", rel) or "Routes = [" in text or ": Routes" in text:
            for m in ROUTE_PATH_RE.finditer(text):
                out.append(Finding("ui_route", "/" + m.group(1).lstrip("/"), rel, lineno(text, m.start()), "heuristic", mod,
                                   "Angular route (child paths are relative to their parent)", NAME))
            for m in LAZY_RE.finditer(text):
                out.append(Finding("ui_route", f"lazy {m.group(1)}: {m.group(2)}", rel, lineno(text, m.start()), "heuristic", mod, "lazy-loaded route", NAME))
        for m in COMPONENT_RE.finditer(text):
            kind = "screen" if re.search(r"(page|pages|views?|screens?|pantallas?)/|\.(page|view)\.ts$", rel) else "other"
            out.append(Finding(kind, f"component {m.group(1)}", rel, lineno(text, m.start()), "heuristic", mod, "Angular component", NAME))
        for m in GUARD_RE.finditer(text):
            out.append(Finding("permission", m.group(0)[:80], rel, lineno(text, m.start()), "heuristic", mod, "Angular route guard", NAME))
        for m in SERVICE_RE.finditer(text):
            out.append(Finding("other", f"service {m.group(1)}", rel, lineno(text, m.start()), "heuristic", mod, "", NAME))
        validators = sorted({m.group(2) for m in FORM_RE.finditer(text) if m.group(2)})
        if FORM_RE.search(text):
            out.append(Finding("other", "reactive form", rel, status="heuristic", module=mod,
                               notes="validators: " + (", ".join(validators) or "none"), scanner=NAME))
    return out
