#!/usr/bin/env python3
"""Token cost of a documentation run, by stage, from Claude Code transcripts. Read-only.

Usage:
    python cost_report.py <session.jsonl> [--json [PATH]]

The session transcript is ~/.claude/projects/<project>/<session-id>.jsonl; its subagents are in
<session-id>/subagents/agent-*.jsonl (with agent-*.meta.json holding the task description). Each assistant message
records its usage; repeated entries of one message (streaming) are counted once.

Stages (from the subagent's description, then from the message that resumed it):
  writing      descriptions starting with Redact/Write/Escrib/Arma…          (default)
  review       descriptions starting with Revis/Review/Audit/Verific…
  correction   descriptions starting with Correg/Corrig/Aplic/Fix…, or any later phase of a writer that was
               resumed with a message about a reviewer or corrections ("revisor", "correcci", "reviewer", "fix");
               the writer's initial brief never counts as a resume, even if it mentions the reviewer
  integration  descriptions starting with Integr…
  coordination the main session itself

What counts as wasted: the correction stage (redoing what was written wrong). Review is not waste: it is what found
the errors. The goal (claim-review.md § Meta) is a correction share under ~5 % of new input + output.
Exit codes: 0 report written · 2 missing file or internal error. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import reporting  # noqa: E402

STAGES = ("writing", "review", "correction", "integration", "coordination")
PREFIX = [("review", re.compile(r"^(revis|review|audit|verific|compar)", re.I)),
          ("correction", re.compile(r"^(correg|corrig|aplic|fix|apply|arregl)", re.I)),
          ("integration", re.compile(r"^(integr)", re.I))]
RESUME_FIX = re.compile(r"revisor|correcci|reviewer|corrections?\b|\bfix(es)?\b", re.I)


def stage_of(description: str) -> str:
    for stage, rx in PREFIX:
        if rx.search(description.strip()):
            return stage
    return "writing"


def usage_of(path: Path, start_stage: str, resumable: bool, main: bool = False) -> dict[str, list[int]]:
    """{stage: [new input, cache read, output]} for one transcript."""
    acc: dict[str, list[int]] = {}
    stage, seen, answered = start_stage, set(), False
    for line in path.open(encoding="utf-8", errors="ignore"):
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        m = e.get("message") or {}
        if e.get("type") == "user" and resumable and answered:   # the first prompt is the brief, not a resume
            c = m.get("content")
            if isinstance(c, list) and any(isinstance(x, dict) and x.get("type") == "tool_result" for x in c):
                continue
            text = c if isinstance(c, str) else " ".join(x.get("text", "") for x in c or [] if isinstance(x, dict))
            head = text.lstrip()
            if head.startswith(("<system-reminder>", "This session is being continued")):
                continue   # harness notes and context summaries are not new instructions
            if stage == "writing" and RESUME_FIX.search(head[:600]):
                stage = "correction"
        elif e.get("type") == "assistant" and m.get("usage") and not (main and e.get("isSidechain")):
            mid = m.get("id") or id(e)
            if mid in seen:
                continue
            seen.add(mid)
            answered = True
            u = m["usage"]
            a = acc.setdefault(stage, [0, 0, 0])
            a[0] += u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
            a[1] += u.get("cache_read_input_tokens", 0)
            a[2] += u.get("output_tokens", 0)
    return acc


def fmt(n: int) -> str:
    return f"{n / 1e6:.2f} M" if n >= 1e6 else f"{n / 1e3:.0f} k"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("session", help="the main session transcript (<session-id>.jsonl)")
    ap.add_argument("--json", nargs="?", const="-", metavar="PATH", help="structured output: to stdout, or to PATH")
    args = ap.parse_args()
    session = Path(args.session).expanduser()
    if not session.is_file():
        raise reporting.UsageError(f"transcript not found: {args.session}")
    rows, totals = [], {s: [0, 0, 0] for s in STAGES}
    for stage, a in usage_of(session, "coordination", resumable=False, main=True).items():
        rows.append({"agent": "(main session)", "stage": stage, "new_input": a[0], "cache_read": a[1], "output": a[2]})
    sub = session.with_suffix("") / "subagents"
    for f in sorted(sub.glob("agent-*.jsonl")) if sub.is_dir() else []:
        try:
            desc = json.loads(f.with_suffix(".meta.json").read_text(encoding="utf-8")).get("description", "")
        except (OSError, json.JSONDecodeError):
            desc = ""
        start = stage_of(desc)
        for stage, a in usage_of(f, start, resumable=(start == "writing")).items():
            rows.append({"agent": desc or f.stem, "stage": stage, "new_input": a[0], "cache_read": a[1], "output": a[2]})
    for r in rows:
        t = totals[r["stage"]]
        t[0] += r["new_input"]; t[1] += r["cache_read"]; t[2] += r["output"]
    out_total = sum(t[2] for t in totals.values()) or 1
    new_total = sum(t[0] for t in totals.values()) or 1
    share = {s: round(100 * totals[s][2] / out_total, 1) for s in STAGES}
    waste = round(100 * (totals["correction"][0] + totals["correction"][2]) / (new_total + out_total), 1)
    if args.json:
        reporting.write_json({"rows": rows, "totals": totals, "output_share_pct": share, "correction_share_pct": waste},
                             args.json)
        return reporting.EXIT_OK
    print("| Stage | New input | Cache read | Output | Output share |\n|---|---|---|---|---|")
    for s in STAGES:
        t = totals[s]
        if any(t):
            print(f"| {s} | {fmt(t[0])} | {fmt(t[1])} | {fmt(t[2])} | {share[s]} % |")
    print(f"\nCorrection (wasted) share of new input + output: {waste} % (goal: under ~5 %)\n")
    print("| Agent | Stage | New input | Cache read | Output |\n|---|---|---|---|---|")
    for r in sorted(rows, key=lambda r: (STAGES.index(r["stage"]), r["agent"])):
        print(f"| {r['agent'][:50]} | {r['stage']} | {fmt(r['new_input'])} | {fmt(r['cache_read'])} | {fmt(r['output'])} |")
    return reporting.EXIT_OK


if __name__ == "__main__":
    sys.exit(reporting.run(main))
