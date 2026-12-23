#!/usr/bin/env python3
"""Find, BEFORE writing, the code patterns that most often turn into false claims in the documentation. Read-only.

Usage:
    python scan_risks.py <project_root> [--sections KEYS] [--max 60]

scan_project.py maps what exists; this script points at what behaves differently than it seems, so the writers
know it before they write (references/hallazgos.md). Every finding is heuristic: open the code and confirm it.

Sections (keys for --sections, comma-separated):
  not-implemented  functions that answer 501 / NotImplemented / "not implemented" — directly or through a helper —
                   with the other files that define a function of the same name (the other implementation of the
                   same interface: what one source does and the other refuses)
  env-defaults     each environment variable with its default in the code, its value in compose files and in the
                   .env example, and whether the docs name it; DIFFERS marks a code default that is not the
                   compose value
  retry-keys       random ids (randomUUID, uuid4…) created next to an idempotency key, origin or "llave": a retry
                   creates a new key, so "a retry finds the previous operation" may be false
  name-compare     comparisons by a name field (nombre, name, responsable, trabajador…): renaming breaks them
  destructive      deletes, truncates, upserts that overwrite (insertOnConflictUpdate, ON CONFLICT … DO UPDATE)
                   and replace-all inside restore, import, backup, sync or purge code: what is lost or overwritten
                   may be more than the docs say

Function names are recognized in JS/TS, Python, Rust, Go, Kotlin and typed methods (Java, C#, Dart); generated
code (`*.g.dart`, `generated/`…) is skipped.

Safety: the same walker as the other scripts (no symlinks, .gitignore respected, sensitive files never read; the
.env example is read, and every value printed goes through secret redaction). Test files and docs are skipped as
sources. Exit codes: 0 report written · 2 invalid root or internal error. Standard library only.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import paths, reporting, security  # noqa: E402
from scanners.base import is_test_path  # noqa: E402

SECTIONS = {
    "not-implemented": "Not implemented in one source (501 / NotImplemented) — compare with the other implementations",
    "env-defaults": "Environment variables: default in code vs compose vs .env example vs docs",
    "retry-keys": "Random ids next to an idempotency key — a retry may create a new operation",
    "name-compare": "Comparisons by name — a rename may break them",
    "destructive": "Deletes, upserts and replace-all in restore / import / backup / sync / purge code",
}
CODE_EXTS = {".py", ".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".java", ".kt", ".cs", ".go", ".rs", ".php", ".rb",
             ".swift", ".dart", ".vue", ".svelte", ".scala"}
NOT_IMPL_RE = re.compile(r"\b501\b|NotImplemented|(?-i:NOT_IMPLEMENTED)|UnsupportedOperation|UnimplementedError|"
                         r"UnsupportedError|\bunimplemented!|\btodo!\(|\bTODO\(\s*\"|"
                         r"not\s+implemented|no\s+implementad[oa]|not\s+supported\s+(?:with|in|by)", re.I)
FUNC_RES = [
    re.compile(r"^\s*(?:export\s+)?(?:async\s+)?function\s*\*?\s*([A-Za-z_$][\w$]*)"),
    re.compile(r"^\s*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:\([^)]*\)|[\w$]+)\s*(?::[^=]+)?=>"),
    re.compile(r"^\s*(?:async\s+)?([A-Za-z_$][\w$]*)\s*:\s*(?:async\s*)?(?:\([^)]*\)|[\w$]+)\s*(?::[^=]+)?=>"),
    re.compile(r"^\s*(?:public\s+|private\s+|protected\s+|static\s+|override\s+|async\s+)*([A-Za-z_$][\w$]*)\s*\([^()]*\)\s*(?::\s*[^{=]+)?\{\s*$"),
    re.compile(r"^\s*(?:async\s+)?def\s+([A-Za-z_]\w*)"),
    re.compile(r"^\s*(?:pub\s+)?(?:async\s+)?fn\s+([A-Za-z_]\w*)"),
    re.compile(r"^\s*func\s+(?:\([^)]*\)\s*)?([A-Za-z_]\w*)"),
    # Kotlin: `override suspend fun rename(`, `fun Book.title(`
    re.compile(r"^\s*(?:(?:public|private|protected|internal|override|open|suspend|inline|operator|abstract)\s+)*"
               r"fun\s+(?:<[^>]*>\s*)?(?:[\w.]+\.)?([A-Za-z_]\w*)\s*\("),
    # typed methods (Java, C#, Dart): `public ResponseEntity<Void> rename(String id) {`, `Future<void> load() async {`;
    # a statement ending in `;` is a call, not a definition
    re.compile(r"^\s*(?:(?:public|private|protected|internal|static|final|override|abstract|virtual|sealed|"
               r"synchronized|async|external|factory)\s+)*(?!(?:return|new|await|throw|else|case|yield|raise|assert|del|import|from|not|lambda|elif|except|print)\b)"
               r"[A-Za-z_$][\w$.]*(?:<[^()]*>)?(?:\[\])?\??\s+([A-Za-z_$][\w$]*)\s*\((?!.*;\s*$)"),
]
KEYWORDS = {"if", "for", "while", "switch", "catch", "return", "function", "else", "do", "try", "with", "constructor",
            "when", "synchronized", "using", "lock", "foreach", "new", "await", "throw", "case", "yield", "super",
            "this", "sizeof", "typeof", "assert", "elif", "except", "match", "loop", "select"}
GENERATED_RE = re.compile(r"\.(g|freezed|gr|pb|pbgrpc|mocks|config)\.dart$|\.(generated|gen|g)\.\w+$|"
                          r"(^|/)(generated|gen|__generated__)/")
ENV_CODE_RES = [
    re.compile(r"process\.env\.([A-Z][A-Z0-9_]+)(?:\s*,\s*\d+)?\)?\s*(?:\?\?|\|\|)\s*(['\"`][^'\"`]*['\"`]|[\w.\-]+)"),
    re.compile(r"process\.env\[['\"]([A-Z][A-Z0-9_]+)['\"]\](?:\s*,\s*\d+)?\)?\s*(?:\?\?|\|\|)\s*(['\"`][^'\"`]*['\"`]|[\w.\-]+)"),
    re.compile(r"(?:os\.environ\.get|os\.getenv|getenv|env::var_or|Environment\.GetEnvironmentVariable)\(\s*['\"]([A-Z][A-Z0-9_]+)['\"]\s*,\s*(['\"][^'\"]*['\"]|[\w.\-]+)"),
    re.compile(r"\b\w+\(\s*['\"]([A-Z][A-Z0-9]*_[A-Z0-9_]+)['\"]\s*,\s*(['\"`][^'\"`]*['\"`]|-?[\d.]+|true|false)\s*\)"),
]
ENV_USE_RE = re.compile(r"process\.env\.([A-Z][A-Z0-9_]+)|process\.env\[['\"]([A-Z][A-Z0-9_]+)['\"]\]|"
                        r"(?:os\.environ(?:\.get)?|os\.getenv|getenv)\(?\[?\s*['\"]([A-Z][A-Z0-9_]+)['\"]")
COMPOSE_RE = re.compile(r"^\s*-?\s*([A-Z][A-Z0-9_]+)\s*[:=]\s*(.*?)\s*$")
INTERP_RE = re.compile(r"\$\{([A-Z][A-Z0-9_]+)(?::?-([^}]*))?\}")
EXAMPLE_RE = re.compile(r"^\s*(?:export\s+)?([A-Z][A-Z0-9_]+)\s*=\s*(.*?)\s*$")
RANDOM_RE = re.compile(r"randomUUID|uuid4|uuidv4|\buuid\(\)|Guid\.NewGuid|nanoid\(|ulid\(", re.I)
KEY_RE = re.compile(r"origin|idempot|llave|clave_op|operation_?key|request_?id|dedup", re.I)
NAME_CMP_RE = re.compile(r"(?<![\w$])(?!(?:e|err|error|ex)\.)[\w$]+\.(nombre|name|full_?name|responsable|trabajador|persona)\b"
                         r"\s*(?:===?|!==?)(?!=)\s*(?![\s'\"`])|"
                         r"(?<!['\"`])\s(?:===?|!==?)(?!=)\s*(?!(?:e|err|error|ex)\.)[\w$]+\.(nombre|name|full_?name|responsable|trabajador|persona)\b", re.I)
DESTRUCTIVE_PATH_RE = re.compile(r"restor|import|respaldo|backup|sync|purg|migrat|reemplaz|replace|merge|fusion|"
                                 r"transfer|wipe", re.I)
DESTRUCTIVE_RE = re.compile(r"DELETE\s+FROM|TRUNCATE|\.delete\w*\(|(?<![\w.$])delete\(\s*\w|\.destroy\(|\bdrop\b|"
                            r"insertOnConflictUpdate|insertOrReplace|InsertMode\.(?:replace|insertOrReplace)|"
                            r"INSERT\s+OR\s+REPLACE|REPLACE\s+INTO|ON\s+CONFLICT[^;]*DO\s+UPDATE|\bupsert\w*\(|"
                            r"reemplaz\w*|replaceAll|borrar\w*|\.clear\(\)|rmtree|unlink", re.I)


PATTERN_DEF_RE = re.compile(r"\bre\.compile\(|\bnew\s+RegExp\(|\bRegExp\(|Pattern\.compile\(|\bRegex\(|"
                            r"regexp\.(?:Must)?Compile\(")
DOC_OPEN_RE = re.compile(r"""^\s*[rRbBuUfF]{0,2}("{3}|'{3})""")


def code_only(lines: list[str], sql: bool = False) -> list[str]:
    """The lines with comments, docstrings and regular-expression definitions blanked, numbering kept: a comment
    that says "returns 501", an example in a docstring or the pattern a linter searches for is not behavior."""
    out, doc, block, pattern = [], None, False, False
    for line in lines:
        s = line.strip()
        if pattern and re.match(r"""[rRbBuUfF]{0,2}["']""", s):   # next string of a multi-line pattern
            out.append("")
            continue
        pattern = False
        if doc:                                             # inside a docstring or bare triple-quoted string
            out.append("")
            if doc in line:
                doc = None
            continue
        if block:                                           # inside /* … */
            out.append("")
            block = "*/" not in line
            continue
        m = DOC_OPEN_RE.match(line)
        if m:
            q = m.group(1)
            if line.count(q) < 2:
                doc = q
            out.append("")
            continue
        if s.startswith("/*"):
            block = "*/" not in s[2:]
            out.append("")
            continue
        if (s.startswith(("#", "//", "*", "<!--")) and not s.startswith("#!") or sql and s.startswith("--")
                or PATTERN_DEF_RE.search(line)):
            pattern = bool(PATTERN_DEF_RE.search(line))
            out.append("")
            continue
        out.append(line)
    return out


def is_code(rel: str) -> bool:
    return (Path(rel).suffix.lower() in CODE_EXTS and not is_test_path(rel) and not rel.startswith("docs/")
            and not GENERATED_RE.search(rel))


# an anonymous route handler: `router.get("/pdf", auth, (req, res) => {` is named `GET /pdf`
ROUTE_DEF_RE = re.compile(r"""^\s*[\w$.]+\.(get|post|put|patch|delete|all)\(\s*['"`]([^'"`]+)['"`]""", re.I)


def enclosing_function(lines: list[str], i: int) -> str | None:
    for j in range(i, max(-1, i - 40), -1):
        m = ROUTE_DEF_RE.match(lines[j])
        if m:
            return f"{m.group(1).upper()} {m.group(2)}"
        for rx in FUNC_RES:
            m = rx.match(lines[j])
            if m and m.group(1) not in KEYWORDS:
                return m.group(1)
    return None


def definitions(sources: dict[str, list[str]]) -> dict[str, list[str]]:
    defs: dict[str, list[str]] = defaultdict(list)
    for rel, lines in sources.items():
        for n, line in enumerate(lines, 1):
            for rx in FUNC_RES:
                m = rx.match(line)
                if m and m.group(1) not in KEYWORDS:
                    defs[m.group(1)].append(f"{rel}:{n}")
                    break
    return defs


def not_implemented(sources: dict[str, list[str]], cap: int) -> list[str]:
    hits: dict[tuple[str, str], str] = {}
    helpers: dict[str, str] = {}
    for rel, lines in sources.items():
        for i, line in enumerate(lines):
            if NOT_IMPL_RE.search(line):
                fn = enclosing_function(lines, i)
                if fn:
                    hits.setdefault((rel, fn), f"{rel}:{i + 1}")
                    helpers.setdefault(fn, f"{rel}:{i + 1}")
    # one level of helpers: `remoteOnly('…')` that throws 501 makes every caller "not implemented" too
    if helpers:
        call_re = re.compile(r"\b(" + "|".join(map(re.escape, helpers)) + r")\s*\(")
        for rel, lines in sources.items():
            for i, line in enumerate(lines):
                m = call_re.search(line)
                if not m:
                    continue
                fn = enclosing_function(lines, i)
                if fn and fn != m.group(1):
                    hits.setdefault((rel, fn), f"{rel}:{i + 1} (via `{m.group(1)}`)")
    defs = definitions(sources)
    out = []
    for (rel, fn), loc in sorted(hits.items()):
        others = [d for d in defs.get(fn, []) if not d.startswith(rel + ":")]
        tail = f" · other implementations: {', '.join(others[:4])}" if others else ""
        out.append(f"- `{fn}` — {loc}{tail}")
    return out[:cap] + ([f"- … {len(out) - cap} more (raise --max)"] if len(out) > cap else [])


ALIAS_RE = re.compile(r"(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*process\.env\b")


def alias_res(alias: str) -> list[re.Pattern]:
    """`const env = process.env` then `env.PORT) || 8080`, `env.X ?? 'd'` and `env.X === '1'` (off unless '1')."""
    a = re.escape(alias)
    return [re.compile(a + r"\.([A-Z][A-Z0-9_]+)\)?\s*(?:\?\?|\|\|)\s*(['\"`][^'\"`]*['\"`]|[\w.\-]+)"),
            re.compile(a + r"\.([A-Z][A-Z0-9_]+)\s*(===?\s*['\"][^'\"]*['\"])")]


def env_defaults(walker: paths.Walker, files: list[str], sources: dict[str, list[str]], cap: int) -> list[str]:
    code: dict[str, set[str]] = defaultdict(set)
    used: set[str] = set()
    for rel, lines in sources.items():
        aliases = [m.group(1) for line in lines for m in ALIAS_RE.finditer(line)]
        extra = [rx for al in aliases for rx in alias_res(al)]
        use_extra = [re.compile(re.escape(al) + r"\.([A-Z][A-Z0-9_]+)") for al in aliases]
        for n, line in enumerate(lines, 1):
            for rx in use_extra:
                used.update(m.group(1) for m in rx.finditer(line))
            for rx in extra:
                for m in rx.finditer(line):
                    val = m.group(2).strip()
                    code[m.group(1)].add(f"{'only when ' + val if val.startswith('=') else security.redact(val)} ({rel}:{n})")
            for m in ENV_USE_RE.finditer(line):
                used.add(next(g for g in m.groups() if g))
            for rx in ENV_CODE_RES:
                for m in rx.finditer(line):
                    used.add(m.group(1))
                    code[m.group(1)].add(f"{security.redact(m.group(2).strip())} ({rel}:{n})")
    compose: dict[str, set[str]] = defaultdict(set)
    example: dict[str, str] = {}
    docs: dict[str, set[str]] = defaultdict(set)
    for rel in files:
        name = rel.rsplit("/", 1)[-1].lower()
        if re.match(r"(docker-)?compose[\w.\-]*\.ya?ml$", name):
            for line in (walker.read(rel) or "").splitlines():
                for m in INTERP_RE.finditer(line):
                    compose[m.group(1)].add((security.redact(m.group(2)) or "(empty)") if m.group(2) is not None
                                            else "(required, no default)")
                m = COMPOSE_RE.match(line)
                if m and not line.strip().startswith("#") and "${" not in m.group(2):
                    compose[m.group(1)].add(security.redact(m.group(2).strip().strip("'\"")))
        elif security.is_example(name) and name.startswith(".env"):
            for line in (walker.read(rel) or "").splitlines():
                m = EXAMPLE_RE.match(line)
                if m:
                    example[m.group(1)] = security.redact(m.group(2))
        elif rel.endswith(".md"):
            text = walker.read(rel) or ""
            for var in used:
                if var in text:
                    docs[var].add(rel)
    names = sorted(used | set(code))
    out = ["| Variable | Default in code | compose | .env example | Docs | |", "|---|---|---|---|---|---|"]
    for var in names[:cap]:
        c = "; ".join(sorted(code.get(var, []))) or "—"
        cv = "; ".join(sorted(compose.get(var, []))) or "—"
        ex = example.get(var, "—")
        dv = ", ".join(sorted(docs.get(var, []))[:3]) or "**not in docs**"
        flags = []
        code_vals = {v.split(" (")[0].strip("'\"`") for v in code.get(var, [])}
        comp_vals = {v.split(" (")[0] for v in compose.get(var, [])} - {"(required, no default)"}
        if code_vals and comp_vals and not code_vals & comp_vals and not any("${" in v for v in comp_vals):
            flags.append("DIFFERS")
        if var not in example:
            flags.append("not in example")
        out.append(f"| `{var}` | {c} | {cv} | {ex} | {dv} | {' · '.join(flags)} |")
    if len(names) > cap:
        out.append(f"\n… {len(names) - cap} more (raise --max)")
    return out


def near(sources: dict[str, list[str]], rx: re.Pattern, ctx_rx: re.Pattern | None, cap: int, window: int = 8,
         path_rx: re.Pattern | None = None) -> list[str]:
    out = []
    for rel, lines in sources.items():
        for i, line in enumerate(lines):
            if not rx.search(line):
                continue
            if path_rx and not path_rx.search(rel) and not path_rx.search(enclosing_function(lines, i) or ""):
                continue
            if ctx_rx and not any(ctx_rx.search(x) for x in lines[max(0, i - window):i + window + 1]):
                continue
            fn = enclosing_function(lines, i)
            out.append(f"- {rel}:{i + 1}{f' in `{fn}`' if fn else ''} — `{security.redact(line.strip())[:110]}`")
    return out[:cap] + ([f"- … {len(out) - cap} more (raise --max)"] if len(out) > cap else [])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--sections", help="comma-separated: " + ",".join(SECTIONS))
    ap.add_argument("--max", type=int, default=60, help="cap per section (default 60)")
    args = ap.parse_args()
    keys = list(SECTIONS)
    if args.sections:
        keys = [k.strip() for k in args.sections.split(",") if k.strip()]
        bad = [k for k in keys if k not in SECTIONS]
        if bad:
            raise reporting.UsageError(f"unknown section: {', '.join(bad)} (valid: {', '.join(SECTIONS)})")
    root = reporting.resolve_root(args.root)
    walker = paths.Walker(root)
    files = list(walker.files())
    sources = {rel: code_only((walker.read(rel) or "").splitlines(), rel.lower().endswith(".sql"))
               for rel in files if is_code(rel)}
    print(f"# Risk scan — {root.name}\n")
    print("Heuristic: each line is a place to open and confirm before writing, not a fact. "
          "Use it to build \"## Hallazgos\" (references/hallazgos.md).\n")
    for key in keys:
        if key == "not-implemented":
            body = not_implemented(sources, args.max)
        elif key == "env-defaults":
            body = env_defaults(walker, files, sources, args.max)
        elif key == "retry-keys":
            body = near(sources, RANDOM_RE, KEY_RE, args.max)
        elif key == "name-compare":
            body = near(sources, NAME_CMP_RE, None, args.max)
        else:
            body = near(sources, DESTRUCTIVE_RE, None, args.max, path_rx=DESTRUCTIVE_PATH_RE)
        print(f"## {SECTIONS[key]} [{key}]\n")
        print("\n".join(body) if body and body != ["| Variable | Default in code | compose | .env example | Docs | |",
                                                   "|---|---|---|---|---|---|"] else "(none found)")
        print()
    return reporting.EXIT_OK


if __name__ == "__main__":
    sys.exit(reporting.run(main))
