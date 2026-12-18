"""Markdown parsing shared by the checkers: code fences, headings, anchors per viewer, sections.

Anchors are generated the way each viewer does it:
  github  - lowercase, drop punctuation (keeps letters, digits, marks, spaces, `-`, `_`), spaces → `-`;
            duplicates get -1, -2…  (GitHub, GitLab, VS Code)
  docsify - lowercase A-Z only, drop punctuation, spaces → `-`, collapse `--`, and a leading digit gets `_`
            (`2.1. Iniciar sesión` → `_21-iniciar-sesión`); duplicates get -1, -2…
  mkdocs  - Python-Markdown toc default: strip accents (NFKD → ASCII), drop non-word characters,
            lowercase, spaces/hyphens collapsed to `-`; duplicates get _1, _2…
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

FENCE_OPEN_RE = re.compile(r"^(\s*)(`{3,}|~{3,})(.*)$")
HEADING_RE = re.compile(r"^ {0,3}(#{1,6})\s+(.+?)\s*#*\s*$")
INLINE_CODE_RE = re.compile(r"(`+)(?!`)(.+?)(?<!`)\1(?!`)")
VIEWERS = ("github", "docsify", "mkdocs")


@dataclass
class Line:
    no: int
    text: str
    in_code: bool          # inside a fenced block, or the fence line itself
    fence_info: str = ""   # info string of the enclosing block ("bash", "mermaid"…)


@dataclass
class Fences:
    lines: list[Line]
    unclosed: int | None = None   # line where an unclosed block starts
    blocks: int = 0
    mermaid: int = 0


def scan_fences(text: str) -> Fences:
    """CommonMark-style fences: a block opened with N backticks (or tildes) closes only with the same character
    repeated at least N times and nothing else on the line. So ```` can wrap a block that shows ```."""
    out: list[Line] = []
    open_char, open_len, open_line, info = None, 0, None, ""
    blocks = mermaid = 0
    for i, line in enumerate(text.splitlines(), 1):
        m = FENCE_OPEN_RE.match(line)
        if open_char is None:
            if m and not (m.group(2)[0] == "`" and "`" in m.group(3)):
                open_char, open_len, open_line = m.group(2)[0], len(m.group(2)), i
                info = m.group(3).strip().split(" ")[0].lower() if m.group(3).strip() else ""
                blocks += 1
                mermaid += info == "mermaid"
                out.append(Line(i, line, True, info))
            else:
                out.append(Line(i, line, False))
        else:
            if m and m.group(2)[0] == open_char and len(m.group(2)) >= open_len and not m.group(3).strip():
                out.append(Line(i, line, True, info))
                open_char, open_line, info = None, None, ""
            else:
                out.append(Line(i, line, True, info))
    return Fences(out, open_line if open_char else None, blocks, mermaid)


def strip_inline_code(line: str) -> str:
    return INLINE_CODE_RE.sub(lambda m: " " * len(m.group(0)), line)


def inline_code_spans(line: str) -> list[str]:
    return [m.group(2).strip() for m in INLINE_CODE_RE.finditer(line)]


def heading_text(raw: str) -> str:
    """Rendered text of a heading: links → their text, inline markup and HTML tags removed."""
    t = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", raw)
    out, last = [], 0
    for m in INLINE_CODE_RE.finditer(t):      # code spans are literal: `a_b_` keeps its underscores
        out.append(_strip_emphasis(t[last:m.start()]))
        out.append(m.group(2))
        last = m.end()
    out.append(_strip_emphasis(t[last:]))
    return "".join(out).strip()


def _strip_emphasis(t: str) -> str:
    t = re.sub(r"<[^>]+>", "", t)
    return re.sub(r"\*\*|__|(?<!\w)[*_](?=\S)|(?<=\S)[*_](?!\w)", "", t)


def slug_github(text: str) -> str:
    t = heading_text(text).lower()
    t = "".join(ch for ch in t if ch.isalnum() or ch in " -_" or unicodedata.category(ch).startswith("M"))
    return t.replace(" ", "-")


def slug_docsify(text: str) -> str:
    t = re.sub(r"[A-Z]+", lambda m: m.group(0).lower(), heading_text(text).strip())
    t = re.sub(r"[\u2000-\u206F\u2E00-\u2E7F\\'!\"#$%&()*+,./:;<=>?@\[\]^`{|}~]", "", t)
    t = re.sub(r"\s", "-", t)
    t = re.sub(r"-+", "-", t)
    return re.sub(r"^(\d)", r"_\1", t)


def slug_mkdocs(text: str) -> str:
    t = unicodedata.normalize("NFKD", heading_text(text)).encode("ascii", "ignore").decode("ascii")
    t = re.sub(r"[^\w\s-]", "", t).strip().lower()
    return re.sub(r"[-\s]+", "-", t)


SLUGGERS = {"github": slug_github, "docsify": slug_docsify, "mkdocs": slug_mkdocs}
DUP_SEP = {"github": "-", "docsify": "-", "mkdocs": "_"}


@dataclass
class Section:
    level: int
    title: str
    line: int
    end_line: int                      # last line of the section (before the next heading of same/higher level)
    anchors: dict[str, str] = field(default_factory=dict)   # viewer → anchor
    body: str = ""


def sections(text: str) -> list[Section]:
    fences = scan_fences(text)
    lines = text.splitlines()
    found: list[Section] = []
    used = {v: set() for v in VIEWERS}
    for ln in fences.lines:
        if ln.in_code:
            continue
        m = HEADING_RE.match(ln.text)
        if not m:
            continue
        sec = Section(len(m.group(1)), m.group(2), ln.no, len(lines))
        for v in VIEWERS:
            base = SLUGGERS[v](m.group(2))
            slug, n = base, 0
            while slug in used[v]:
                n += 1
                slug = f"{base}{DUP_SEP[v]}{n}"
            used[v].add(slug)
            sec.anchors[v] = slug
        found.append(sec)
    for i, s in enumerate(found):
        for nxt in found[i + 1:]:
            if nxt.level <= s.level:
                s.end_line = nxt.line - 1
                break
        s.body = "\n".join(lines[s.line - 1:s.end_line])
    return found


def explicit_anchors(text: str) -> set[str]:
    return set(re.findall(r"<a\s+[^>]*?(?:name|id)=\"([^\"]+)\"", text)) | set(re.findall(r"\{#([\w\-]+)\}", text))


def anchors_by_viewer(text: str) -> dict[str, set[str]]:
    out = {v: set() for v in VIEWERS}
    for s in sections(text):
        for v, a in s.anchors.items():
            out[v].add(a.lower())
    extra = {a.lower() for a in explicit_anchors(text)}
    for v in VIEWERS:
        out[v] |= extra
    return out


def section_for_anchor(text: str, anchor: str) -> Section | None:
    a = anchor.lower()
    for s in sections(text):
        if a in {x.lower() for x in s.anchors.values()}:
            return s
    return None
