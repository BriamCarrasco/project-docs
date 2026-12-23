#!/usr/bin/env python3
"""Inventory a software project so documentation can be written from facts. Read-only.

Usage:
    python scan_project.py <project_root> [--json [PATH]] [--max-depth 3] [--sections KEYS] [--summary]
    python scan_project.py --from <saved inventory.md> [--sections KEYS] [--summary]

Prints a Markdown inventory to stdout: stacks with evidence, manifests, scripts, entry points, environment
variables, HTTP routes (per module/service), UI screens and client routes, data models, permission checks,
existing docs, tests, CI, sensitive files that must NOT be read or quoted, and what was skipped and why.
--json PATH also writes the raw inventory as JSON to PATH (keep it outside the project); --json alone prints the
JSON to stdout instead of the Markdown.

Compact output, for reading only what a document needs (the scan itself is the same):
  --summary         the header, the sensitive files and one line per section with its heading (counts included)
  --sections KEYS   comma-separated section keys (see SECTION_KEYS; `evidence.<category>` picks one category of
                    the stack evidence, e.g. evidence.provider). The header and the sensitive files are always kept.
  --from PATH       filter an inventory saved earlier instead of scanning again; the header says which commit and
                    how many uncommitted changes it was taken with, so a reader can tell whether it is still current.

Detection is layered: a generic pass (many languages) plus stack scanners (scripts/scanners/: Node.js, Python,
Flutter/Dart, Spring Boot, Angular, React Native/Expo, Rust, SQLite). Each finding says whether it is
"confirmed" (read from a manifest or a declarative file), "heuristic" (pattern in code: verify it) or
"unsupported" (format seen, not parsed). Lists are capped; every cap is stated in the output.

Safety: no symlinks followed, nothing outside the root, .gitignore respected (documented subset), files over 1 MB
skipped, sensitive files (.env, keys, certificates) and data files (.db, dumps, backups) listed by NAME only, and
anything printed from the project goes through secret redaction.
Exit codes: 0 inventory written · 2 invalid root or internal error. Standard library only.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import paths, reporting, security  # noqa: E402
from scanners import STACK_SCANNERS, generic  # noqa: E402
from scanners.base import Context, Finding  # noqa: E402

# Section key -> prefix of its "## " heading. The order is the order of the report.
SECTION_KEYS = {
    "sensitive": ("⚠ Sensitive files", "Source files with sensitive-sounding names"),
    "languages": ("Languages",),
    "frameworks": ("Frameworks & key libraries",),
    "stacks": ("Stacks detected",),
    "manifests": ("Manifests & config files",),
    "scripts": ("Package metadata & scripts", "Python console scripts", "Makefile targets"),
    "dependencies": ("Dependencies",),
    "entrypoints": ("Entry point candidates",),
    "env": ("Environment variables",),
    "http": ("HTTP routes",),
    "screens": ("UI screens",),
    "routes": ("Client-side routes",),
    "roles": ("Role / permission names",),
    "messages": ("User-facing messages",),
    "permissions": ("Permission checks",),
    "models": ("Data models",),
    "migrations": ("Migration folders",),
    "jobs": ("Scheduled / background job",),
    "evidence": ("Stack evidence",),
    "docs": ("Existing documentation",),
    "licenses": ("Third-party licenses",),
    "tests": ("Tests",),
    "ci": ("CI / deployment",),
    "release": ("Release / packaging",),
    "skipped": ("Skipped or not read",),
    "tree": ("Directory tree",),
    # Written by the coordinator at the end of a saved inventory (large-projects.md), read back with --from.
    "catalog": ("Catálogo compartido", "Shared catalog"),
    "facts": ("Hechos compartidos", "Shared facts"),
    "findings": ("Hallazgos", "Findings"),
}
ALWAYS_KEPT = {"sensitive"}

CAP = {"routes": 300, "ui": 150, "ui_routes": 150, "models": 200, "evidence_per_category": 60, "deps": 120}


def tree(root: Path, files: list[str], max_depth: int, max_entries: int = 25, marks: set[str] | None = None) -> list[str]:
    """Directory tree of the files the inventory actually covers (ignored and gitignored ones excluded), so the tree
    and every count agree with the rest of the report. Empty folders do not appear."""
    node: dict = {}
    for rel in files:
        cur = node
        parts = rel.split("/")
        for part in parts[:-1]:
            cur = cur.setdefault(part + "/", {})
        cur.setdefault(parts[-1] + ("  (sensitive or data, gitignored: listed by name, not read)"
                                    if marks and rel in marks else ""), None)

    def count(n: dict) -> int:
        return sum(1 if v is None else count(v) for v in n.values())

    lines = [root.name + "/"]

    def rec(n: dict, prefix: str, depth: int) -> None:
        entries = sorted(n.items(), key=lambda kv: (kv[1] is None, kv[0].lower()))
        shown = entries[:max_entries]
        for i, (name, sub) in enumerate(shown):
            last = i == len(shown) - 1 and len(entries) <= max_entries
            conn = "└── " if last else "├── "
            if sub is not None:
                lines.append(f"{prefix}{conn}{name}  ({count(sub)} files)")
                if depth < max_depth:
                    rec(sub, prefix + ("    " if last else "│   "), depth + 1)
            else:
                lines.append(f"{prefix}{conn}{name}")
        if len(entries) > max_entries:
            lines.append(f"{prefix}└── … {len(entries) - max_entries} more")

    rec(node, "", 1)
    return lines


def merge(info: dict, findings: list[Finding]) -> list[Finding]:
    """Put stack findings into the classic sections; return the ones that only go to 'Stack evidence'."""
    rest = []
    for f in findings:
        if f.category == "dependency":
            info["deps"].setdefault(f.id, f.notes)
        elif f.category == "route":
            method, _, path = f.id.partition(" ")
            info["routes"].append((method, path or "/", f.loc, f.module))
        elif f.category == "ui_route":
            info["ui_routes"].add((f.id, f.loc))
            if f.notes:
                info.setdefault("ui_route_notes", {})[f"{f.id} {f.loc}"] = f.notes
        elif f.category == "model":
            info["models"].append((f.id, f.notes or f.scanner, f.loc))
        elif f.category == "env":
            info["env"][f.id].add(f.loc)
        elif f.category == "test":
            if f.source not in info["tests"]:
                info["tests"].append(f.source)
            if f.notes:
                info.setdefault("test_notes", {})[f.source] = f.notes
        elif f.category == "screen":
            if f.source not in info["ui"]:
                info["ui"].append(f.source)
            rest.append(f)
        elif f.category == "permission":
            rest.append(f)
        elif f.category != "stack":
            rest.append(f)
    return rest


def render(root: Path, info: dict, findings: list[Finding], evidence: list[Finding], walker: paths.Walker,
           applied: list[str], max_depth: int, ctx_files: list[str]) -> str:
    out: list[str] = []
    w = out.append
    w(f"# Project inventory: {root.name}\n")
    w(f"Root: `{root}`  ")
    w(f"Snapshot: {git_snapshot(root)}  ")
    w(f"Files scanned (excluding ignored dirs): {info['files']}  ")
    w(f"Stack scanners applied: {', '.join(applied) or 'none'} (+ generic pass)\n")

    w("## ⚠ Sensitive files — do NOT open or quote their contents")
    for s in info["sensitive"] or ["none detected"]:
        w(f"- `{s}`" if s != "none detected" else f"- {s}")
    if info["data_files"]:
        w("Data files (databases, dumps, backups) — may hold real data, never read or copied:")
        for s in info["data_files"]:
            w(f"- `{s}`")
    if info["example_risks"]:
        w("Example files with a value that looks like a real credential (value not shown) — check them:")
        for s in info["example_risks"]:
            w(f"- `{s}`")
    w("")
    if info["sensitive_code"]:
        w("## Source files with sensitive-sounding names — read the logic if needed, never quote literal secrets")
        for s_ in info["sensitive_code"]:
            w(f"- `{s_}`")
        w("")

    w("## Languages (files / approx. lines)")
    for lang, n in info["langs"].most_common(12):
        w(f"- {lang}: {n} files, ~{info['lines'].get(lang, 0)} lines")
    w("")
    w("## Frameworks & key libraries detected")
    fw = generic.frameworks(info["deps"])
    w("- " + (", ".join(fw) if fw else "none detected from manifests"))
    w("")
    stacks = [f for f in findings if f.category == "stack"]
    if stacks:
        w("## Stacks detected (with evidence)")
        seen = set()
        for f in stacks:
            key = (f.id, f.source)
            if key in seen:
                continue
            seen.add(key)
            w(f"- {f.id} — `{f.loc}` ({f.status}){' — ' + security.redact(f.notes) if f.notes else ''}")
        w("")
    w("## Manifests & config files")
    for m in info["manifests"]:
        w(f"- `{m}`")
    w("")
    if info["packages"]:
        w("## Package metadata & scripts")
        for p in info["packages"]:
            w(f"### `{p['file']}` — {p.get('name') or ''} {p.get('version') or ''}")
            if p.get("description"):
                w(f"Description: {p['description']}")
            if p.get("engines"):
                w(f"Engines: {p['engines']}")
            if p.get("license"):
                w(f"License: {p['license']}")
            for k, v in (p.get("scripts") or {}).items():
                w(f"- `{k}`: `{security.redact(str(v))}`")
            w("")
    if info["py_scripts"]:
        w("## Python console scripts")
        for s in info["py_scripts"]:
            w(f"- `{s}`")
        w("")
    if info["make_targets"]:
        w("## Makefile targets")
        w("- " + ", ".join(f"`{t}`" for t in info["make_targets"]))
        w("")
    deps = sorted(info["deps"].items())
    w(f"## Dependencies ({len(deps)})")
    w(", ".join(f"{d}{(' ' + str(v)) if v else ''}" for d, v in deps[:CAP['deps']])
      + (f" … (+{len(deps) - CAP['deps']} more; full list in --json)" if len(deps) > CAP["deps"] else ""))
    w("")
    w("## Entry point candidates")
    entries = info["entry_points"][:30] + [f"{f.id} → {f.loc}" for f in findings if f.category == "entry"]
    for e in entries or ["none found"]:
        w(f"- `{e}`" if e != "none found" else f"- {e}")
    w("")
    w("## Environment variables (name → where used). Values are never read.")
    if info["env"]:
        for k in sorted(info["env"]):
            locs = sorted(info["env"][k])
            w(f"- `{k}` — {', '.join(locs[:4])}{' …' if len(locs) > 4 else ''}")
    else:
        w("- none detected")
    w("")
    modules = {r[3] for r in info["routes"]}
    w(f"## HTTP routes detected ({len(info['routes'])}) — heuristic, verify in code")
    seen_r = set()
    shown = 0
    for method, p, loc, mod in info["routes"]:
        key = (method, p, mod)    # the same path in two services is two routes
        if key in seen_r:
            continue
        seen_r.add(key)
        shown += 1
        if shown > CAP["routes"]:
            continue
        w(f"- `{method} {p}` — {loc}" + (f" (module `{mod or '.'}`)" if len(modules) > 1 else ""))
    if shown > CAP["routes"]:
        w(f"- … {shown - CAP['routes']} more (cap {CAP['routes']}; full list in --json)")
    if not info["routes"]:
        w("- none detected")
    w("")
    w(f"## UI screens / views ({len(info['ui'])}) — candidates for the user manual")
    for u in info["ui"][:CAP["ui"]]:
        w(f"- `{u}`")
    if len(info["ui"]) > CAP["ui"]:
        w(f"- … {len(info['ui']) - CAP['ui']} more")
    w("")
    if info["ui_routes"]:
        w(f"## Client-side routes ({len(info['ui_routes'])}) — screens the user navigates to")
        for path_, loc in sorted(info["ui_routes"])[:CAP["ui_routes"]]:
            note = info.get("ui_route_notes", {}).get(f"{path_} {loc}")
            w(f"- `{path_}` — `{loc}`" + (f" — {note}" if note else ""))
        if len(info["ui_routes"]) > CAP["ui_routes"]:
            w(f"- … {len(info['ui_routes']) - CAP['ui_routes']} more")
        w("")
    if info["roles"]:
        w("## Role / permission names seen in code")
        w("- " + ", ".join(sorted(info["roles"])))
        w("")
    if info["messages"]:
        w("## User-facing messages seen in code (sample of up to 60) — useful for troubleshooting tables")
        for m in sorted(info["messages"])[:60]:
            w(f"- \"{m}\"")
        w("")
    perm_extra = [f for f in evidence if f.category == "permission"]
    if info["perm_checks"] or perm_extra:
        w(f"## Permission checks ({len(info['perm_checks']) + len(perm_extra)}) — where the code decides who can do what; base for the roles matrix")
        w("Heuristic: verify each line. A check that only exists in the front end is not protection."
          + (" List capped at 400 lines." if len(info["perm_checks"]) >= 400 else ""))
        for c in info["perm_checks"]:
            w(f"- `{c}`")
        for f in perm_extra:
            w(f"- `{f.loc}: {f.id}` ({f.notes})")
        w("")
    w(f"## Data models / tables ({len(info['models'])})")
    for name, kind, loc in info["models"][:CAP["models"]]:
        w(f"- {name} ({security.redact(kind)}) — `{loc}`")
    if not info["models"]:
        w("- none detected")
    w("")
    if info["migrations"]:
        w("## Migration folders")
        for m in sorted(info["migrations"]):
            w(f"- `{m}`")
        w("")
    if info["jobs"]:
        w("## Scheduled / background job candidates")
        for j in info["jobs"][:30]:
            w(f"- `{j}`")
        w("")
    other = [f for f in evidence if f.category != "permission"]
    if other:
        w("## Stack evidence (by scanner and category)")
        w("`confirmed` = read from a manifest or declarative file · `heuristic` = pattern in code, verify · "
          "`unsupported` = format seen but not parsed.")
        groups: dict[tuple[str, str], list[Finding]] = defaultdict(list)
        for f in other:
            groups[(f.scanner, f.category)].append(f)
        for (sc, cat), items in sorted(groups.items()):
            w(f"### {sc} · {cat} ({len(items)})")
            for f in items[:CAP["evidence_per_category"]]:
                w(f"- {security.redact(f.id)} — `{f.loc}` ({f.status}){' — ' + security.redact(f.notes) if f.notes else ''}"
                  + (f" [module `{f.module}`]" if f.module and len(modules) > 1 else ""))
            if len(items) > CAP["evidence_per_category"]:
                w(f"- … {len(items) - CAP['evidence_per_category']} more (full list in --json)")
        w("")
    w("## Existing documentation")
    for d in info["docs"] or ["none"]:
        w(f"- `{d}`" if d != "none" else "- none")
    w("")
    if info["third_party_licenses"]:
        folders = sorted({t.rsplit("/", 1)[0] for t in info["third_party_licenses"]})
        w(f"## Third-party licenses ({len(info['third_party_licenses'])} files) — bundled fonts, libraries and binaries; "
          "list them in the README credits or the release guide, not as project docs")
        for fo in folders[:30]:
            w(f"- `{fo}/` ({sum(1 for t in info['third_party_licenses'] if t.rsplit('/', 1)[0] == fo)})")
        w("")
    import re
    test_rx = re.compile(r"\.(test|spec)\.\w+$|_test\.(py|go|dart)$|(^|/)test_[^/]*\.py$|(Tests?|Spec|IT)\.(cs|java|kt)$|(^|/)tests/.*\.rs$|\.rs$")
    notes = info.get("test_notes", {})
    drivers = [t for t in info["tests"] if notes.get(t, "").startswith("driver")]
    test_files = [t for t in info["tests"] if test_rx.search(t) and t not in drivers]
    helpers = [t for t in info["tests"] if t not in test_files and t not in drivers]
    by_kind: dict[str, int] = {}
    for t in test_files:
        m = re.match(r"([\w/ +]+): (\d+) test", notes.get(t, ""))
        if m:
            parts = re.search(r"\((\d+) unit, (\d+) widget\)", notes[t])
            if parts:
                by_kind["unit"] = by_kind.get("unit", 0) + int(parts.group(1))
                by_kind["widget"] = by_kind.get("widget", 0) + int(parts.group(2))
            else:
                by_kind[m.group(1)] = by_kind.get(m.group(1), 0) + int(m.group(2))
    totals = (f"; {sum(by_kind.values())} tests: " + ", ".join(f"{n} {k}" for k, n in sorted(by_kind.items()))) if by_kind else ""
    w(f"## Tests ({len(test_files)} test files{totals}; {len(helpers)} helpers) — the test plan lists every test file")
    for t in test_files:
        note = info.get("test_notes", {}).get(t)
        w(f"- `{t}`" + (f" — {note}" if note else ""))
    for d in drivers:
        w(f"- `{d}` — integration test driver (`flutter drive --driver`), runs the tests in integration_test/")
    if helpers:
        w("Helpers and fixtures: " + ", ".join(f"`{h}`" for h in helpers[:20]) + (" …" if len(helpers) > 20 else ""))
    w("")
    w("## CI / deployment")
    for c in info["ci"] or ["no CI config found"]:
        w(f"- `{c}`" if c != "no CI config found" else f"- {c}")
    w("")
    w("## Release / packaging (installers, store builds, packages) — base for the release guide")
    rel_items = info["release"] + [f"{f.loc} — {f.id}" for f in findings if f.category == "release"]
    for r_ in rel_items or ["none found"]:
        w(f"- `{r_}`" if r_ != "none found" else "- none found")
    w("")
    w("## Skipped or not read — the inventory does not cover these")
    summary = walker.skipped_summary()
    if summary:
        w("- " + ", ".join(f"{k}: {v}" for k, v in sorted(summary.items())))
        for rel, why in walker.skipped[:20]:
            w(f"  - `{rel}` — {why}")
        if len(walker.skipped) > 20:
            w(f"  - … {len(walker.skipped) - 20} more")
    w(f"- Always excluded folders (dependencies, caches, build output): {', '.join(sorted(paths.IGNORE_DIRS)[:12])}…")
    if info["generated"]:
        w(f"- Generated code ({info['generated']} files: *.g.dart, app_localizations*, *.gen.ts…): kept in the tree and the counts, "
          "but not used for screens, routes, roles, jobs or models.")
    w("- .gitignore support is a subset (no global excludes)" + ("; versioned files that match a pattern are still read (git ls-files)"
      if walker.tracked_ignored else "") + "; sensitive and data files are listed by name, never read.")
    w("")
    w("## Directory tree")
    w("```")
    out.extend(tree(root, ctx_files, max_depth, marks=walker.ignored_listed))
    w("```")
    return "\n".join(out)


def git_snapshot(root: Path) -> str:
    """Commit and number of uncommitted changes when the inventory was taken (read-only git, no index refresh).
    A later reader compares it with the current state before reusing facts from the inventory."""
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}

    def git(*a: str) -> str | None:
        try:
            r = subprocess.run(["git", "-C", str(root), *a], capture_output=True, text=True, timeout=20, env=env)
        except (OSError, subprocess.SubprocessError):
            return None
        return r.stdout if r.returncode == 0 else None

    head = git("rev-parse", "--short=12", "HEAD")
    if not head:
        return "not a git repository (or no commits): compare file dates before reusing this inventory"
    status = git("status", "--porcelain")
    changes = len([ln for ln in (status or "").splitlines() if ln.strip()])
    return f"git commit `{head.strip()}`, {changes} uncommitted change(s) at scan time"


def section_key(heading: str) -> str | None:
    title = heading[3:].strip()
    for key, prefixes in SECTION_KEYS.items():
        if any(title.startswith(p) for p in prefixes):
            return key
    return None


def split_sections(markdown: str) -> tuple[list[str], list[tuple[str | None, list[str]]]]:
    """Header lines, then (key, lines) per "## " section. Headings inside code fences (the tree) do not split."""
    head: list[str] = []
    sections: list[tuple[str | None, list[str]]] = []
    in_fence = False
    for line in markdown.splitlines():
        if line.startswith("```"):
            in_fence = not in_fence
        if not in_fence and line.startswith("## "):
            sections.append((section_key(line), [line]))
        elif sections:
            sections[-1][1].append(line)
        else:
            head.append(line)
    return head, sections


def parse_section_keys(value: str | None) -> tuple[set[str], set[str]]:
    """Whole-section keys and evidence categories (`evidence.<category>`). Unknown keys are a usage error."""
    keys: set[str] = set()
    evidence_cats: set[str] = set()
    for raw in (value or "").split(","):
        k = raw.strip().lower()
        if not k:
            continue
        if k.startswith("evidence."):
            evidence_cats.add(k.split(".", 1)[1])
        elif k in SECTION_KEYS:
            keys.add(k)
        else:
            raise reporting.UsageError(f"unknown section key: {k} (valid: {', '.join(SECTION_KEYS)}, evidence.<category>)")
    return keys, evidence_cats


def evidence_subset(lines: list[str], categories: set[str]) -> list[str]:
    """Keep the "## Stack evidence" heading and only the "### <scanner> · <category>" blocks asked for."""
    out = [lines[0]]
    keep = False
    for line in lines[1:]:
        if line.startswith("### "):
            cat = line[4:].split("·", 1)[-1].strip().split(" (", 1)[0].strip().lower()
            keep = cat in categories
        if keep:
            out.append(line)
    return out


def item_count(lines: list[str]) -> int:
    return sum(1 for ln in lines[1:] if ln.startswith(("- ", "| ", "  - ")) and not set(ln) <= set("|-: "))


def filter_inventory(markdown: str, sections: str | None, summary: bool) -> str:
    """Compact views of a Markdown inventory. The header and the sensitive files are always kept, so the
    "never open these" list travels with every extract."""
    keys, evidence_cats = parse_section_keys(sections)
    head, parts = split_sections(markdown)
    out = list(head)
    if summary:
        out.append("Summary view: one line per section. Ask for the ones you need with --sections <keys>.\n")
    for key, lines in parts:
        if key in ALWAYS_KEPT:
            out.extend(lines)
        elif summary:
            n = item_count(lines)
            extra = ""
            if key == "evidence":
                cats = sorted({ln[4:].split("·", 1)[-1].strip().split(" (", 1)[0].strip().lower()
                               for ln in lines if ln.startswith("### ")})
                extra = f" · categories (evidence.<category>): {', '.join(cats)}" if cats else ""
            out.append(f"- `{key or '?'}` — {lines[0][3:].strip()}" + (f" · {n} line(s)" if n else "") + extra)
        elif key in keys:
            out.extend(lines)
        elif key == "evidence" and evidence_cats:
            out.extend(evidence_subset(lines, evidence_cats) + [""])
    return "\n".join(out).rstrip() + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", nargs="?")
    ap.add_argument("--json", nargs="?", const="-", metavar="PATH", help="write the raw inventory as JSON to PATH, or alone: JSON to stdout")
    ap.add_argument("--max-depth", type=int, default=3)
    ap.add_argument("--sections", metavar="KEYS", help="only these sections, comma-separated (header and sensitive "
                    "files always kept): " + ",".join(SECTION_KEYS) + ", evidence.<category>")
    ap.add_argument("--summary", action="store_true", help="one line per section (header and sensitive files in full)")
    ap.add_argument("--from", dest="from_file", metavar="PATH", help="filter a saved Markdown inventory instead of scanning")
    args = ap.parse_args()
    compact = bool(args.sections) or args.summary

    if args.from_file:
        if args.root or args.json:
            raise reporting.UsageError("--from reads a saved inventory: do not pass a project root or --json")
        if not compact:
            raise reporting.UsageError("--from needs --sections or --summary")
        src = Path(args.from_file)
        if not src.is_file():
            raise reporting.UsageError(f"saved inventory not found: {args.from_file}")
        print(filter_inventory(src.read_text(encoding="utf-8"), args.sections, args.summary), end="")
        return reporting.EXIT_OK
    if not args.root:
        raise reporting.UsageError("pass the project root (or --from <saved inventory.md>)")
    if compact and args.json == "-":
        raise reporting.UsageError("--sections/--summary filter the Markdown report; --json alone prints JSON instead")
    parse_section_keys(args.sections)       # fail early on an unknown key, before scanning

    root = reporting.resolve_root(args.root)
    walker = paths.Walker(root)
    ctx = Context(root, walker, list(walker.files()))
    findings: list[Finding] = []
    applied = []
    for sc in STACK_SCANNERS:
        if sc.applies(ctx):
            applied.append(sc.NAME)
            findings += sc.scan(ctx)
    info = generic.collect(ctx)
    evidence = merge(info, findings)

    if args.json != "-":
        report = render(root, info, findings, evidence, walker, applied, args.max_depth, ctx.files)
        if compact:
            print(filter_inventory(report, args.sections, args.summary), end="")
        else:
            print(report)
    if args.json:
        dump = {k: (sorted(v) if isinstance(v, set) else v) for k, v in info.items()}
        dump["env"] = {k: sorted(v) for k, v in info["env"].items()}
        dump["langs"] = dict(info["langs"])
        dump["lines"] = dict(info["lines"])
        dump["routes"] = [list(r) for r in info["routes"]]
        dump["frameworks"] = generic.frameworks(info["deps"])
        dump["scanners_applied"] = applied
        dump["findings"] = [f.to_dict() for f in findings]
        dump["skipped"] = [{"path": p, "reason": r} for p, r in walker.skipped]
        reporting.write_json(dump, args.json)
    return reporting.EXIT_OK


if __name__ == "__main__":
    sys.exit(reporting.run(main))
