#!/usr/bin/env python3
"""Cross-check the user manual against the texts the application really shows.

Usage:
    python check_ui_texts.py <project_root> [--manual docs/MANUAL-DE-USUARIO.md] [--src dir ...]

Two directions:

  1. MANUAL -> CODE (precise). Every text the manual quotes between "double quotes" must exist in
     the code. Parts in *italics* inside a quote are variable (e.g. "Espere *N* minutos") and are
     skipped; texts the code builds with ${…}/{…}/%s/f-strings are matched as templates.
     A quote that is NOT found is either an invented/paraphrased message (fix it) or a text that
     is not an app message (a term from another system, an example) — check each one.

  2. CODE -> MANUAL (candidates). Sentences in the code that look like texts for the user
     (labels, help, notices, errors) and do not appear in the manual. It is noisy on purpose:
     triage each one — document it, or ignore it if it is internal (logs, CLI, demo data) or
     unreachable from the UI.

Exit code 1 when direction 1 finds quotes that are not in the code. Standard library only.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

SKIP_DIRS = {"node_modules", ".git", "dist", "build", "out", ".next", ".nuxt", "coverage", "cobertura",
             "vendor", ".venv", "venv", "__pycache__", "target", "bin", "obj", "docs"}
MIGRATION_DIRS = {"migrations", "migration", "drizzle", "alembic"}   # only SQL RAISE messages are read there
# Paths that hold demo/fixture data or internal tooling, not UI texts.
SKIP_PATH = re.compile(r"(^|/)(tests?|__tests__|e2e|cypress|pruebas|fixtures?|mocks?|__mocks__|seeds?|"
                       r"stories|storybook|demo|maqueta)(/|$)|\.(test|spec|stories)\.\w+$|_test\.\w+$|(^|/)test_[^/]*$|"
                       r"(^|/)(memoria|mock|fake|seed|demo|maqueta|ejemplos?|examples?|samples?)[^/]*\.\w+$|"
                       r"\.min\.\w+$|\.config\.\w+$|(^|/)\.[^/]+/", re.I)
MAX_BYTES = 400_000   # bigger files are bundles or generated code
CODE_EXT = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".vue", ".svelte", ".py", ".php", ".cs", ".cshtml",
            ".razor", ".java", ".kt", ".go", ".rb", ".dart", ".html", ".sql"}
SQL_RAISE_RE = re.compile(r"raise\s+(?:exception|notice|warning)?\s*'((?:''|[^'])*)'", re.I)
I18N_DIR = re.compile(r"(^|/)(locales?|i18n|lang|langs|translations?|messages)(/|$)", re.I)
LOG_LINE = re.compile(r"console\.|logger\.|\blog\.(info|warn|error|debug)|\bprint\(|logging\.|"
                      r"process\.std(out|err)|System\.out|Console\.Write|fmt\.Print|log\.Print|\.log\(")
STRING_RE = re.compile(r"""(?P<q>['"`])(?P<s>(?:\\.|(?!(?P=q)).)*?)(?P=q)""", re.S)
JSX_TEXT_RE = re.compile(r"[>}]([^<>{}]*[A-Za-zÁÉÍÓÚáéíóúÑñ][^<>{}]*)[<{]")
JSX_LINE_RE = re.compile(r">([^<>]*\{[^<>]*)<")   # element text with {expressions}: a template
INLINE_TAG_RE = re.compile(r"</?(b|strong|em|i|u|code|kbd|small|mark)(\s[^>]*)?>")
VAR_RE = re.compile(r"\$\{[^}]*\}|\{[^{}\n]{1,120}\}|%[sd]|%(?![a-zA-Z(])")   # last one: plpgsql RAISE placeholders
QUOTE_RE = re.compile(r'"((?:[^"\n|]|\n(?![ \t]*[\n|])){6,400}?)"')  # a quote may wrap to the next line


def _tpl_end(t: str, i: int) -> int:
    """t[i] is a backtick: index just after its closing backtick, skipping ${…} (which may hold nested templates)."""
    j = i + 1
    while j < len(t):
        c = t[j]
        if c == "\\":
            j += 2
            continue
        if c == "`":
            return j + 1
        if t.startswith("${", j):
            j = _expr_end(t, j + 2)
            continue
        j += 1
    return len(t)


def _expr_end(t: str, j: int) -> int:
    """j is just after '${': index just after the matching '}'."""
    depth = 1
    while j < len(t):
        c = t[j]
        if c in "'\"":
            k = j + 1
            while k < len(t) and t[k] != c and t[k] != "\n":
                k += 2 if t[k] == "\\" else 1
            j = k + 1
            continue
        if c == "`":
            j = _tpl_end(t, j)
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return j + 1
        j += 1
    return len(t)


def nested_templates(text: str):
    """Template literals with ${…} that hold other strings or templates (the plain regex cuts them short)."""
    i = text.find("`")
    while i != -1:
        end = _tpl_end(text, i)
        body = text[i + 1:end - 1]
        if "${" in body and re.search(r"\$\{[^}]*[`'\"]", body):
            yield text.count("\n", 0, i) + 1, body
        i = text.find("`", end)


def jsx_as_template(t: str) -> str:
    """JSX element text → template body: each top-level {expr} becomes ${expr}."""
    out, j, last = [], 0, 0
    while j < len(t):
        if t[j] == "{":
            end = _expr_end(t, j + 1)
            out += [t[last:j], "${", t[j + 1:end - 1], "}"]
            j = last = end
            continue
        j += 1
    out.append(t[last:])
    return "".join(out)


def split_template(s: str):
    """A template body → [('lit', text) | ('expr', code)], with balanced ${…}."""
    out, j, last = [], 0, 0
    while j < len(s):
        if s.startswith("${", j):
            out.append(("lit", s[last:j]))
            end = _expr_end(s, j + 2)
            out.append(("expr", s[j + 2:end - 1]))
            j = last = end
            continue
        j += 1
    out.append(("lit", s[last:]))
    return out


def template_regex(s: str) -> tuple[str, int]:
    """Regex for a code text with variables, and how many literal characters it fixes.
    A ternary or plural() picks one of its strings, so that part is known; anything else (a name, a number,
    `x || 'default'`) can be any text."""
    if "${" not in s:
        pieces, k = [], 0
        for m in VAR_RE.finditer(s):
            pieces += [("lit", s[k:m.start()]), ("expr", m.group(0))]
            k = m.end()
        pieces.append(("lit", s[k:]))
    else:
        pieces = split_template(s)
    rx, literal = "", 0
    for kind, txt in pieces:
        if kind == "lit":
            part = norm(txt).strip()
            if part:
                rx += r"\s*" + re.escape(part)
                literal += len(part)
            continue
        alts, alt_rx = [], []
        for m in re.finditer(r"'((?:\\.|[^'\\])*)'|\"((?:\\.|[^\"\\])*)\"", txt):
            alts.append(norm(m.group(1) if m.group(1) is not None else m.group(2)))
        for m in re.finditer(r"`", txt):
            pass
        k = txt.find("`")
        while k != -1:
            e = _tpl_end(txt, k)
            sub_rx, sub_lit = template_regex(txt[k + 1:e - 1])
            alt_rx.append((sub_rx, sub_lit))
            k = txt.find("`", e)
        fixed = (alts or alt_rx) and "||" not in txt and "??" not in txt and (
            re.search(r"\?[^:]+:", txt) or "plural" in txt)
        if fixed:
            opts = [re.escape(a) for a in sorted(alts, key=len, reverse=True)] + [r for r, _ in alt_rx]
            rx += r"\s*.{0,6}?(?:" + "|".join(opts) + ")"
            lens = [len(a) for a in alts] + [l for _, l in alt_rx]
            literal += min(lens) if lens else 0
        else:
            rx += r"\s*.{0,60}?"
    return rx, literal


def norm(s: str) -> str:
    s = re.sub(r"\*\*|__|`", "", s)
    s = re.sub(r"<[^>]{1,40}>", "", s)          # inline tags: como <b>Terminada</b>
    s = html.unescape(s).replace("’", "'").replace("‘", "'").replace("\u00a0", " ")
    return re.sub(r"\s+", " ", s).strip()


def looks_user_facing(s: str) -> bool:
    if len(s) < 12 or len(s.split()) < 3:
        return False
    if not re.match(r"^[A-ZÁÉÍÓÚÑÜ¿¡]", s) or not re.search(r"[a-záéíóúñü]{3}", s):
        return False
    if re.search(r"[{}<>=;\\]|https?:|\w+\.\w+\(|^\w+\(|^[A-Z_]+$|\b[a-z]+[A-Z]\w*\b|[a-z]_[a-z]", s):
        return False   # code, URLs, identifiers
    return True


def collect_sources(root: Path, src_dirs: list[str] | None) -> list[Path]:
    bases = [root / d for d in src_dirs] if src_dirs else [root]
    out = []
    for base in bases:
        for p in base.rglob("*"):
            if not p.is_file():
                continue
            rel = p.relative_to(root).as_posix()
            parts = set(p.relative_to(root).parts)
            if parts & SKIP_DIRS or SKIP_PATH.search(rel) or p.stat().st_size > MAX_BYTES:
                continue
            if parts & MIGRATION_DIRS and p.suffix.lower() != ".sql":
                continue
            if p.suffix.lower() in CODE_EXT or (p.suffix.lower() == ".json" and I18N_DIR.search(rel)):
                out.append(p)
    return out


def extract(path: Path, rel: str):
    """Yield (line, text, is_template_parts) for every string literal / JSX text / i18n value."""
    text = path.read_text(encoding="utf-8", errors="ignore")
    if path.suffix.lower() == ".json":
        try:
            def walk(o):
                if isinstance(o, dict):
                    for v in o.values():
                        yield from walk(v)
                elif isinstance(o, list):
                    for v in o:
                        yield from walk(v)
                elif isinstance(o, str):
                    yield o
            for v in walk(json.loads(text)):
                yield 0, v
        except json.JSONDecodeError:
            pass
        return
    if path.suffix.lower() == ".sql":
        for m in SQL_RAISE_RE.finditer(text):
            yield text.count("\n", 0, m.start()) + 1, m.group(1).replace("''", "'")
        return
    lines = text.splitlines()
    jsx = INLINE_TAG_RE.sub("", text) if path.suffix.lower() in (".tsx", ".jsx", ".vue", ".svelte", ".html", ".cshtml", ".razor", ".php") else ""
    for ln, body in nested_templates(text):
        yield ln, body
    for m in JSX_LINE_RE.finditer(jsx):
        if re.search(r"[A-Za-zÁÉÍÓÚáéíóú]{3}", VAR_RE.sub("", m.group(1))):
            yield jsx.count("\n", 0, m.start()) + 1, " ".join(jsx_as_template(m.group(1)).split())
    for rx, src in ((STRING_RE, text), (JSX_TEXT_RE, jsx)):
        for m in rx.finditer(src):
            s = m.group("s") if rx is STRING_RE else m.group(1)
            ln = src.count("\n", 0, m.start()) + 1
            if LOG_LINE.search(lines[ln - 1] if ln - 1 < len(lines) else ""):
                continue
            s = s.replace("\\n", " ").replace("\\'", "'").replace('\\"', '"').strip()
            if s:
                yield ln, s


def manual_quotes(md: str):
    """Quoted texts of the manual. Quotes are paired in order inside each paragraph, list item or table cell,
    so a short quote ("45 %") never shifts the pairing of the next ones."""
    blocks, cur = [], []
    for line in md.splitlines():
        if "|" in line:
            blocks += line.split("|")
            continue
        if not line.strip() or re.match(r"\s*(\d+\.|[-*+]|#+|>)\s", line):
            if cur:
                blocks.append(" ".join(cur))
            cur = [line] if line.strip() else []
        else:
            cur.append(line.strip())
    if cur:
        blocks.append(" ".join(cur))
    for b in blocks:
        b = b.replace("“", '"').replace("”", '"')
        pos = [m.start() for m in re.finditer('"', b)]
        for a, z in zip(pos[0::2], pos[1::2]):
            q = b[a + 1:z]
            if 6 <= len(q) <= 400:
                yield q


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--manual", help="path to the user manual (default: docs/MANUAL-DE-USUARIO.md or similar)")
    ap.add_argument("--src", nargs="*", help="source folders to scan (default: whole project)")
    ap.add_argument("--max", type=int, default=200, help="max candidates to print in direction 2")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    root = Path(args.root).resolve()
    if args.manual:
        manual_path = Path(args.manual) if Path(args.manual).is_absolute() else root / args.manual
    else:
        cands = [p for p in root.rglob("*.md") if not set(p.relative_to(root).parts) & (SKIP_DIRS - {"docs"})
                 and re.search(r"manual.*(usuario|user)|user.*(manual|guide)", p.name, re.I)
                 and not re.search(r"\.(en|es)\.md$", p.name)]
        if not cands:
            sys.exit("No user manual found; pass --manual.")
        manual_path = sorted(cands, key=lambda p: len(p.parts))[0]
    manual = manual_path.read_text(encoding="utf-8", errors="ignore")
    manual_no_code = re.sub(r"```.*?```", "", manual, flags=re.S)
    manual_no_code = re.sub(r"`[^`\n]*`", "", manual_no_code)
    manualN = norm(manual)

    literals: list[tuple[str, int, str]] = []
    for p in collect_sources(root, args.src):
        rel = p.relative_to(root).as_posix()
        for ln, s in extract(p, rel):
            literals.append((rel, ln, s))

    plain = set()
    templates = []
    for _, _, s in literals:
        if VAR_RE.search(s):
            for kind, txt in (split_template(s) if "${" in s else [("lit", x) for x in VAR_RE.split(s)]):
                if kind == "lit" and len(norm(txt).strip()) >= 6:
                    plain.add(norm(txt).strip())
            rx, literal = template_regex(s)
            if literal >= 8:
                templates.append(re.compile(rx, re.S))
        else:
            plain.add(norm(s))
    corpus = "\n".join(plain)

    # 1) MANUAL -> CODE
    not_found = []
    quotes = sorted(set(manual_quotes(manual_no_code)))
    for q in quotes:
        qn = norm(q)
        if len(qn.split()) < 2:
            continue
        whole = qn.strip(" .…")
        forms = {whole, qn.strip(), whole + "."}
        if whole in corpus or any(t.fullmatch(f) for t in templates for f in forms):
            continue
        if not re.search(r"\*[^*]+\*", q):
            # No *placeholders*: the quote is the whole text. Only an example value may differ.
            best = max((len(x) for x in plain if len(x) >= 8 and x.rstrip(" .") in qn), default=0)
            if best < 0.6 * len(whole):
                not_found.append(q)
            continue
        frags = [norm(x).strip(" .…«»“”") for x in re.split(r"\*[^*]+\*", q)]
        frags = [x for x in frags if len(x) >= 6]
        if not frags:
            continue  # only variable parts: nothing literal to verify
        if all(f in corpus or any(t.search(f) for t in templates) for f in frags):
            continue
        # A quote with an example value ("+20 desde el último") is fine if a code text covers most of it.
        best = max((len(x) for x in plain if len(x) >= 8 and x.rstrip(" .") in qn), default=0)
        if best >= 0.6 * len(qn.strip(" .")):
            continue
        not_found.append(q)

    print(f"Manual: {manual_path.relative_to(root).as_posix() if manual_path.is_relative_to(root) else manual_path}")
    print(f"Sources scanned: {len({r for r, _, _ in literals})} files, {len(literals)} strings\n")
    print(f"== 1. MANUAL -> CODE: {len(quotes)} quoted texts, {len(not_found)} not found in the code")
    for q in not_found:
        print(f'  NOT FOUND  "{q[:150]}"')

    # 2) CODE -> MANUAL
    seen, missing = set(), []
    for rel, ln, s in literals:
        key = s
        if VAR_RE.search(s):
            key = max(VAR_RE.split(s), key=len).strip()
        k = norm(key)
        if k in seen or not looks_user_facing(k):
            continue
        seen.add(k)
        if k.rstrip(" .:…") not in manualN:
            missing.append((rel, ln, s))
    print(f"\n== 2. CODE -> MANUAL: {len(seen)} user-facing candidates, {len(missing)} not in the manual (triage each)")
    by_file: dict[str, list] = {}
    for rel, ln, s in missing[: args.max]:
        by_file.setdefault(rel, []).append((ln, s))
    for rel, items in by_file.items():
        print(f"  {rel}")
        for ln, s in items:
            print(f"    {ln:>5}: {norm(s)[:140]}")
    if len(missing) > args.max:
        print(f"  … {len(missing) - args.max} more (use --max)")
    return 1 if not_found else 0


if __name__ == "__main__":
    sys.exit(main())
