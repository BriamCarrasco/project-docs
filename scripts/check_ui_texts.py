#!/usr/bin/env python3
"""Cross-check the user manual against the texts the application really shows. Read-only.

Usage:
    python check_ui_texts.py <project_root> [--manual docs/10-usuario/MANUAL-DE-USUARIO.md] [--src dir ...]
                             [--strict] [--triage FILE] [--max 200] [--json [PATH]]

1. MANUAL -> CODE. Every text the manual quotes "between double quotes" and every **bold** interface label is
   compared, one by one, with the complete strings found in the code and translation files. Each gets a status:
     EXACT_MATCH     the whole text is a string of the code (only a final "." or "…" may differ)
     TEMPLATE_MATCH  it matches a code text built with variables (${x}, {x}, {{x}}, %s, ICU plural/select,
                     Dart $x) whose fixed part is substantial; or the quote marks the variable part in *italics*
     PARTIAL_MATCH   related but not equal: different case or punctuation, a longer or shorter version of a code
                     string, pieces found separately, or a template with too few fixed characters. NEVER counts as
                     exact: fix the quote or record why it is right in the triage file
     NOT_FOUND       no code text matches
     NOT_VERIFIABLE  nothing literal to compare (only *placeholders*)
   Bold rules (documented in references/user-manual.md): bold = an exact interface label. Not checked: headings,
   a bold lead-in that ends with ":" ("**Nota:**", "**Lista plana:**"), a bold line alone (sub-heading), a bold
   sentence ending in . ? ! (FAQ questions), bold inside links. Menu paths
   ("**Ajustes › Usuarios**") are checked part by part; a trailing ":" or required-field "*" is ignored.
   Example data, codes and texts of other systems go in `code` (never checked) — not in quotes or bold.

2. CODE -> MANUAL (heuristic candidates). Sentences of the code that look like texts for the user and do not
   appear in the manual. Triage each: document it, or record it in the triage file with the reason (internal,
   unreachable, demo data…).

Triage file (default: .triaje-textos-ui.md next to the manual), reusable and reviewable:
    ## Candidatos descartados
    - `Texto exacto del código` — motivo
    ## Citas revisadas
    - `Texto exacto citado en el manual` — motivo por el que es correcto aunque no coincida
Entries without a reason are reported; entries that no longer match anything are reported as stale.

Exit codes: 0 nothing blocking · 1 quotes NOT_FOUND (with --strict also PARTIAL_MATCH, NOT_VERIFIABLE and bold labels
not found or partial) · 2 bad arguments, no manual, no source code analysed, or an internal error.
Limits: string extraction is regex-based (no full parsers); string concatenation ("a" + x + "b") and texts that
come from the server or a database at run time are not reconstructed; code -> manual is a heuristic sample.
Standard library only.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import markdown as md  # noqa: E402
from common import paths, reporting, security  # noqa: E402
from common.reporting import UsageError  # noqa: E402

SKIP_DIRS = paths.IGNORE_DIRS | {"docs", "cobertura"}
MIGRATION_DIRS = {"migrations", "migration", "drizzle", "alembic"}   # only SQL RAISE messages are read there
SKIP_PATH = re.compile(r"(^|/)(tests?|__tests__|e2e|cypress|pruebas|fixtures?|mocks?|__mocks__|seeds?|integration_test|"
                       r"stories|storybook|demo|maqueta)(/|$)|\.(test|spec|stories)\.\w+$|_test\.\w+$|(^|/)test_[^/]*$|"
                       r"(^|/)(memoria|mock|fake|seed|demo|maqueta|ejemplos?|examples?|samples?)[^/]*\.\w+$|"
                       r"\.min\.\w+$|\.config\.\w+$|\.g\.dart$|\.freezed\.dart$|(^|/)\.[^/]+/", re.I)
MAX_BYTES = 400_000   # bigger files are bundles or generated code
CODE_EXT = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".vue", ".svelte", ".py", ".php", ".cs", ".cshtml",
            ".razor", ".java", ".kt", ".go", ".rb", ".dart", ".html", ".sql", ".swift", ".rs"}
I18N_DIR = re.compile(r"(^|/)(locales?|i18n|l10n|lang|langs|translations?|messages|assets/i18n)(/|$)", re.I)
SQL_RAISE_RE = re.compile(r"raise\s+(?:exception|notice|warning)?\s*'((?:''|[^'])*)'", re.I)
LOG_LINE = re.compile(r"console\.|logger\.|\blog\.(info|warn|error|debug)|\bprint\(|logging\.|debugPrint\(|"
                      r"process\.std(out|err)|System\.out|Console\.Write|fmt\.Print|log\.Print|\.log\(|println!\(|eprintln!\(")
STRING_RE = re.compile(r"""(?P<q>['"`])(?P<s>(?:\\.|(?!(?P=q)).)*?)(?P=q)""", re.S)
JSX_TEXT_RE = re.compile(r"[>}]([^<>{}]*[A-Za-zÁÉÍÓÚáéíóúÑñ][^<>{}]*)[<{]")
JSX_LINE_RE = re.compile(r">([^<>]*\{[^<>]*)<")   # element text with {expressions}: a template
INLINE_TAG_RE = re.compile(r"</?(b|strong|em|i|u|code|kbd|small|mark)(\s[^>]*)?>")
# Variables inside code texts: {{x}} (Angular, Vue, i18next), {x}/{0} (MessageFormat, ARB, Python, C#),
# %s %d %1$s %(name)s %@ (printf family), a bare % (plpgsql RAISE). Dart/Kotlin $name is added per file.
VAR_RE = re.compile(r"\{\{[^{}]*\}\}|\{[^{}\n]{1,120}\}|%(?:\d+\$)?[sdif@]|%\(\w+\)[sd]|%(?![a-zA-Z(])")
DART_VAR_RE = re.compile(r"\$[A-Za-z_]\w*")
ICU_RE = re.compile(r"\{\s*(\w+)\s*,\s*(plural|select|selectordinal)\s*,")
STATUS_ORDER = ["EXACT_MATCH", "TEMPLATE_MATCH", "PARTIAL_MATCH", "NOT_FOUND", "NOT_VERIFIABLE", "REVIEWED"]


# --------------------------------------------------------------------------- normalisation

def norm(s: str) -> str:
    s = re.sub(r"\*\*|__|`", "", s)
    s = re.sub(r"<[^>]{1,40}>", "", s)          # inline tags: como <b>Terminada</b>
    s = html.unescape(s).replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').replace("\u00a0", " ")
    return re.sub(r"\s+", " ", s).strip()


def loose(s: str) -> str:
    """Case- and punctuation-insensitive form, only to classify PARTIAL matches."""
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", s.lower())).strip()


def trim_end(s: str) -> str:
    return s.rstrip(" .…").rstrip()


# --------------------------------------------------------------------------- templates (JS ${…})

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
    """j is just after '${' (or '{'): index just after the matching '}'."""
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


# --------------------------------------------------------------------------- patterns
# A pattern is a list of pieces: ("lit", text) | ("var",) | ("alt", [pattern, ...]).

def _icu_pieces(s: str) -> list | None:
    """ICU MessageFormat plural/select → pieces with alternatives (`#` is the number)."""
    m = ICU_RE.search(s)
    if not m:
        return None
    end = _expr_end(s, m.start() + 1)
    body = s[m.end():end - 1]
    alts, j = [], 0
    while j < len(body):
        k = body.find("{", j)
        if k == -1:
            break
        e = _expr_end(body, k + 1)
        alts.append(to_pattern(body[k + 1:e - 1].replace("#", "{n}")))
        j = e
    return to_pattern(s[:m.start()]) + ([("alt", alts)] if alts else [("var",)]) + to_pattern(s[end:])


def _split_vars(s: str, dart: bool) -> list:
    rx = re.compile(VAR_RE.pattern + (r"|" + DART_VAR_RE.pattern if dart else ""))
    out, k = [], 0
    for m in rx.finditer(s):
        out += [("lit", s[k:m.start()]), ("var",)]
        k = m.end()
    out.append(("lit", s[k:]))
    return out


def to_pattern(s: str, dart: bool = False) -> list:
    icu = _icu_pieces(s)
    if icu is not None:
        return icu
    if "${" not in s:
        return _split_vars(s, dart)
    out = []
    for kind, txt in split_template(s):
        if kind == "lit":
            out += _split_vars(txt, dart) if dart else [("lit", txt)]
            continue
        alts = [to_pattern(norm(m.group(1) if m.group(1) is not None else m.group(2)))
                for m in re.finditer(r"'((?:\\.|[^'\\])*)'|\"((?:\\.|[^\"\\])*)\"", txt)]
        k = txt.find("`")
        while k != -1:
            e = _tpl_end(txt, k)
            alts.append(to_pattern(txt[k + 1:e - 1]))
            k = txt.find("`", e)
        fixed = alts and "||" not in txt and "??" not in txt and (re.search(r"\?[^:]+:", txt) or "plural" in txt)
        out.append(("alt", alts) if fixed else ("var",))
    return out


def has_vars(p: list) -> bool:
    return any(x[0] != "lit" for x in p)


def literal_len(p: list) -> int:
    n = 0
    for x in p:
        if x[0] == "lit":
            n += len(norm(x[1]))
        elif x[0] == "alt":
            n += min((literal_len(a) for a in x[1]), default=0)
    return n


def longest_literal(p: list) -> str:
    lits = [norm(x[1]) for x in p if x[0] == "lit"]
    return max(lits, key=len, default="")


def pattern_regex(p: list) -> str:
    rx = ""
    for x in p:
        if x[0] == "lit":
            part = norm(x[1])
            if part:
                rx += r"\s*" + re.escape(part)
        elif x[0] == "var":
            rx += r"\s*.{1,60}?"
        else:
            rx += r"\s*.{0,6}?(?:" + "|".join(pattern_regex(a) or "" for a in x[1]) + ")"
    return rx


def render_variants(p: list, limit: int = 32) -> list[str]:
    """The texts a pattern can produce, with each free variable shown as \\x00."""
    outs = [""]
    for x in p:
        if x[0] == "lit":
            outs = [o + x[1] for o in outs]
        elif x[0] == "var":
            outs = [o + "\x00" for o in outs]
        else:
            subs = [v for a in x[1] for v in render_variants(a, limit)] or ["\x00"]
            outs = [o + s for o in outs for s in subs][:limit]
    return [norm(o) for o in outs[:limit]]


class Template:
    def __init__(self, text: str, pattern: list, evidence: str) -> None:
        self.text = text
        self.pattern = pattern
        self.literal = literal_len(pattern)
        self.key = longest_literal(pattern)
        rx = pattern_regex(pattern)
        self.rx = re.compile(rx, re.S)
        self.rx_i = re.compile(rx, re.S | re.I)
        self.variants = render_variants(pattern)
        self.evidence = evidence


# --------------------------------------------------------------------------- extraction

def collect_sources(walker: paths.Walker, root: Path, src_dirs: list[str] | None) -> list[str]:
    prefixes = [d.strip("/").replace("\\", "/") + "/" for d in src_dirs] if src_dirs else None
    out = []
    for rel in walker.files():
        if prefixes and not any(rel.startswith(p) for p in prefixes):
            continue
        parts = set(rel.split("/")[:-1])
        low = rel.lower()
        ext = Path(rel).suffix.lower()
        if SKIP_PATH.search(rel):
            continue
        if parts & MIGRATION_DIRS and ext != ".sql":
            continue
        i18n = (ext in (".json", ".arb", ".yml", ".yaml") and I18N_DIR.search(rel)) or ext in (".arb", ".xlf", ".xliff", ".strings") \
            or (ext == ".properties" and re.search(r"(^|/)messages[^/]*\.properties$|(^|/)(i18n|l10n|locales?)/", low)) \
            or (ext == ".xml" and re.search(r"(^|/)res/values[^/]*/strings\.xml$", low))
        if ext in CODE_EXT or i18n:
            out.append(rel)
    return out


def _json_strings(o, key=""):
    if isinstance(o, dict):
        for k, v in o.items():
            if str(k).startswith("@"):
                continue   # ARB metadata
            yield from _json_strings(v, f"{key}.{k}" if key else str(k))
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from _json_strings(v, f"{key}[{i}]")
    elif isinstance(o, str):
        yield key, o


def extract(rel: str, text: str):
    """Yield (evidence, text, is_dart) for every string literal / JSX text / translation value."""
    ext = Path(rel).suffix.lower()
    if ext in (".json", ".arb"):
        try:
            for key, v in _json_strings(json.loads(text)):
                yield f"{rel} [{key}]", v, False
        except json.JSONDecodeError:
            pass
        return
    if ext == ".properties":
        for i, line in enumerate(text.splitlines(), 1):
            m = re.match(r"\s*([^#!=:\s][^=:]*?)\s*[=:]\s*(.*)$", line)
            if m and m.group(2):
                v = re.sub(r"\\u([0-9a-fA-F]{4})", lambda x: chr(int(x.group(1), 16)), m.group(2)).replace("''", "'")
                yield f"{rel}:{i} [{m.group(1).strip()}]", v, False
        return
    if ext in (".xlf", ".xliff", ".xml", ".strings", ".yml", ".yaml"):
        if ext in (".xlf", ".xliff"):
            rx = re.compile(r"<(?:source|target)[^>]*>(.*?)</(?:source|target)>", re.S)
        elif ext == ".xml":
            rx = re.compile(r"<string\b[^>]*name=\"([^\"]+)\"[^>]*>(.*?)</string>", re.S)
        elif ext == ".strings":
            rx = re.compile(r"^\s*\"([^\"]+)\"\s*=\s*\"((?:\\.|[^\"\\])*)\"\s*;", re.M)
        else:
            rx = re.compile(r"^\s*([\w.\-]+):\s*[\"']?(.+?)[\"']?\s*$", re.M)
        for m in rx.finditer(text):
            val = m.group(m.lastindex)
            key = m.group(1) if m.lastindex and m.lastindex > 1 else ""
            val = re.sub(r"<x\b[^>]*/>", "{x}", val).replace("\\'", "'").replace('\\"', '"')
            yield f"{rel}:{text.count(chr(10), 0, m.start()) + 1}" + (f" [{key}]" if key else ""), html.unescape(val), False
        return
    if ext == ".sql":
        for m in SQL_RAISE_RE.finditer(text):
            yield f"{rel}:{text.count(chr(10), 0, m.start()) + 1}", m.group(1).replace("''", "'"), False
        return
    dart = ext in (".dart", ".kt")
    lines = text.splitlines()
    markup = ext in (".tsx", ".jsx", ".vue", ".svelte", ".html", ".cshtml", ".razor", ".php")
    jsx = INLINE_TAG_RE.sub("", text) if markup else ""
    for ln, body in nested_templates(text):
        yield f"{rel}:{ln}", body, dart
    for m in JSX_LINE_RE.finditer(jsx):
        if re.search(r"[A-Za-zÁÉÍÓÚáéíóú]{3}", VAR_RE.sub("", m.group(1))):
            yield f"{rel}:{jsx.count(chr(10), 0, m.start()) + 1}", " ".join(jsx_as_template(m.group(1)).split()), False
    for rx, src in ((STRING_RE, text), (JSX_TEXT_RE, jsx)):
        for m in rx.finditer(src):
            s = m.group("s") if rx is STRING_RE else m.group(1)
            ln = src.count("\n", 0, m.start()) + 1
            if LOG_LINE.search(lines[ln - 1] if ln - 1 < len(lines) else ""):
                continue
            s = s.replace("\\n", " ").replace("\\'", "'").replace('\\"', '"').strip()
            if s:
                yield f"{rel}:{ln}", s, dart


class CodeTexts:
    def __init__(self) -> None:
        self.plain: dict[str, list[str]] = {}       # normalised text → evidence
        self.stripped: dict[str, str] = {}          # text without final ".:*…" → normalised text
        self.loose: dict[str, str] = {}             # case/punctuation-insensitive → normalised text
        self.templates: list[Template] = []
        self.literal_parts: set[str] = set()
        self.files: set[str] = set()
        self.count = 0

    def add(self, evidence: str, s: str, dart: bool) -> None:
        self.count += 1
        self.files.add(evidence.split(":")[0].split(" [")[0])
        p = to_pattern(s, dart)
        if has_vars(p):
            for x in p:
                if x[0] == "lit" and len(norm(x[1])) >= 3:
                    self.literal_parts.add(norm(x[1]))
            self.templates.append(Template(s, p, evidence))
            return
        n = norm(s)
        if not n:
            return
        self.plain.setdefault(n, []).append(evidence)
        self.stripped.setdefault(n.rstrip(" .:*…").rstrip(), n)
        self.loose.setdefault(loose(n), n)


# --------------------------------------------------------------------------- manual side

def manual_quotes(text: str, accept=None):
    """(line, quote) for every "quoted" text. Quotes are paired in order inside each paragraph, list item,
    heading/blockquote or table cell, so a short quote never shifts the pairing of the next ones.

    A message can carry straight quotes of its own (`Use "Abrir en Outlook".`), and the manual must copy it exactly.
    So, when `accept` is given, each opening quote first tries the longest span that ends at a later straight quote
    of the same block, keeps an even number of inner quotes, and that `accept` recognises (exists in the code);
    only if none does is it paired with the nearest closing quote."""
    blocks: list[tuple[int, str]] = []
    cur, start = [], 0
    for i, line in enumerate(text.splitlines(), 1):
        if "|" in line and re.match(r"^\s*\|", line):
            blocks += [(i, c) for c in line.split("|")]
            continue
        if not line.strip() or re.match(r"\s*(\d+\.|[-*+]|#+|>)\s", line):
            if cur:
                blocks.append((start, " ".join(cur)))
            cur, start = ([line] if line.strip() else []), i
        else:
            if not cur:
                start = i
            cur.append(line.strip())
    if cur:
        blocks.append((start, " ".join(cur)))
    for ln, b in blocks:
        # Straight quotes delimit; curly quotes inside them are part of the text ("Nada coincide con “x”").
        # Outside straight quotes, “…” also delimits a quote.
        i, n = 0, len(b)
        while i < n:
            c = b[i]
            close = '"' if c == '"' else "”" if c == "“" else None
            if close == '"' and accept is not None:
                later = [k for k in range(i + 1, min(n, i + 402)) if b[k] == '"']
                hit = None
                for idx in range(len(later) - 1, 0, -1):     # farthest first; idx 0 is the nearest, the default pairing
                    if idx % 2 == 0 and 1 <= len(b[i + 1:later[idx]].strip()) <= 400 and accept(b[i + 1:later[idx]]):
                        hit = later[idx]
                        break
                if hit is not None:
                    yield ln, b[i + 1:hit]
                    i = hit + 1
                    continue
            if close:
                z = b.find(close, i + 1)
                if z == -1:
                    break
                q = b[i + 1:z]
                if 1 <= len(q.strip()) <= 400:
                    yield ln, q
                i = z + 1
                continue
            i += 1


BOLD_RE = re.compile(r"\*\*((?:[^*\n]|\*(?!\*))+?)\*\*")


def manual_bold_labels(lines: list[md.Line]):
    """(line, label) for bold interface labels, following the documented rules. Bold may wrap lines, so it is
    read per paragraph, list item or table cell."""
    blocks: list[tuple[int, str]] = []
    cur, start = [], 0
    for ln in lines:
        t = ln.text
        if ln.in_code or md.HEADING_RE.match(t) or not t.strip() or re.match(r"^\s*\|", t) or \
                re.match(r"\s*(\d+\.|[-*+]|>)\s", t):
            if cur:
                blocks.append((start, " ".join(cur)))
            cur = []
            if re.match(r"^\s*\|", t):
                blocks += [(ln.no, c) for c in t.split("|")]
            elif not ln.in_code and t.strip() and not md.HEADING_RE.match(t):
                cur, start = [t], ln.no
            continue
        if not cur:
            start = ln.no
        cur.append(t.strip())
    if cur:
        blocks.append((start, " ".join(cur)))
    for no, block in blocks:
        text = md.strip_inline_code(block)
        text = re.sub(r"\[[^\]]*\]\([^)]*\)", lambda m: " " * len(m.group(0)), text)   # bold inside link text
        if re.fullmatch(r"\s*(?:[-*+]\s+|\d+\.\s+)?\*\*[^*]+\*\*\s*:?\s*", text):
            continue   # a bold line alone is an editorial sub-heading
        for m in BOLD_RE.finditer(text):
            label = m.group(1).strip()
            after = text[m.end():m.end() + 2]
            before = text[:m.start()]
            lead_in = re.fullmatch(r"\s*(?:>\s*)*(?:[-*+]\s+|\d+\.\s+)?", before) is not None
            if label.endswith(":") or (after.startswith(":") and lead_in):
                continue   # editorial lead-in: **Nota:**, **Lista plana:**
            if re.search(r"[.?!]$", label) or label.startswith(("¿", "¡")):
                continue   # a whole sentence (FAQ question, emphasis), not a label; messages go in quotes
            if not re.search(r"[^\W\d_]", label):
                continue
            for part in re.split(r"\s+(?:›|→|>)\s+", label):
                part = re.sub(r"\s*(?:\\\*|\\|\*)$", "", part.strip().rstrip(":")).strip()   # required-field marker: * or \* (the bold may close before it)
                if part:
                    yield no, part


def quote_pattern(q: str) -> tuple[list[str], int]:
    """Literal fragments of a quote around its *placeholders*, and how many placeholders it has."""
    frags = re.split(r"(?<!\*)\*(?!\*)[^*]+?(?<!\*)\*(?!\*)", q)
    return [norm(f) for f in frags], len(frags) - 1


def classify(q: str, code: CodeTexts, is_label: bool = False) -> tuple[str, str, str]:
    """(status, reason, evidence)."""
    frags, n_ph = quote_pattern(q)
    if n_ph:
        lits = [f for f in frags if f.strip(" .…")]
        if not lits:
            return "NOT_VERIFIABLE", "only variable parts (*placeholders*): nothing literal to compare", ""
        rx = r"\s*(?:\x00|.{1,60}?)\s*".join(re.escape(f.strip()) for f in frags)
        rx_c, rx_ci = re.compile(rx, re.S), re.compile(rx, re.S | re.I)
        for t in code.templates:
            if any(rx_c.fullmatch(v) or rx_c.fullmatch(trim_end(v)) for v in t.variants):
                return "TEMPLATE_MATCH", "matches a code text built with variables", t.evidence
        # Reverse: the code template covers the quote, where a code variable may render extra text ("45 %").
        rendered = norm("\x00".join(frags))
        q_lit = sum(len(f.strip()) for f in frags)
        for t in code.templates:
            if t.key and len(t.key) >= 3 and t.key in rendered and t.literal >= 0.6 * q_lit and \
                    (t.rx.fullmatch(rendered) or t.rx.fullmatch(trim_end(rendered))):
                return "TEMPLATE_MATCH", "matches a code text built with variables", t.evidence
        for n, ev in code.plain.items():
            if rx_c.fullmatch(n) or rx_c.fullmatch(trim_end(n)):
                return "TEMPLATE_MATCH", "matches a literal code text (the placeholder stands for a fixed value)", ev[0]
        for t in code.templates:
            if any(rx_ci.fullmatch(v) for v in t.variants):
                return "PARTIAL_MATCH", "matches a template only ignoring case", t.evidence
        pieces = [f.strip(" .…") for f in lits if len(f.strip(" .…")) >= 3]
        if pieces and all(any(p in n for n in code.plain) or any(p in lp for lp in code.literal_parts) for p in pieces):
            return "PARTIAL_MATCH", "its fixed pieces exist in the code, but not as one text", ""
        return "NOT_FOUND", "", ""

    qn = norm(q)
    if not qn:
        return "NOT_VERIFIABLE", "empty", ""
    candidates = {qn, trim_end(qn), trim_end(qn) + ".", trim_end(qn) + "…"}
    if is_label:
        candidates.add(qn.rstrip(" :*").rstrip())
    for c in candidates:
        if c in code.plain:
            return "EXACT_MATCH", "", code.plain[c][0]
    if is_label and qn in code.stripped:
        n = code.stripped[qn]
        return "EXACT_MATCH", "", code.plain[n][0]
    weak = None
    for t in code.templates:
        if len(t.key) < 2 or t.key not in qn:
            continue   # a template with no fixed text validates nothing
        for c in (qn, trim_end(qn)):
            if t.rx.fullmatch(c):
                if t.literal >= max(3, 0.4 * len(c)):
                    return "TEMPLATE_MATCH", "matches a code text built with variables", t.evidence
                weak = weak or t
    if weak:
        return "PARTIAL_MATCH", "matches only a template with few fixed characters (example data? use `code`)", weak.evidence
    lq = loose(qn)
    if lq and lq in code.loose:
        n = code.loose[lq]
        return "PARTIAL_MATCH", f'differs in case or punctuation from "{n[:80]}"', code.plain[n][0]
    for t in code.templates:
        if len(t.key) >= 2 and t.key.lower() in qn.lower() and t.rx_i.fullmatch(qn):
            return "PARTIAL_MATCH", "matches a template only ignoring case", t.evidence
    best = None
    if len(qn) >= 4:
        for n, ev in code.plain.items():
            if len(n) < 4:
                continue
            if n in qn and n != qn and len(n) >= 0.5 * len(qn):
                if best is None or len(n) > len(best[0]):
                    best = (n, ev[0], "the code text is shorter: the quote adds words")
            elif qn in n and n != qn and len(qn) >= 8:
                if best is None or len(n) < len(best[0]):
                    best = (n, ev[0], "the quote is only part of a longer code text")
    if best:
        return "PARTIAL_MATCH", f'{best[2]}: "{best[0][:80]}"', best[1]
    if len(qn) >= 8:
        for t in code.templates:
            if any(qn in norm(x[1]) for x in t.pattern if x[0] == "lit"):
                return "PARTIAL_MATCH", f'the quote is only part of a code text built with variables: "{norm(t.text)[:80]}"', t.evidence
    return "NOT_FOUND", "", ""


# --------------------------------------------------------------------------- triage register

def read_triage(path: Path | None) -> tuple[dict[str, str], dict[str, str], list[str]]:
    discarded, reviewed, problems = {}, {}, []
    if not path or not path.is_file():
        return discarded, reviewed, problems
    section = None
    for i, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
        h = re.match(r"^#{2,3}\s+(.*)", line)
        if h:
            t = h.group(1).lower()
            section = "discarded" if "descart" in t or "discard" in t else "reviewed" if "revis" in t or "review" in t else None
            continue
        m = re.match(r"^\s*[-*]\s+`([^`]+)`\s*(?:—|--|-)?\s*(.*)$", line)
        if not m or not section:
            continue
        text, reason = norm(m.group(1)), m.group(2).strip()
        if not reason:
            problems.append(f"line {i}: entry without a reason: `{text[:60]}`")
        (discarded if section == "discarded" else reviewed)[text] = reason
    return discarded, reviewed, problems


# --------------------------------------------------------------------------- main

def looks_user_facing(s: str) -> bool:
    if len(s) < 12 or len(s.split()) < 3:
        return False
    if not re.match(r"^[A-ZÁÉÍÓÚÑÜ¿¡]", s) or not re.search(r"[a-záéíóúñü]{3}", s):
        return False
    if re.search(r"[{}<>=;\\]|https?:|\w+\.\w+\(|^\w+\(|^[A-Z_]+$|\b[a-z]+[A-Z]\w*\b|[a-z]_[a-z]", s):
        return False   # code, URLs, identifiers
    return True


def find_manual(root: Path, files: list[str]) -> Path | None:
    cands = [f for f in files if f.lower().endswith(".md") and "/" in f
             and re.search(r"manual.*(usuario|user)|user.*(manual|guide)", f.rsplit("/", 1)[-1], re.I)
             and not re.search(r"\.(en|es)\.md$", f)]
    if not cands:
        return None
    return root / sorted(cands, key=lambda p: (p.count("/"), p))[0]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--manual", help="path to the user manual (default: the first *MANUAL*USUARIO*.md / *user*manual*.md)")
    ap.add_argument("--src", nargs="*", help="source folders to scan, relative to root (default: whole project)")
    ap.add_argument("--max", type=int, default=200, help="max candidates to print in direction 2")
    ap.add_argument("--strict", action="store_true", help="PARTIAL_MATCH, NOT_VERIFIABLE and bold labels also fail")
    ap.add_argument("--triage", help="triage register (default: .triaje-textos-ui.md next to the manual)")
    ap.add_argument("--no-bold", action="store_true", help="do not check **bold** interface labels")
    ap.add_argument("--json", nargs="?", const="-", metavar="PATH", help="structured output: to stdout, or to PATH")
    args = ap.parse_args()

    root = reporting.resolve_root(args.root)
    walker = paths.Walker(root, ignore_dirs=SKIP_DIRS, max_bytes=MAX_BYTES)
    if args.manual:
        manual_path = Path(args.manual) if Path(args.manual).is_absolute() else root / args.manual
        if not manual_path.is_file():
            raise UsageError(f"manual not found: {args.manual}")
    else:
        doc_walker = paths.Walker(root, ignore_dirs=SKIP_DIRS - {"docs"})
        manual_path = find_manual(root, list(doc_walker.files()))
        if manual_path is None:
            raise UsageError("no user manual found; pass --manual. Nothing was verified.")
    for d in args.src or []:
        if paths.safe_join(root, d) is None or not (root / d).is_dir():
            raise UsageError(f"--src folder does not exist inside the root: {d}")

    manual = manual_path.read_text(encoding="utf-8", errors="ignore")
    fences = md.scan_fences(manual)
    no_code = "\n".join(md.strip_inline_code(l.text) if not l.in_code else "" for l in fences.lines)
    manual_n = norm(manual)

    code = CodeTexts()
    sources = collect_sources(walker, root, args.src)
    for rel in sources:
        text = walker.read(rel)
        if text is None:
            continue
        for ev, s, dart in extract(rel, text):
            code.add(ev, s, dart)
    if not code.files:
        raise UsageError("no source code was analysed (no readable code or translation files): nothing was verified")

    triage_path = Path(args.triage) if args.triage else manual_path.parent / ".triaje-textos-ui.md"
    if args.triage and not triage_path.is_absolute():
        triage_path = root / args.triage
    discarded, reviewed, triage_problems = read_triage(triage_path)
    used_triage: set[str] = set()

    def check_all(items, is_label):
        res, seen = [], set()
        for ln, q in items:
            key = (norm(q), is_label)
            if key in seen:
                continue
            seen.add(key)
            status, reason, ev = classify(q, code, is_label)
            if status not in ("EXACT_MATCH", "TEMPLATE_MATCH") and norm(q) in reviewed:
                used_triage.add(norm(q))
                status, reason = "REVIEWED", reviewed[norm(q)] or "(no reason recorded)"
            res.append({"line": ln, "text": q.strip(), "status": status, "reason": reason, "evidence": ev})
        return res

    def exists_in_code(q: str) -> bool:
        return classify(q, code)[0] in ("EXACT_MATCH", "TEMPLATE_MATCH")

    quotes = check_all(manual_quotes(no_code, exists_in_code), False)
    labels = [] if args.no_bold else check_all(manual_bold_labels(fences.lines), True)

    # 2) CODE -> MANUAL
    seen_c, missing, n_discarded = set(), [], 0
    entries = [(ev, s) for t in code.templates for ev, s in [(t.evidence, max((norm(x[1]) for x in t.pattern if x[0] == "lit"), key=len, default=""))]]
    entries += [(ev[0], n) for n, ev in code.plain.items()]
    for ev, k in entries:
        k = norm(k)
        if k in seen_c or not looks_user_facing(k):
            continue
        seen_c.add(k)
        if k.rstrip(" .:…") in manual_n:
            continue
        if k in discarded:
            used_triage.add(k)
            n_discarded += 1
            continue
        missing.append((ev, k))
    stale = sorted(t for t in set(discarded) | set(reviewed) if t not in used_triage)

    def count(rows):
        return {s: sum(1 for r in rows if r["status"] == s) for s in STATUS_ORDER}

    cq, cl = count(quotes), count(labels)
    failing = cq["NOT_FOUND"]
    if args.strict:
        failing += cq["PARTIAL_MATCH"] + cq["NOT_VERIFIABLE"] + cl["NOT_FOUND"] + cl["PARTIAL_MATCH"]
    code_exit = reporting.EXIT_FINDINGS if failing else reporting.EXIT_OK
    rel_manual = manual_path.relative_to(root).as_posix() if paths.is_within(root, manual_path) else str(manual_path)
    skipped = walker.skipped_summary()
    limits = ["string extraction is regex-based; concatenations and texts loaded at run time are not reconstructed",
              "code -> manual candidates are heuristic"]
    if len(missing) > args.max:
        limits.append(f"code -> manual list truncated to {args.max} of {len(missing)} (use --max)")

    if args.json:
        reporting.write_json({
            "manual": rel_manual, "strict": args.strict, "sources": {"files": len(code.files), "strings": code.count},
            "skipped": skipped, "quotes": {"counts": cq, "items": quotes}, "bold_labels": {"counts": cl, "items": labels},
            "code_to_manual": {"candidates": len(seen_c), "missing": [{"evidence": e, "text": security.redact(t)} for e, t in missing[:args.max]],
                               "missing_total": len(missing), "discarded_with_reason": n_discarded},
            "triage": {"file": str(triage_path), "exists": triage_path.is_file(), "problems": triage_problems, "stale": stale},
            "limits": limits, "exit_code": code_exit}, args.json)
        return code_exit

    print(f"Manual: {rel_manual}")
    print(f"Sources scanned: {len(code.files)} files, {code.count} strings"
          + (f" · skipped: {', '.join(f'{k} {v}' for k, v in skipped.items())}" if skipped else ""))
    print(f"Mode: {'strict' if args.strict else 'default'} · triage: {triage_path.name if triage_path.is_file() else 'none'}\n")

    def show(title, rows, counts):
        print(f"== {title}: {len(rows)} — " + ", ".join(f"{s} {counts[s]}" for s in STATUS_ORDER if counts[s]))
        for r in rows:
            if r["status"] in ("EXACT_MATCH", "TEMPLATE_MATCH"):
                continue
            extra = f" — {r['reason']}" if r["reason"] else ""
            ev = f" [{r['evidence']}]" if r["evidence"] else ""
            print(f"  {r['status']:<14} line {r['line']}: \"{security.redact(r['text'])[:120]}\"{extra}{ev}")

    show("1. MANUAL -> CODE, quoted texts", quotes, cq)
    if not args.no_bold:
        print()
        show("1b. MANUAL -> CODE, **bold** interface labels", labels, cl)
    print(f"\n== 2. CODE -> MANUAL: {len(seen_c)} user-facing candidates, {len(missing)} not in the manual"
          f" ({n_discarded} discarded with a reason in the triage file) — triage each")
    by_file: dict[str, list] = {}
    for ev, s in missing[: args.max]:
        f, _, rest = ev.partition(":")
        by_file.setdefault(f.split(" [")[0], []).append((ev[len(f.split(' [')[0]):].lstrip(":"), s))
    for f, items in by_file.items():
        print(f"  {f}")
        for where, s in items:
            print(f"    {where:>8}: {security.redact(s)[:140]}")
    if len(missing) > args.max:
        print(f"  … {len(missing) - args.max} more (use --max)")
    for p in triage_problems:
        print(f"TRIAGE  {p}")
    for s in stale:
        print(f"TRIAGE  stale entry (matches nothing now): `{s[:80]}`")
    print("\nLimits: " + "; ".join(limits) + ".")
    verdict = "FAIL" if failing else "OK"
    print(f"Result: {verdict} — {cq['NOT_FOUND']} quote(s) not found, {cq['PARTIAL_MATCH']} partial, "
          f"{cl['NOT_FOUND']} bold label(s) not found, {cl['PARTIAL_MATCH']} partial"
          + ("" if args.strict else " (partial matches and bold labels block only with --strict)"))
    return code_exit


if __name__ == "__main__":
    sys.exit(reporting.run(main))
