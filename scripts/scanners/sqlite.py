"""SQLite: declared schema in .sql files (tables, columns, constraints, indexes, triggers, PRAGMA user_version)
and database files (listed by name only: they may hold real data and are never read).
What is reported is the DECLARED schema, not the state of a live database."""
from __future__ import annotations

import re

from common import security

from .base import is_test_path, Context, Finding, lineno

NAME = "sqlite"
CREATE_TABLE_RE = re.compile(r"CREATE\s+(?:TEMP(?:ORARY)?\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[`\"\[]?([\w.]+)[`\"\]]?\s*\(", re.I)
INDEX_RE = re.compile(r"CREATE\s+(UNIQUE\s+)?INDEX\s+(?:IF\s+NOT\s+EXISTS\s+)?[`\"\[]?(\w+)[`\"\]]?\s+ON\s+[`\"\[]?(\w+)[`\"\]]?\s*\(([^)]*)\)", re.I)
TRIGGER_RE = re.compile(r"CREATE\s+(?:TEMP\s+)?TRIGGER\s+(?:IF\s+NOT\s+EXISTS\s+)?[`\"\[]?(\w+)", re.I)
VERSION_RE = re.compile(r"PRAGMA\s+user_version\s*=\s*(\d+)", re.I)
CONSTRAINT_WORDS = re.compile(r"\b(PRIMARY\s+KEY|FOREIGN\s+KEY|REFERENCES|UNIQUE|CHECK|NOT\s+NULL|DEFAULT|AUTOINCREMENT)\b", re.I)
SQLITE_DEPS = ("sqflite", "sqlite3", "drift", "rusqlite", "better-sqlite3", "expo-sqlite", "sqlite-jdbc", "react-native-sqlite-storage")


def applies(ctx: Context) -> bool:
    if any(security.is_data_file(f.rsplit("/", 1)[-1]) and re.search(r"\.(db|sqlite3?|db3)$", f) for f in ctx.files):
        return True
    for m in ctx.by_name("pubspec.yaml", "package.json", "Cargo.toml", "pom.xml", "build.gradle", "requirements.txt", "pyproject.toml"):
        if any(d in ctx.read(m) for d in SQLITE_DEPS):
            return True
    return any("sqlite" in f.lower() for f in ctx.by_ext(".sql"))


def _split_columns(body: str) -> list[str]:
    parts, depth, cur = [], 0, ""
    for ch in body:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        parts.append(cur.strip())
    return parts


def scan(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    for f in ctx.files:
        name = f.rsplit("/", 1)[-1]
        if security.is_data_file(name) and re.search(r"\.(db|sqlite3?|db3)$", name, re.I):
            out.append(Finding("other", f"database file {name}", f, status="confirmed", module=ctx.module_of(f),
                               notes="data file: NOT read (may hold real data); do not copy it into docs", scanner=NAME))
    for rel in ctx.by_ext(".sql"):
        if is_test_path(rel):
            continue    # fixture SQL (tables a test creates to try a migration) is not the data model
        text = ctx.read(rel)
        if not text:
            continue
        mod = ctx.module_of(rel)
        clean = re.sub(r"--[^\n]*", "", text)
        for m in CREATE_TABLE_RE.finditer(clean):
            depth, i = 1, m.end()
            while i < len(clean) and depth:
                depth += {"(": 1, ")": -1}.get(clean[i], 0)
                i += 1
            cols, constraints = [], []
            for part in _split_columns(clean[m.end():i - 1]):
                first = part.split()[0].strip("`\"[]") if part.split() else ""
                if re.match(r"(?i)(PRIMARY|FOREIGN|UNIQUE|CHECK|CONSTRAINT)$", first):
                    constraints.append(" ".join(part.split())[:80])
                elif first:
                    words = part.split()
                    typ = words[1] if len(words) > 1 and not CONSTRAINT_WORDS.match(words[1]) else ""
                    flags = sorted({w.upper().replace("  ", " ") for w in CONSTRAINT_WORDS.findall(part)})
                    cols.append(f"{first} {typ}".strip() + (f" [{', '.join(flags)}]" if flags else ""))
            out.append(Finding("model", m.group(1), rel, lineno(clean, m.start()), "confirmed", mod,
                               f"SQL table ({len(cols)} columns): " + "; ".join(cols[:40]) + (f" · constraints: {' | '.join(constraints[:10])}" if constraints else ""),
                               NAME))
        for m in INDEX_RE.finditer(clean):
            out.append(Finding("other", f"{'unique ' if m.group(1) else ''}index {m.group(2)} on {m.group(3)}({' '.join(m.group(4).split())})",
                               rel, lineno(clean, m.start()), "confirmed", mod, "", NAME))
        for m in TRIGGER_RE.finditer(clean):
            out.append(Finding("other", f"trigger {m.group(1)}", rel, lineno(clean, m.start()), "confirmed", mod, "", NAME))
        for m in VERSION_RE.finditer(clean):
            out.append(Finding("migration", f"user_version {m.group(1)}", rel, lineno(clean, m.start()), "confirmed", mod, "PRAGMA user_version", NAME))
    return out
