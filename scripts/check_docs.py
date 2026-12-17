#!/usr/bin/env python3
"""Validate the Markdown documentation of a project.

Usage:
    python check_docs.py <project_root> [--files a.md b.md ...] [--bilingual]

Checks every README*/CHANGELOG*/CONTRIBUTING* at the root and every .md under docs/:
  ERRORS (exit code 1)
    - broken relative links and images (including #anchors to headings)
    - unbalanced ``` code fences
    - `npm|pnpm|yarn run <script>` / `make <target>` that do not exist in the project
    - text that looks like a real secret (API keys, tokens, passwords with values)
    - EN/ES pair with different structure (headings per level, code blocks, mermaid, tables)
    - EN/ES pair missing (only with --bilingual, or when the project already has *.es.md files)
    - coverage of every inventory (docs/**/.inventario-*.md: the user manual's, the roles matrix's…):
      every item must be checked `[x]`, link to the section that documents it, and name the concrete
      source file(s) where it was found (a `path/file.ext`, not a folder or a glob like `src/**`)
  WARNINGS
    - TODO markers, "⚠️ Pendiente de confirmar" and pending screenshots ([CAPTURA: …] / [SCREENSHOT: …])
    - documents loose in docs/ when the project uses the numbered folder layout (docs/NN-tema/)
    - empty sections (heading immediately followed by another heading of same/higher level)
    - inventory items that bundle several things (3+ quoted texts, or a list of 3+ in parentheses):
      split them, one verifiable thing per item, or a bundled item can be [x] with parts undocumented
    - EN/ES pair without a language switcher in the first lines

Standard library only. Never modifies files.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

SKIP_DIRS = {"node_modules", ".git", "vendor", ".venv", "venv", "dist", "build", ".next"}
LINK_RE = re.compile(r"!?\[(?:[^\]\[]|\[[^\]]*\])*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
TODO_RE = re.compile(r"\bTODO\b|\bPENDIENTE:")  # case-sensitive: "todo"/"Pendiente" are normal Spanish words
SHOT_RE = re.compile(r"\[(CAPTURA|SCREENSHOT)\s*:", re.I)
PENDING_RE = re.compile(r"Pendiente de confirmar|To be confirmed", re.I)
INVENTORY_GLOB = ".inventario-*.md"
DOCS_ROOT_OK = {"readme.md", "_sidebar.md", "_navbar.md", "_coverpage.md", "index.md", "home.md"}
ITEM_RE = re.compile(r"^\s*[-*]\s+\[([ xX])\]\s+(.*)$")
MD_LINK_RE = re.compile(r"\]\(\s*<?([^)\s>]+\.md)?(#[^)\s>]+)?>?\s*\)")
CMD_RE = re.compile(r"\b(?:npm|pnpm|yarn|bun)\s+run\s+([\w:.\-]+)|\bmake\s+([\w.\-]+)")
SECRET_RES = [
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}"),
    re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}"),
    re.compile(r"\bxox[abpr]-[A-Za-z0-9\-]{10,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"eyJ[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{10,}"),  # JWT
    re.compile(r"(?i)\b(password|passwd|pwd|secret|api[_-]?key|token|clave|contrase(?:ñ|n)a)\b\s*[:=]\s*['\"]?(?!<|\$|\{|TODO|your|tu_|su_|xxx|\*\*\*|changeme|cambiar|example|ejemplo)[A-Za-z0-9+/_\-!@#%^&*.]{8,}"),
]


def slugify(text: str) -> str:
    """GitHub-style heading anchor."""
    text = re.sub(r"`|\*\*|__|\[([^\]]*)\]\([^)]*\)", lambda m: m.group(1) or "", text)
    text = text.strip().lower()
    text = "".join(ch for ch in text if ch.isalnum() or ch in " -_" or unicodedata.category(ch).startswith("M"))
    return text.replace(" ", "-")


def strip_code(lines: list[str]) -> list[tuple[int, str, bool]]:
    """Return (lineno, text, in_code) tuples."""
    out, in_code = [], False
    for i, line in enumerate(lines, 1):
        if FENCE_RE.match(line):
            out.append((i, line, True))
            in_code = not in_code
            continue
        out.append((i, line, in_code))
    return out


def structure(text: str) -> dict:
    lines = text.splitlines()
    s = {"h1": 0, "h2": 0, "h3": 0, "h4": 0, "code_blocks": 0, "mermaid": 0, "tables": 0}
    in_code = False
    prev_table = False
    for line in lines:
        if FENCE_RE.match(line):
            if not in_code:
                s["code_blocks"] += 1
                if "mermaid" in line:
                    s["mermaid"] += 1
            in_code = not in_code
            continue
        if in_code:
            continue
        m = HEADING_RE.match(line)
        if m and len(m.group(1)) <= 4:
            s[f"h{len(m.group(1))}"] += 1
        is_sep = bool(re.match(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$", line))
        if is_sep and not prev_table:
            s["tables"] += 1
        prev_table = is_sep
    return s


def collect_files(root: Path, max_depth: int = 3) -> list[Path]:
    """README/CHANGELOG/CONTRIBUTING… at any level (monorepos) + every .md under a docs/ folder."""
    files = set()
    for p in root.rglob("*.md"):
        parts = p.relative_to(root).parts
        if set(parts) & SKIP_DIRS or any(x.startswith(".") for x in parts[:-1]):
            continue
        if len(parts) - 1 <= max_depth and re.match(r"(readme|changelog|contributing|security|code_of_conduct)", p.name, re.I):
            files.add(p)
        elif "docs" in parts[:-1]:
            files.add(p)
    return sorted(files)


def project_commands(root: Path) -> tuple[set[str], set[str], bool]:
    scripts, targets, has_pkg = set(), set(), False
    for pkg in root.rglob("package.json"):
        if set(pkg.relative_to(root).parts) & SKIP_DIRS:
            continue
        has_pkg = True
        try:
            scripts |= set((json.loads(pkg.read_text(encoding="utf-8", errors="ignore")) or {}).get("scripts", {}) or {})
        except json.JSONDecodeError:
            pass
    for mk in [root / "Makefile", root / "makefile"]:
        if mk.is_file():
            targets |= set(re.findall(r"^([A-Za-z0-9_\-.]+):(?!=)", mk.read_text(encoding="utf-8", errors="ignore"), re.M))
    return scripts, targets, has_pkg


LANG_SUFFIX = re.compile(r"\.(es|en)\.md$", re.I)


def counterpart(p: Path) -> tuple[Path | None, bool]:
    """Return (counterpart path or None, is_translation).

    Convention: the original keeps the plain name (X.md) and the translation adds the
    language suffix (X.es.md or X.en.md), whichever language the original is in.
    """
    m = LANG_SUFFIX.search(p.name)
    if m:
        return p.with_name(p.name[: m.start()] + ".md"), True
    for suf in (".es.md", ".en.md"):
        cand = p.with_name(p.name[:-3] + suf)
        if cand.exists():
            return cand, False
    return None, False


def check_inventories(root: Path, errors: list, warnings: list) -> list[str]:
    """Inventory coverage: every item must be [x], name its source file and link to the section that documents it."""
    report = []
    for inv in sorted(root.rglob(INVENTORY_GLOB)):
        if set(inv.relative_to(root).parts) & SKIP_DIRS:
            continue
        rel = inv.relative_to(root).as_posix()
        text = inv.read_text(encoding="utf-8", errors="ignore")
        total = done = 0
        for ln, line in enumerate(text.splitlines(), 1):
            m = ITEM_RE.match(line)
            if not m:
                continue
            total += 1
            item = m.group(2).strip()
            desc, _, rest = item.partition(" — ")
            paths = re.findall(r"`([^`]+)`", rest.split("→")[0]) if rest else []
            if not paths:
                errors.append(f"{rel}:{ln}: item without the source file where it was found (`ruta/archivo.ext`) — {item[:90]}")
            elif any("*" in p_ or not re.search(r"\.\w+$", p_.strip()) for p_ in paths):
                errors.append(f"{rel}:{ln}: source must be a concrete file, not a folder or glob ({', '.join(paths)[:60]}) — {desc[:70]}")
            quoted = re.findall(r'"[^"]+"', desc)
            listed = re.search(r"\(([^()]*,){2,}[^()]*\)", desc)
            if len(quoted) >= 3 or listed:
                warnings.append(f"{rel}:{ln}: item bundles several things — split it (one verifiable thing per item): {desc[:90]}")
            if m.group(1) == " ":
                errors.append(f"{rel}:{ln}: inventory item not documented — {item[:100]}")
                continue
            links = [lm for lm in MD_LINK_RE.finditer(item) if lm.group(1) or lm.group(2)]
            if not links:
                errors.append(f"{rel}:{ln}: item marked [x] without a link to the section that documents it — {item[:100]}")
                continue
            done += 1
        declared = re.search(r"Total:\s*(\d+)", text)
        if declared and int(declared.group(1)) != total:
            warnings.append(f"{rel}: header says Total: {declared.group(1)} but the list has {total} items — update it")
        if total == 0:
            errors.append(f"{rel}: inventory has no checklist items (- [ ] …)")
        status = "COMPLETE" if total and done == total else "INCOMPLETE"
        report.append(f"Coverage ({rel}): {done}/{total} items documented — {status}")
    return report


def check_layout(root: Path, warnings: list) -> None:
    """With the numbered layout (docs/01-requisitos/…), every document lives in its folder."""
    for docs in [d for d in root.rglob("docs") if d.is_dir() and not set(d.relative_to(root).parts) & SKIP_DIRS]:
        if not any(c.is_dir() and re.match(r"\d{2}-", c.name) for c in docs.iterdir()):
            continue
        for f in sorted(docs.glob("*.md")):
            if f.name.lower() not in DOCS_ROOT_OK:
                warnings.append(f"{f.relative_to(root).as_posix()}: loose document in docs/ — move it to its folder (docs/NN-tema/) and update the links")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--files", nargs="*", help="only check these files (paths relative to root or absolute)")
    ap.add_argument("--bilingual", action="store_true", help="require an EN/ES pair for every document")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    root = Path(args.root).resolve()
    files = [Path(f) if Path(f).is_absolute() else root / f for f in args.files] if args.files else collect_files(root)
    files = [f.resolve() for f in files if f.exists()]
    if not files:
        print("No Markdown documentation found.")
        return 0

    bilingual = args.bilingual or any(LANG_SUFFIX.search(f.name) for f in files)
    scripts, targets, has_pkg = project_commands(root)
    errors, warnings = [], []
    heading_cache: dict[Path, set[str]] = {}

    def anchors(p: Path) -> set[str]:
        if p not in heading_cache:
            found = set()
            for _, line, in_code in strip_code(p.read_text(encoding="utf-8", errors="ignore").splitlines()):
                m = HEADING_RE.match(line)
                if m and not in_code:
                    base = slugify(m.group(2))
                    n = 0
                    slug = base
                    while slug in found:
                        n += 1
                        slug = f"{base}-{n}"
                    found.add(slug)
                    if slug[:1].isdigit():
                        found.add("_" + slug)  # Docsify prefixes anchors that start with a digit
            for m in re.finditer(r"<a\s+(?:name|id)=\"([^\"]+)\"", p.read_text(encoding="utf-8", errors="ignore")):
                found.add(m.group(1))
            heading_cache[p] = found
        return heading_cache[p]

    for f in files:
        rel = f.relative_to(root).as_posix() if f.is_relative_to(root) else str(f)
        text = f.read_text(encoding="utf-8", errors="ignore")
        lines = text.splitlines()
        tagged = strip_code(lines)

        fences = sum(1 for _, l, _ in tagged if FENCE_RE.match(l))
        if fences % 2:
            errors.append(f"{rel}: unbalanced code fence (```) — {fences} fences")

        prev_heading = None
        for ln, line, in_code in tagged:
            if in_code:
                for m in CMD_RE.finditer(line):
                    script, target = m.group(1), m.group(2)
                    if script and has_pkg and script not in scripts:
                        errors.append(f"{rel}:{ln}: script `{script}` not found in any package.json")
                    if target and targets and target not in targets:
                        errors.append(f"{rel}:{ln}: make target `{target}` not found in Makefile")
            for rx in SECRET_RES:
                if rx.search(line):
                    errors.append(f"{rel}:{ln}: possible real secret — replace with a placeholder")
                    break
            if in_code:
                prev_heading = None  # a code block counts as section content
                continue
            if TODO_RE.search(line):
                warnings.append(f"{rel}:{ln}: TODO — {line.strip()[:100]}")
            if PENDING_RE.search(line) and f.name != INVENTORY_NAME:
                warnings.append(f"{rel}:{ln}: pendiente de confirmar — {line.strip()[:100]}")
            if SHOT_RE.search(line):
                warnings.append(f"{rel}:{ln}: pending screenshot — {line.strip()[:100]}")
            m = HEADING_RE.match(line)
            if m:
                level = len(m.group(1))
                if prev_heading and level <= prev_heading[1]:
                    warnings.append(f"{rel}:{prev_heading[0]}: empty section '{prev_heading[2]}'")
                prev_heading = (ln, level, m.group(2))
            elif line.strip():
                prev_heading = None
            for m in LINK_RE.finditer(line):
                target = m.group(1)
                if re.match(r"^[a-z][a-z0-9+.\-]*:", target, re.I) or target.startswith("//"):
                    continue
                path_part, _, anchor = target.partition("#")
                dest = f if not path_part else (f.parent / path_part.replace("%20", " ")).resolve()
                if path_part and not dest.exists():
                    errors.append(f"{rel}:{ln}: broken link → {target}")
                    continue
                if anchor.startswith("/"):
                    continue  # Docsify route (#/page), not a heading anchor
                if anchor and dest.suffix.lower() == ".md" and dest.is_file():
                    if anchor.lower() not in anchors(dest):
                        errors.append(f"{rel}:{ln}: anchor #{anchor} not found in {dest.name}")

        if bilingual:
            other, is_translation = counterpart(f)
            if other is None or not other.exists():
                expected = other.name if other else f"{f.name[:-3]}.es.md / {f.name[:-3]}.en.md"
                (errors if args.bilingual else warnings).append(f"{rel}: missing language counterpart {expected}")
            else:
                if not is_translation:
                    a, b = structure(text), structure(other.read_text(encoding="utf-8", errors="ignore"))
                    diffs = [f"{k}: {a[k]} vs {b[k]}" for k in a if a[k] != b[k]]
                    if diffs:
                        errors.append(f"{rel} ↔ {other.name}: structure differs ({'; '.join(diffs)})")
                head = "\n".join(lines[:8])
                if other.name not in head:
                    warnings.append(f"{rel}: no language switcher linking to {other.name} in the first lines")

    coverage = check_inventories(root, errors, warnings)
    check_layout(root, warnings)

    print(f"Checked {len(files)} file(s) in {root}")
    for line in coverage:
        print(line)
    for e in errors:
        print(f"ERROR   {e}")
    for w in warnings:
        print(f"WARN    {w}")
    print(f"\n{len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
