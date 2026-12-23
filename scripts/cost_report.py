#!/usr/bin/env python3
"""Where a documentation run spent its tokens and calls, from Claude Code transcripts. Read-only.

Usage:
    python cost_report.py <session.jsonl> [<session.jsonl> ...] [--json [PATH]] [--rates RATES.json]
                          [--deliverables N] [--include-inherited] [--top 10]
    python cost_report.py --latest <project root> [--deliverables N]    (the run in progress, from its own session)
    python cost_report.py --compare <baseline.json> <candidate.json>     (two reports saved with --json)

The session transcript is ~/.claude/projects/<project>/<session-id>.jsonl; its subagents are in
<session-id>/subagents/agent-*.jsonl, with agent-*.meta.json holding the task description.

What is counted, and how
  calls        one per assistant message id. Streaming writes one message as several entries with the same id and
               the same usage: they count once, keeping the entry with the final (largest) output. Entries with
               model "<synthetic>" are not API calls. A message id or a subagent already counted (several sessions
               passed together, a branch that shares subagents with its origin) is never counted twice.
  inherited    a branched or forked session copies messages of its origin (entries with "forkedFrom"): they were
               paid by the origin session and are skipped, unless --include-inherited.
  tokens       input (not cached), cache creation, cache read and output, always apart. "new input" = input + cache
               creation. Cache reads are cheaper than new tokens and are never added to them.
  context      input + cache creation + cache read of one call: the size of what the model read. Median, p95, max.
  tools        tool calls by name and agent; the size of their results (characters); files and ranges read with the
               Read tool, the ones read again by the same agent, the ones read by several agents. Shell reads
               (cat, sed, Get-Content) are counted as shell calls, not as file reads. Bulk results: tool results over
               15 000 characters (a whole file or several dumped at once), by agent: the main source of new input
               and of large contexts.
  reports      characters the main session received from its subagents (Agent/Task results, task notifications).

Phase and document of each call
  explicit     the subagent's description carries a tag "[pd:<phase>]" or "[pd:<phase>:<doc>]", e.g.
               "[pd:write:manual] Manual de usuario" (phases: explore, write, review, correct, integrate, coordinate)
  heuristic    words of the description (Redact/Write…, Revis/Review/Audit…, Correg/Fix…, Integr…, Explor/Analiz…;
               a document name alone means writing); a writer resumed with a message about a reviewer or corrections
               moves to correction; in the main session, by the tools of each call: edits to docs/*.md are writing,
               or correction after a reviewer was launched; edits to indexes are integration; launching agents is
               coordination; reading before the first agent is exploration
  unknown      nothing matched. Heuristics are not causal attribution: the report gives each source's share.

Primary metric: consumption per comparable deliverable (documents in docs/ that were written or edited with an
edit tool or by a shell command that writes them: a redirect, tee, sed -i, Set-Content or a script that opens the
file for writing; or --deliverables N), with calls and, with --rates, a weighted cost. The correction share is a secondary metric.
--rates: JSON {"<model>" or "*": {"input": $, "cache_write": $, "cache_read": $, "output": $}} per million tokens.
No subscription quota is inferred from tokens.
--compare prints, per indicator, the reduction of the candidate against the baseline and the design target
(references/benchmark.md). Targets are goals, not measured savings.
Exit codes: 0 report written · 2 missing file or internal error. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import reporting, security  # noqa: E402

PHASES = ("exploration", "writing", "coordination", "review", "correction", "integration", "unknown")
TAG = re.compile(r"\[pd:(?P<phase>[a-z]+)(?::(?P<doc>[\w.+-]+))?\]", re.I)
TAG_PHASE = {"explore": "exploration", "exploration": "exploration", "write": "writing", "writing": "writing",
             "review": "review", "correct": "correction", "correction": "correction", "fix": "correction",
             "integrate": "integration", "integration": "integration", "coordinate": "coordination",
             "coordination": "coordination"}
WRITE_PREFIX = re.compile(r"^(redact|write|escrib|arma|draft|crea|create|document)", re.I)
PREFIX = [("review", re.compile(r"^(revis|review|audit|verific|compar|check)", re.I)),
          ("correction", re.compile(r"^(correg|corrig|aplic|fix|apply|arregl|convert)", re.I)),
          ("integration", re.compile(r"^(integr|merge|une|unir)", re.I)),
          ("exploration", re.compile(r"^(explor|investig|analiz|analy|scan|escane|map|inventar|research|fetch|busc|"
                                     r"search|find|lee|read)", re.I))]
ANYWHERE = [("review", re.compile(r"\b(reviews?|reviewer|revisi[oó]n|revisor|audit\w*)\b", re.I)),
            ("correction", re.compile(r"\b(correcci[oó]n(es)?|corrections?|fix(es)?)\b", re.I))]
RESUME_FIX = re.compile(r"revisor|correcci|reviewer|corrections?\b|\bfix(es)?\b", re.I)
DOCS = [("manual", r"manual|user guide|gu[ií]a de uso"), ("srs", r"requisit|\bsrs\b|requirement"),
        ("architecture", r"arquitect|architect"), ("integrations", r"integraci[oó]n|integrations?\b"),
        ("data", r"datos|\bdata\b|diccionario|dictionary"), ("api", r"\bapi\b"),
        ("development", r"desarrollo|development|\bdev\b"), ("contributing", r"contribu"),
        ("deployment", r"despliegue|deploy"), ("release", r"publicaci[oó]n|release"),
        ("operations", r"operaci[oó]n|operations?\b"), ("backups", r"respaldo|backup"),
        ("troubleshooting", r"problemas|troubleshoot"), ("testing", r"pruebas|\btests?\b|testing"),
        ("permissions", r"permis|\broles\b"), ("security", r"seguridad|security"),
        ("privacy", r"privacidad|privacy"), ("readme", r"readme|portal|portada")]
DOCS = [(d, re.compile(rx, re.I)) for d, rx in DOCS]
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
SHELL_TOOLS = {"Bash", "PowerShell"}
DOC_PATH = re.compile(r"""(?:^|[\s"'=(:])((?:[\w.\-]+[\\/])*docs[\\/](?:[\w.\-]+[\\/])*[\w.\-]+\.md)\b""", re.I)
REDIRECT = re.compile(r"""(?:>>?|\btee(?:\s+-a)?|Set-Content|Out-File|Add-Content)\s+(?:-\w+\s+)*["']?([^\s"';|&]+)""")
SCRIPT_WRITE = re.compile(r"""\bsed\s+(?:-\w+\s+)*-i|\.write_text\(|\.write\(|open\([^)]*["'][wa]""")
BULK_CHARS = 15000
VENDORED = {"node_modules", "vendor", ".git", "site-packages", ".dart_tool", "build", "dist"}
AGENT_TOOLS = {"Agent", "Task"}
READ_TOOLS = {"Read", "Grep", "Glob", "Bash", "PowerShell", "LS"}
INDEX_FILES = {"readme.md", "_sidebar.md", "index.md", "mkdocs.yml"}
HARNESS = ("<system-reminder>", "This session is being continued", "<local-command", "<command-name>")


def stage_of(description: str) -> tuple[str, str]:
    """(phase, source) of a subagent from its description."""
    d = description.strip()
    m = TAG.search(d)
    if m and m.group("phase").lower() in TAG_PHASE:
        return TAG_PHASE[m.group("phase").lower()], "explicit"
    if WRITE_PREFIX.search(d):
        return "writing", "heuristic"
    for stage, rx in PREFIX + ANYWHERE:
        if rx.search(d):
            return stage, "heuristic"
    if doc_of(d)[0] != "unknown":
        return "writing", "heuristic"   # "Manual de usuario": a writer named after its document
    return "unknown", "none"


def doc_of(text: str) -> tuple[str, str]:
    m = TAG.search(text)
    if m and m.group("doc"):
        return m.group("doc").lower(), "explicit"
    found = [d for d, rx in DOCS if rx.search(TAG.sub("", text))]
    return ("+".join(sorted(set(found))), "heuristic") if found else ("unknown", "none")


def file_of(tool: dict) -> str:
    inp = tool.get("input") or {}
    return str(inp.get("file_path") or inp.get("notebook_path") or inp.get("path") or "")


def doc_kind(path: str) -> str | None:
    """'doc' for a Markdown document in a docs/ folder, 'index' for its indexes, None otherwise."""
    parts = re.split(r"[\\/]+", path.lower())
    if "docs" not in parts[:-1] or not parts[-1].endswith((".md", ".yml")) or parts[-1].startswith(".") \
            or VENDORED & set(parts):
        return None                                 # working files (.inventario-*.md) and third-party docs are not
    return "index" if parts[-1] in INDEX_FILES else "doc"


def shell_writes(command: str) -> list[str]:
    """Documents in docs/ that a shell command writes: redirect or tee targets, and the docs/*.md files named in a
    command that edits in place (sed -i) or runs a script that writes. A heuristic: a script that builds its target
    path from variables is not seen (pass --deliverables)."""
    found = [m.group(1) for m in REDIRECT.finditer(command) if DOC_PATH.search(" " + m.group(1))]
    if SCRIPT_WRITE.search(command):
        found += [m.group(1) for m in DOC_PATH.finditer(command)]
    return list(dict.fromkeys(found))


def doc_edits(tool: dict) -> list[tuple[str, str]]:
    """(kind, path) of the documents a tool call writes."""
    if tool.get("name") in EDIT_TOOLS:
        paths = [file_of(tool)]
    elif tool.get("name") in SHELL_TOOLS:
        paths = shell_writes(str((tool.get("input") or {}).get("command", "")))
    else:
        return []
    return [(k, p) for p in paths if (k := doc_kind(p))]


def text_of(content) -> str:
    if isinstance(content, str):
        return content
    out = []
    for x in content or []:
        if isinstance(x, dict):
            if x.get("type") == "text":
                out.append(x.get("text", ""))
            elif x.get("type") == "tool_result":
                out.append(text_of(x.get("content")))
    return "".join(out)


def pct(values: list[int], q: float) -> int:
    """Nearest-rank percentile."""
    if not values:
        return 0
    s = sorted(values)
    k = -(-int(q * 100) * len(s) // 100)   # ceil(q * n)
    return s[min(len(s), max(1, k)) - 1]


def tokens() -> dict:
    return {"input": 0, "cache_creation": 0, "cache_read": 0, "output": 0, "calls": 0, "tool_calls": 0}


def add(t: dict, call: dict) -> None:
    for k in ("input", "cache_creation", "cache_read", "output"):
        t[k] += call[k]
    t["calls"] += 1
    t["tool_calls"] += len(call["tools"])


class Run:
    def __init__(self, include_inherited: bool) -> None:
        self.include_inherited = include_inherited
        self.seen_msgs: set[str] = set()
        self.seen_agents: set[str] = set()
        self.calls: list[dict] = []
        self.agents: list[dict] = []
        self.results: list[dict] = []          # {agent, tool, chars, file}
        self.reads: list[dict] = []            # {agent, file, range}
        self.cov = Counter()
        self.reports_chars = 0

    # ------------------------------------------------------------------ one transcript
    def transcript(self, path: Path, agent: dict, main: bool) -> None:
        msgs: dict[str, dict] = {}
        order: list = []
        for line in path.open(encoding="utf-8", errors="ignore"):
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                self.cov["bad_lines"] += 1
                continue
            m = e.get("message") or {}
            if e.get("type") == "assistant" and m.get("usage") is not None:
                if main and e.get("isSidechain"):
                    continue
                if e.get("forkedFrom") and not self.include_inherited:
                    self.cov["inherited_entries"] += 1
                    continue
                if m.get("model") == "<synthetic>":
                    self.cov["synthetic_entries"] += 1
                    continue
                mid = m.get("id") or e.get("requestId") or e.get("uuid") or f"{path.name}:{len(order)}"
                tools = [c for c in m.get("content") or [] if isinstance(c, dict) and c.get("type") == "tool_use"]
                if mid in msgs:
                    self.cov["streaming_repeats"] += 1
                    cur = msgs[mid]
                    known = {t.get("id") for t in cur["tools"]}
                    cur["tools"] += [t for t in tools if t.get("id") not in known]
                    if (m["usage"].get("output_tokens") or 0) >= (cur["usage"].get("output_tokens") or 0):
                        cur["usage"] = m["usage"]
                    continue
                msgs[mid] = {"kind": "a", "id": mid, "usage": m["usage"], "tools": tools, "model": m.get("model", "?")}
                order.append(msgs[mid])
            elif e.get("type") == "user":
                if e.get("forkedFrom") and not self.include_inherited:
                    continue
                if e.get("isCompactSummary"):
                    self.cov["compactions"] += 1
                order.append({"kind": "u", "content": m.get("content"), "compact": bool(e.get("isCompactSummary"))})
        self.walk(order, agent, main)

    def walk(self, order: list, agent: dict, main: bool) -> None:
        stage, src = agent["phase"], agent["phase_source"]
        answered = reviewed = launched = False
        tool_index: dict[str, dict] = {}
        for item in order:
            if item["kind"] == "u":
                c = item["content"]
                results = [x for x in c if isinstance(x, dict) and x.get("type") == "tool_result"] \
                    if isinstance(c, list) else []
                for x in results:
                    t = tool_index.get(x.get("tool_use_id"), {})
                    chars = len(text_of(x.get("content")))
                    self.results.append({"agent": agent["key"], "tool": t.get("name", "?"), "chars": chars,
                                         "file": file_of(t)})
                    if main and t.get("name") in AGENT_TOOLS:
                        self.reports_chars += chars
                if results:
                    continue
                text = text_of(c).lstrip()
                if main and text.startswith("<task-notification>"):
                    self.reports_chars += len(text)
                if not answered or item["compact"] or not text or text.startswith(HARNESS):
                    continue                    # the first prompt is the brief; summaries and notes are not resumes
                if not main and not text.startswith("<task-notification>"):
                    agent["resumes"] += 1
                    if stage == "writing" and RESUME_FIX.search(text[:600]):
                        stage, src = "correction", "heuristic"
                continue
            if item["id"] in self.seen_msgs:
                self.cov["duplicate_calls"] += 1
                continue
            self.seen_msgs.add(item["id"])
            answered = True
            for t in item["tools"]:
                tool_index[t.get("id")] = t
                if t.get("name") == "Read":
                    inp = t.get("input") or {}
                    self.reads.append({"agent": agent["key"], "file": file_of(t),
                                       "range": f"{inp.get('offset', 1)}+{inp.get('limit', 'all')}"})
            here, here_src, doc = stage, src, agent["doc"]
            if main:
                here, here_src = self.main_phase(item["tools"], reviewed, launched)
                edited = [p for t in item["tools"] for k, p in doc_edits(t) if k == "doc"]
                if edited:
                    doc = doc_of(Path(edited[0].replace("\\", "/")).stem.replace("-", " "))[0]
                if any(t.get("name") in AGENT_TOOLS for t in item["tools"]):
                    launched = True
                    if any(stage_of(str((t.get("input") or {}).get("description", "")))[0] == "review"
                           for t in item["tools"] if t.get("name") in AGENT_TOOLS):
                        reviewed = True
            u = item["usage"]
            call = {"agent": agent["key"], "model": item["model"], "phase": here, "phase_source": here_src, "doc": doc,
                    "input": u.get("input_tokens") or 0, "cache_creation": u.get("cache_creation_input_tokens") or 0,
                    "cache_read": u.get("cache_read_input_tokens") or 0, "output": u.get("output_tokens") or 0,
                    "tools": [t.get("name", "?") for t in item["tools"]],
                    "edits": [p for t in item["tools"] for k, p in doc_edits(t) if k == "doc"]}
            call["context"] = call["input"] + call["cache_creation"] + call["cache_read"]
            self.calls.append(call)

    @staticmethod
    def main_phase(tools: list[dict], reviewed: bool, launched: bool) -> tuple[str, str]:
        kinds = {k for t in tools for k, _ in doc_edits(t)}
        names = {t.get("name") for t in tools}
        if "doc" in kinds:
            return ("correction" if reviewed else "writing"), "heuristic"
        if "index" in kinds:
            return "integration", "heuristic"
        if names & AGENT_TOOLS or not names:
            return "coordination", "heuristic"
        if names <= READ_TOOLS and not launched:
            return "exploration", "heuristic"
        return "coordination", "heuristic"

    # ------------------------------------------------------------------ one session
    def session(self, path: Path) -> None:
        main = {"key": f"{path.stem[:8]}:main", "description": "(main session)", "type": "main",
                "phase": "coordination", "phase_source": "heuristic", "doc": "unknown", "resumes": 0}
        self.agents.append(main)
        self.transcript(path, main, main=True)
        sub = path.with_suffix("") / "subagents"
        for f in sorted(sub.glob("agent-*.jsonl")) if sub.is_dir() else []:
            if f.stem in self.seen_agents:
                self.cov["duplicate_agents"] += 1
                continue
            self.seen_agents.add(f.stem)
            try:
                meta = json.loads(f.with_suffix(".meta.json").read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                meta = {}
            desc = security.redact(str(meta.get("description", "")))
            phase, src = stage_of(desc)
            a = {"key": f.stem, "description": desc or f.stem, "type": meta.get("agentType", "?"), "phase": phase,
                 "phase_source": src, "doc": doc_of(desc)[0], "resumes": 0}
            self.agents.append(a)
            self.transcript(f, a, main=False)
        if sub.is_dir() and (sub / "model-calls").is_dir():
            self.cov["compaction_records"] += sum(1 for _ in (sub / "model-calls").glob("*"))

    # ------------------------------------------------------------------ report
    def report(self, rates: dict | None, deliverables: int | None, top: int) -> dict:
        total = tokens()
        by_phase, by_doc, by_model, by_src = (defaultdict(tokens) for _ in range(4))
        per_agent: dict[str, list[dict]] = defaultdict(list)
        tool_counts = Counter()
        for c in self.calls:
            for t in (total, by_phase[c["phase"]], by_doc[c["doc"]], by_model[c["model"]], by_src[c["phase_source"]]):
                add(t, c)
            per_agent[c["agent"]].append(c)
            tool_counts.update(c["tools"])
        result_chars, agent_chars, bulk_n, bulk_chars = Counter(), Counter(), Counter(), Counter()
        for r in self.results:
            result_chars[r["tool"]] += r["chars"]
            agent_chars[r["agent"]] += r["chars"]
            if r["chars"] > BULK_CHARS:
                bulk_n[r["agent"]] += 1
                bulk_chars[r["agent"]] += r["chars"]
        agents = []
        for a in self.agents:
            cs = per_agent.get(a["key"], [])
            if not cs:
                continue
            t = tokens()
            for c in cs:
                add(t, c)
            ctx = [c["context"] for c in cs]
            agents.append({**{k: a[k] for k in ("key", "description", "type", "phase", "phase_source", "doc",
                                                 "resumes")},
                           "models": sorted({c["model"] for c in cs}), **t,
                           "context": {"first": ctx[0], "last": ctx[-1], "median": pct(ctx, .5), "p95": pct(ctx, .95),
                                       "max": max(ctx)},
                           "tools": dict(Counter(n for c in cs for n in c["tools"]).most_common()),
                           "result_chars": agent_chars[a["key"]], "bulk_results": bulk_n[a["key"]],
                           "bulk_chars": bulk_chars[a["key"]]})
        ctx_all = [c["context"] for c in self.calls]
        read_keys = Counter((r["agent"], r["file"], r["range"]) for r in self.reads)
        repeated = [{"agent": k[0], "file": k[1], "range": k[2], "count": n} for k, n in read_keys.most_common() if n > 1]
        by_file = defaultdict(set)
        for r in self.reads:
            by_file[r["file"]].add(r["agent"])
        cross = sorted(({"file": f, "agents": len(a)} for f, a in by_file.items() if len(a) > 1),
                       key=lambda x: -x["agents"])
        edited = sorted({Path(p.replace("\\", "/")).name.lower() for c in self.calls for p in c["edits"]})
        n_deliv = deliverables or len(edited)
        cost = weighted(self.calls, rates) if rates else None
        new_total = total["input"] + total["cache_creation"]
        corr = by_phase.get("correction", tokens())
        secondary = round(100 * (corr["input"] + corr["cache_creation"] + corr["output"]) /
                          max(1, new_total + total["output"]), 1)
        per = None
        if n_deliv:
            per = {"new_input": round(new_total / n_deliv), "cache_read": round(total["cache_read"] / n_deliv),
                   "output": round(total["output"] / n_deliv), "calls": round(total["calls"] / n_deliv, 1),
                   "tool_calls": round(total["tool_calls"] / n_deliv, 1)}
            if cost:
                per["weighted_cost"] = round(cost["total"] / n_deliv, 4)
        notes = ["Phases are heuristic unless tagged [pd:<phase>:<doc>]; an edit after a review is not proof of a "
                 "correction.", "Cache reads are reported apart: they are not equivalent to new tokens."]
        if self.cov["compactions"] or self.cov["compaction_records"]:
            notes.append("Context compactions are model calls whose usage the transcript does not record.")
        if self.cov["inherited_entries"]:
            notes.append("Messages copied from the origin session (branch/fork) were skipped; pass "
                         "--include-inherited to count them.")
        return {
            "schema": 2,
            "totals": {**total, "new_input": new_total},
            "per_deliverable": {"deliverables": n_deliv, "source": "--deliverables" if deliverables else
                                "documents edited in docs/", "documents": edited, "values": per},
            "by_phase": {p: by_phase[p] for p in PHASES if p in by_phase},
            "by_document": dict(sorted(by_doc.items(), key=lambda kv: -kv[1]["cache_read"])),
            "by_model": dict(by_model),
            "phase_sources": dict(by_src),
            "agents": sorted(agents, key=lambda a: -(a["cache_read"] + a["cache_creation"] + a["input"])),
            "agent_count": len([a for a in agents if a["type"] != "main"]),
            "resumes": sum(a["resumes"] for a in agents),
            "context": {"median": pct(ctx_all, .5), "p95": pct(ctx_all, .95), "max": max(ctx_all, default=0)},
            "tools": {n: {"calls": k, "result_chars": result_chars.get(n, 0)} for n, k in tool_counts.most_common()},
            "reads": {"read_calls": len(self.reads), "files": len(by_file), "repeated_same_agent": repeated[:top],
                      "repeated_reads": sum(x["count"] - 1 for x in repeated), "read_by_several_agents": cross[:top],
                      "files_read_by_several_agents": len(cross)},
            "bulk_results": {"threshold_chars": BULK_CHARS, "count": sum(bulk_n.values()),
                             "chars": sum(bulk_chars.values()), "results": len(self.results),
                             "result_chars": sum(agent_chars.values())},
            "largest_results": sorted(self.results, key=lambda r: -r["chars"])[:top],
            "reports_to_main_chars": self.reports_chars,
            "cost": cost,
            "secondary": {"correction_share_pct": secondary},
            "coverage": dict(self.cov), "notes": notes,
        }


def weighted(calls: list[dict], rates: dict) -> dict:
    by_model, missing = Counter(), set()
    for c in calls:
        r = rates.get(c["model"]) or rates.get("*")
        if not r:
            missing.add(c["model"])
            continue
        by_model[c["model"]] += (c["input"] * r.get("input", 0) + c["cache_creation"] * r.get("cache_write", 0) +
                                 c["cache_read"] * r.get("cache_read", 0) + c["output"] * r.get("output", 0)) / 1e6
    return {"total": round(sum(by_model.values()), 4), "by_model": {k: round(v, 4) for k, v in by_model.items()},
            "models_without_rate": sorted(missing)}


def fmt(n: float) -> str:
    return f"{n / 1e6:.2f} M" if n >= 1e6 else f"{n / 1e3:.0f} k" if n >= 1e3 else f"{n:.0f}"


def row(name: str, t: dict) -> str:
    return (f"| {name} | {fmt(t['input'] + t['cache_creation'])} | {fmt(t['cache_read'])} | {fmt(t['output'])} | "
            f"{t['calls']} | {t['tool_calls']} |")


def print_report(d: dict, top: int) -> None:
    head = "| {} | New input | Cache read | Output | Calls | Tool calls |\n|---|---|---|---|---|---|"
    t = d["totals"]
    print(f"Total: new input {fmt(t['new_input'])} (input {fmt(t['input'])} + cache creation "
          f"{fmt(t['cache_creation'])}) · cache read {fmt(t['cache_read'])} · output {fmt(t['output'])} · "
          f"{t['calls']} calls · {t['tool_calls']} tool calls · {d['agent_count']} agents · {d['resumes']} resumes")
    p = d["per_deliverable"]
    if p["values"]:
        v = p["values"]
        extra = f" · weighted cost {v['weighted_cost']}" if "weighted_cost" in v else ""
        print(f"Per deliverable ({p['deliverables']}, {p['source']}): new input {fmt(v['new_input'])} · cache read "
              f"{fmt(v['cache_read'])} · output {fmt(v['output'])} · {v['calls']} calls{extra}")
    c = d["context"]
    print(f"Context per call: median {fmt(c['median'])} · p95 {fmt(c['p95'])} · max {fmt(c['max'])} · "
          f"reports received by the main session: {fmt(d['reports_to_main_chars'])} chars\n")
    print(head.format("Phase"))
    for k, v in d["by_phase"].items():
        print(row(k, v))
    src = {k: v["cache_read"] + v["input"] + v["cache_creation"] for k, v in d["phase_sources"].items()}
    tot = sum(src.values()) or 1
    print("\nPhase source (share of input + cache): " +
          " · ".join(f"{k} {round(100 * v / tot)} %" for k, v in src.items()))
    print("\n" + head.format("Document"))
    for k, v in d["by_document"].items():
        print(row(k, v))
    print("\n| Agent | Phase | Doc | New input | Cache read | Output | Calls | Context p95 | Resumes |\n"
          "|---|---|---|---|---|---|---|---|---|")
    for a in d["agents"][:top]:
        print(f"| {a['description'][:40]} | {a['phase']} | {a['doc']} | {fmt(a['input'] + a['cache_creation'])} | "
              f"{fmt(a['cache_read'])} | {fmt(a['output'])} | {a['calls']} | {fmt(a['context']['p95'])} | "
              f"{a['resumes']} |")
    print("\nTools: " + " · ".join(f"{n} {v['calls']} ({fmt(v['result_chars'])} chars)"
                                   for n, v in list(d["tools"].items())[:top]))
    b = d["bulk_results"]
    if b["count"]:
        share = round(100 * b["chars"] / max(1, b["result_chars"]))
        print(f"Bulk results (over {fmt(b['threshold_chars'])} chars): {b['count']} of {b['results']} tool results, "
              f"{fmt(b['chars'])} chars ({share} % of all result chars)")
        for a in sorted(d["agents"], key=lambda a: -a["bulk_chars"])[:5]:
            if a["bulk_results"]:
                print(f"  {a['bulk_results']:>3} · {fmt(a['bulk_chars'])} chars: {a['description'][:50]}")
    r = d["reads"]
    print(f"Reads: {r['read_calls']} Read calls on {r['files']} files · {r['repeated_reads']} repeated by the same "
          f"agent · {r['files_read_by_several_agents']} files read by several agents")
    for x in r["read_by_several_agents"][:5]:
        print(f"  {x['agents']} agents: {x['file']}")
    if d["cost"]:
        print(f"\nWeighted cost: {d['cost']['total']} {d['cost']['by_model']}"
              + (f" · no rate for {d['cost']['models_without_rate']}" if d["cost"]["models_without_rate"] else ""))
    print(f"\nSecondary: correction share of new input + output {d['secondary']['correction_share_pct']} %")
    print("Coverage: " + ", ".join(f"{k} {v}" for k, v in d["coverage"].items()))
    for n in d["notes"]:
        print(f"Note: {n}")


TARGETS = [("New input (incl. cache creation)", lambda d: d["totals"]["new_input"], 60),
           ("Cache read", lambda d: d["totals"]["cache_read"], 70),
           ("Output", lambda d: d["totals"]["output"], 50),
           ("Model + tool calls", lambda d: d["totals"]["calls"] + d["totals"]["tool_calls"], 60),
           ("New input + output per deliverable",
            lambda d: (d["per_deliverable"]["values"] or {}).get("new_input", 0)
            + (d["per_deliverable"]["values"] or {}).get("output", 0), 60)]


def compare(base_path: str, cand_path: str) -> int:
    try:
        base, cand = (json.loads(Path(p).read_text(encoding="utf-8")) for p in (base_path, cand_path))
    except (OSError, json.JSONDecodeError) as e:
        raise reporting.UsageError(f"--compare: {e}") from e
    if base.get("schema") != 2 or cand.get("schema") != 2:
        raise reporting.UsageError("--compare needs two reports written by this version with --json")
    print("| Indicator | Baseline | Candidate | Reduction | Target |\n|---|---|---|---|---|")
    for name, get, target in TARGETS:
        b, c = get(base), get(cand)
        red = round(100 * (b - c) / b) if b else 0
        print(f"| {name} | {fmt(b)} | {fmt(c)} | {red} % | {target} % {'(met)' if red >= target else ''} |")
    print(f"\nDeliverables: {base['per_deliverable']['deliverables']} vs {cand['per_deliverable']['deliverables']}. "
          "Comparable only with the same project commit, model, scope, review level and cache conditions; "
          "quality is evaluated apart.")
    return reporting.EXIT_OK


def latest_session(project: str) -> Path:
    """~/.claude/projects/<project path with every character but letters and digits as '-'>/<newest>.jsonl."""
    root = Path(project).expanduser().resolve()
    base = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    folder = base / re.sub(r"[^A-Za-z0-9]", "-", str(root))
    found = sorted(folder.glob("*.jsonl"), key=lambda f: f.stat().st_mtime) if folder.is_dir() else []
    if not found:
        raise reporting.UsageError(f"no session transcripts for {root} in {folder}")
    return found[-1]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sessions", nargs="*", help="main session transcripts (<session-id>.jsonl)")
    ap.add_argument("--compare", nargs=2, metavar=("BASELINE", "CANDIDATE"), help="compare two --json reports")
    ap.add_argument("--json", nargs="?", const="-", metavar="PATH", help="structured output: to stdout, or to PATH")
    ap.add_argument("--rates", metavar="PATH", help="per-model prices per million tokens (JSON), for a weighted cost")
    ap.add_argument("--deliverables", type=int, help="number of comparable deliverables (default: documents edited)")
    ap.add_argument("--include-inherited", action="store_true", help="count messages copied from an origin session")
    ap.add_argument("--top", type=int, default=10, help="rows in the agent, read and result lists")
    ap.add_argument("--latest", metavar="PROJECT", help="the most recent session of the project at PROJECT "
                    "(the run in progress, when called from it), instead of a transcript path")
    args = ap.parse_args()
    if args.latest:
        args.sessions = list(args.sessions) + [str(latest_session(args.latest))]
    if args.compare:
        return compare(*args.compare)
    if not args.sessions:
        raise reporting.UsageError("pass at least one session transcript, or --compare")
    rates = None
    if args.rates:
        try:
            rates = json.loads(Path(args.rates).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            raise reporting.UsageError(f"--rates: {e}") from e
    run = Run(args.include_inherited)
    for s in args.sessions:
        p = Path(s).expanduser()
        if not p.is_file():
            raise reporting.UsageError(f"transcript not found: {s}")
        run.session(p)
    data = run.report(rates, args.deliverables, args.top)
    if args.json:
        reporting.write_json(data, args.json)
    else:
        print_report(data, args.top)
    return reporting.EXIT_OK


if __name__ == "__main__":
    sys.exit(reporting.run(main))
