#!/usr/bin/env python3
"""Run manifest of a documentation run: scope, tasks, dependencies, budgets, checkpoints and resume. Writes only
inside the run folder (outside the project).

Usage:
    python run_state.py estimate --root <project> --docs manual,srs [--large manual] [--store ev.jsonl]
    python run_state.py init     <run-dir> --root <project> --docs manual,srs [--large manual] [--budget-file B.json]
    python run_state.py task     <run-dir> --id ID [--doc D] [--phase P] [--status S] [--deps a,b] [--outputs p,q]
                                 [--pending "what is missing"] [--note TEXT] [--review-of ID]
    python run_state.py checkpoint <run-dir> <session.jsonl> [<session.jsonl> ...]
    python run_state.py status   <run-dir> [--json]
    python run_state.py hook     (PreToolUse hook: reads the hook JSON on stdin; PD_RUN_DIR names the run folder)

<run-dir>/run.json holds: the skill version, the project snapshot (Git HEAD and uncommitted changes), documents,
tasks (id, doc, phase, status, deps, outputs with their sha256, pending items, note), the budgets and the
checkpoints. Agents write their results to files in the run folder and report a path and one line, never a copy.

Budgets (calls, new_input, cache_read, output; per run, per document and per phase) are ESTIMATES: estimate and
init derive them from the number and size of the documents, the size of the code and the evidence already in the
store, with the coefficients in BASE (starting points to recalibrate with cost_report.py, not measured savings).
A budget file overrides any of them: {"run": {...}, "doc": {"manual": {...}}, "phase": {"review": {...}}}.

checkpoint measures the transcripts with cost_report.py and compares with the budgets. It is cooperative: the
skill stops when it says so. A budget exhausted exits 1: save the work, record what is pending, ask the user.
hook enforces it for real, if the user installs it as a PreToolUse hook: once the run budget is exhausted it
blocks new Agent/Task launches (PD_HOOK_ALL=1: every tool) with exit 2. It sees what the transcript recorded up to
that moment, not the call in progress. claude -p --max-budget-usd is the hard limit of a non-interactive run.

Statuses: pending, running, done, needs-review, blocked, verified. "verified" is refused while the task has
pending items, a dependency that is not done, outputs changed since they were recorded, or a budget exhausted.
Exit codes: 0 ok · 1 budget exhausted (checkpoint, status) · 2 usage error. Standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import paths, reporting  # noqa: E402

SKILL = Path(__file__).resolve().parents[1]
METRICS = ("calls", "new_input", "cache_read", "output")
STATUSES = ("pending", "running", "done", "needs-review", "blocked", "verified")
PHASES = ("exploration", "writing", "review", "correction", "integration", "coordination")
# Coefficients per document, writing + selective review included (tokens; calls = model calls), at scale 1.0.
# Calibrated on ONE measured run with this flow (10 documents, 3 of them large, ~380 code files, 4 grouped writers
# and 3 reviewers): 176 calls, 3.0 M new input, 32 M cache read, 422 k output. The estimate reproduces it within
# ~30 % (calls) and ~10 % (tokens). Recalibrate with cost_report.py on your own runs: still an estimate.
BASE = {"normal": {"calls": 10, "new_input": 160_000, "cache_read": 1_300_000, "output": 22_000},
        "large": {"calls": 20, "new_input": 320_000, "cache_read": 2_600_000, "output": 45_000}}
# Scan, facts, questions and coordination: the main session of that run was a third of its cache reads.
SHARED = {"calls": 45, "new_input": 300_000, "cache_read": 9_000_000, "output": 60_000}
PHASE_SHARE = {"exploration": .15, "writing": .5, "review": .2, "correction": .05, "integration": .03,
               "coordination": .07}
LARGE_DEFAULT = {"manual", "srs", "data", "architecture"}


def doc_ids(raw: str | None, what: str = "--docs") -> list[str]:
    """Document ids, checked against the ones evidence.py and cost_report.py use: a typo ("backup" for "backups")
    would leave a document without its packet and its cost."""
    import difflib  # noqa: PLC0415
    import evidence  # noqa: PLC0415
    ids = [d.strip() for d in (raw or "").split(",") if d.strip()]
    for d in ids:
        if d not in evidence.DOCS:
            near = difflib.get_close_matches(d, list(evidence.DOCS), n=1, cutoff=0.6)
            hint = f"; did you mean '{near[0]}'?" if near else ""
            raise reporting.UsageError(f"{what}: unknown document '{d}'{hint} (known: {', '.join(evidence.DOCS)})")
    return ids


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def skill_version() -> str:
    try:
        text = (SKILL / "CHANGELOG.md").read_text(encoding="utf-8")
    except OSError:
        return "unknown"
    m = re.search(r"^## \[(\d[^\]]*)\]", text, re.M)
    if not m:
        return "unknown"
    return m.group(1) + (" + unreleased changes" if "## [Sin publicar]" in text else "")


def snapshot(root: Path) -> dict:
    def git(*a: str) -> str | None:
        try:
            r = subprocess.run(["git", "-C", str(root), *a], capture_output=True, text=True, timeout=20)
            return r.stdout.strip() if r.returncode == 0 else None
        except (OSError, subprocess.SubprocessError):
            return None
    status = git("status", "--porcelain")
    return {"head": git("rev-parse", "HEAD"), "uncommitted": len([x for x in (status or "").splitlines() if x])}


def code_size(root: Path) -> dict:
    w = paths.Walker(root)
    files = [f for f in w.files() if Path(f).suffix.lower() in paths.CODE_EXTS]
    return {"code_files": len(files)}


def estimate(root: Path, docs: list[str], large: set[str], store: Path | None) -> dict:
    size = code_size(root)
    scale = 1.0 if size["code_files"] <= 150 else 1.3 if size["code_files"] <= 500 else 1.6
    reusable = 0
    if store and store.exists():
        import evidence  # noqa: PLC0415
        recs = evidence.load(store)
        stale = evidence.stale_ids(recs, evidence.Source(root))
        reusable = len([r for r in recs if r["id"] not in stale])
    reuse = 0.8 if reusable >= 20 else 1.0
    per_doc = {}
    for d in docs:
        b = BASE["large" if d in large else "normal"]
        per_doc[d] = {k: round(v * scale * reuse) for k, v in b.items()}
    shared = {k: round(v * (0.5 if len(docs) == 1 else 1.0) * scale) for k, v in SHARED.items()}
    run = {k: shared[k] + sum(p[k] for p in per_doc.values()) for k in METRICS}
    return {"code_files": size["code_files"], "scale": scale, "reusable_facts": reusable, "doc": per_doc,
            "run": run, "phase": {p: {k: round(run[k] * s) for k in METRICS} for p, s in PHASE_SHARE.items()},
            "nature": "estimate"}


def load(run_dir: Path) -> dict:
    f = run_dir / "run.json"
    if not f.is_file():
        raise reporting.UsageError(f"no run manifest in {run_dir} (run_state.py init)")
    return json.loads(f.read_text(encoding="utf-8"))


def save(run_dir: Path, data: dict) -> None:
    run_dir.mkdir(parents=True, exist_ok=True)
    tmp = run_dir / "run.json.tmp"
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(run_dir / "run.json")


def file_hash(p: Path) -> str | None:
    try:
        return hashlib.sha256(p.read_bytes()).hexdigest()[:16]
    except OSError:
        return None


def resolve(data: dict, rel: str) -> Path:
    p = Path(rel)
    return p if p.is_absolute() else Path(data["root"]) / p


def changed_outputs(data: dict, task: dict) -> list[str]:
    return [o for o, h in (task.get("outputs") or {}).items() if file_hash(resolve(data, o)) != h]


def print_budget(b: dict) -> None:
    fmt = lambda n: f"{n / 1e6:.1f} M" if n >= 1e6 else f"{n / 1e3:.0f} k" if n >= 1e3 else str(n)  # noqa: E731
    print(f"Code files: {b['code_files']} (scale ×{b['scale']}) · reusable facts in the store: {b['reusable_facts']}")
    print("| Scope | Calls | New input | Cache read | Output |\n|---|---|---|---|---|")
    for d, v in b["doc"].items():
        print(f"| {d} | {v['calls']} | {fmt(v['new_input'])} | {fmt(v['cache_read'])} | {fmt(v['output'])} |")
    v = b["run"]
    print(f"| **run (with scan and coordination)** | {v['calls']} | {fmt(v['new_input'])} | {fmt(v['cache_read'])} | "
          f"{fmt(v['output'])} |")
    print("Approximate budget, not a measurement: recalibrate the coefficients with cost_report.py.")


def cmd_estimate(args) -> int:
    root = reporting.resolve_root(args.root)
    docs = doc_ids(args.docs)
    large = set(doc_ids(args.large, "--large")) or (LARGE_DEFAULT & set(docs))
    print_budget(estimate(root, docs, large, Path(args.store) if args.store else None))
    return reporting.EXIT_OK


def merge_budget(base: dict, override: dict) -> dict:
    for scope in ("run", "doc", "phase"):
        for k, v in (override.get(scope) or {}).items():
            if scope == "run":
                base["run"][k] = v
            else:
                base[scope].setdefault(k, {}).update(v)
    return base


def cmd_init(args) -> int:
    root = reporting.resolve_root(args.root)
    run_dir = Path(args.run_dir)
    if paths.is_within(root, run_dir.resolve()):
        raise reporting.UsageError("the run folder must be outside the project (the scratchpad or %TEMP%)")
    if (run_dir / "run.json").exists() and not args.force:
        raise reporting.UsageError(f"{run_dir}/run.json exists: resume it with `status`, or pass --force")
    docs = doc_ids(args.docs)
    large = set(doc_ids(args.large, "--large")) or (LARGE_DEFAULT & set(docs))
    store = Path(args.store) if args.store else run_dir / "evidence.jsonl"
    budget = estimate(root, docs, large, store)
    if args.budget_file:
        budget = merge_budget(budget, json.loads(Path(args.budget_file).read_text(encoding="utf-8")))
    data = {"schema": 1, "skill_version": skill_version(), "created": now(), "root": str(root),
            "snapshot": snapshot(root), "docs": docs, "store": str(store), "budget": budget, "tasks": {},
            "checkpoints": [], "exhausted": []}
    save(run_dir, data)
    print(f"Run manifest: {run_dir / 'run.json'} · {len(docs)} document(s) · store {store}")
    print_budget(budget)
    return reporting.EXIT_OK


def cmd_task(args) -> int:
    run_dir = Path(args.run_dir)
    data = load(run_dir)
    t = data["tasks"].setdefault(args.id, {"id": args.id, "status": "pending", "deps": [], "outputs": {},
                                           "pending": [], "created": now()})
    if args.doc is not None:
        doc_ids(args.doc, "--doc")
    for k in ("doc", "phase", "note", "review_of"):
        v = getattr(args, k)
        if v is not None:
            t[k] = v
    if t.get("phase") and t["phase"] not in PHASES:
        raise reporting.UsageError(f"phase must be one of {', '.join(PHASES)}")
    if args.deps is not None:
        t["deps"] = [d for d in args.deps.split(",") if d]
    if args.pending is not None:
        t["pending"] = [p for p in args.pending.split(";") if p.strip()]
    if args.outputs:
        for o in filter(None, args.outputs.split(",")):
            t["outputs"][o] = file_hash(resolve(data, o))
    if args.status:
        if args.status not in STATUSES:
            raise reporting.UsageError(f"status must be one of {', '.join(STATUSES)}")
        if args.status == "verified":
            why = []
            if t["pending"]:
                why.append(f"pending items: {'; '.join(t['pending'])}")
            open_deps = [d for d in t["deps"] if data["tasks"].get(d, {}).get("status") not in ("done", "verified")]
            if open_deps:
                why.append(f"dependencies not done: {', '.join(open_deps)}")
            if changed_outputs(data, t):
                why.append(f"outputs changed since recorded: {', '.join(changed_outputs(data, t))}")
            if data.get("exhausted"):
                why.append("a budget is exhausted: the user decides how to continue")
            if why:
                raise reporting.UsageError(f"{args.id} cannot be verified: " + " · ".join(why))
        t["status"] = args.status
    t["updated"] = now()
    save(run_dir, data)
    print(f"{args.id}: {t['status']}" + (f" · pending {len(t['pending'])}" if t["pending"] else ""))
    return reporting.EXIT_OK


def measure(sessions: list[str]) -> dict:
    import cost_report  # noqa: PLC0415
    run = cost_report.Run(include_inherited=False)
    for s in sessions:
        p = Path(s).expanduser()
        if not p.is_file():
            raise reporting.UsageError(f"transcript not found: {s}")
        run.session(p)
    return run.report(None, None, 5)


def observed(t: dict) -> dict:
    return {"calls": t["calls"], "new_input": t["input"] + t["cache_creation"], "cache_read": t["cache_read"],
            "output": t["output"]}


def compare(data: dict, report: dict) -> list[dict]:
    b = data["budget"]
    rows = [("run", "run", observed(report["totals"]), b["run"])]
    rows += [("doc", d, observed(v), b["doc"][d]) for d, v in report["by_document"].items() if d in b["doc"]]
    rows += [("phase", p, observed(v), b["phase"][p]) for p, v in report["by_phase"].items() if p in b["phase"]]
    out = []
    for scope, name, obs, lim in rows:
        for k in METRICS:
            if lim.get(k):
                ratio = obs[k] / lim[k]
                out.append({"scope": scope, "name": name, "metric": k, "observed": obs[k], "budget": lim[k],
                            "pct": round(100 * ratio), "state": "exhausted" if ratio >= 1 else
                            "warning" if ratio >= .8 else "ok"})
    return out


def cmd_checkpoint(args) -> int:
    run_dir = Path(args.run_dir)
    data = load(run_dir)
    rep = measure(args.sessions)
    rows = compare(data, rep)
    bad = [r for r in rows if r["state"] == "exhausted"]
    data["checkpoints"].append({"at": now(), "totals": observed(rep["totals"]),
                                "exhausted": [f"{r['scope']}:{r['name']}:{r['metric']}" for r in bad]})
    data["exhausted"] = [f"{r['scope']}:{r['name']}:{r['metric']}" for r in bad]
    save(run_dir, data)
    for r in sorted(rows, key=lambda r: -r["pct"])[:12]:
        if r["state"] != "ok":
            print(f"{r['state'].upper():9} {r['scope']} {r['name']} {r['metric']}: {r['observed']} of {r['budget']} "
                  f"({r['pct']} %)")
    t = observed(rep["totals"])
    print(f"Observed: {t['calls']} calls · new input {t['new_input']} · cache read {t['cache_read']} · output "
          f"{t['output']} (cooperative check, from the transcripts)")
    if bad:
        print("Budget exhausted: save the work, record what is pending (task --pending) and ask the user whether to "
              "extend the budget or stop. Do not mark incomplete documents as verified.")
        return reporting.EXIT_FINDINGS
    return reporting.EXIT_OK


def cmd_status(args) -> int:
    run_dir = Path(args.run_dir)
    data = load(run_dir)
    root = Path(data["root"])
    snap = snapshot(root)
    tasks = list(data["tasks"].values())
    done = {t["id"] for t in tasks if t["status"] in ("done", "verified")}
    ready = [t["id"] for t in tasks if t["status"] in ("pending", "blocked") and all(d in done for d in t["deps"])]
    changed = {t["id"]: changed_outputs(data, t) for t in tasks if changed_outputs(data, t)}
    stale = {}
    store = Path(data.get("store", ""))
    if store.is_file():
        import evidence  # noqa: PLC0415
        stale = evidence.stale_ids(evidence.load(store), evidence.Source(root))
    out = {"skill_version": data["skill_version"], "snapshot_then": data["snapshot"], "snapshot_now": snap,
           "project_changed": snap != data["snapshot"],
           "tasks": {s: sorted(t["id"] for t in tasks if t["status"] == s) for s in STATUSES},
           "ready": ready, "outputs_changed": changed, "stale_evidence": sorted(stale),
           "pending": {t["id"]: t["pending"] for t in tasks if t["pending"]}, "exhausted": data.get("exhausted", []),
           "last_checkpoint": (data["checkpoints"] or [None])[-1]}
    if args.json:
        reporting.write_json(out, "-")
    else:
        print(f"Run of {data['created']} · skill {data['skill_version']} · project "
              f"{'CHANGED since the run started' if out['project_changed'] else 'unchanged'}")
        for s in STATUSES:
            if out["tasks"][s]:
                print(f"{s}: {', '.join(out['tasks'][s])}")
        print(f"ready to start: {', '.join(ready) or 'none'}")
        if changed:
            print(f"outputs changed outside the run (check before reusing): {changed}")
        if stale:
            print(f"stale evidence ({len(stale)}): {', '.join(sorted(stale)[:20])}")
        for k, v in out["pending"].items():
            print(f"pending in {k}: {'; '.join(v)}")
        if out["exhausted"]:
            print(f"BUDGET EXHAUSTED: {', '.join(out['exhausted'])} — ask the user before continuing")
    return reporting.EXIT_FINDINGS if out["exhausted"] else reporting.EXIT_OK


def cmd_hook(_args) -> int:
    """PreToolUse hook. On bad input or an internal error it lets the call through (exit 0) and says why on stderr."""
    try:
        event = json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        return 0
    run_dir = os.environ.get("PD_RUN_DIR")
    tool = event.get("tool_name", "")
    if not run_dir or (tool not in ("Agent", "Task") and os.environ.get("PD_HOOK_ALL") != "1"):
        return 0
    try:
        data = load(Path(run_dir))
        transcript = event.get("transcript_path")
        if transcript and Path(transcript).is_file():
            rows = compare(data, measure([transcript]))
            bad = [r for r in rows if r["state"] == "exhausted" and r["scope"] == "run"]
        else:
            bad = [{"metric": x} for x in data.get("exhausted", []) if x.startswith("run:")]
    except Exception as e:  # noqa: BLE001 - a broken hook must not block the user's session
        print(f"project-docs budget hook skipped: {type(e).__name__}", file=sys.stderr)
        return 0
    if bad:
        print("project-docs: the run budget is exhausted (" + ", ".join(str(r["metric"]) for r in bad) + "). Save "
              "the work, record what is pending and ask the user whether to extend the budget.", file=sys.stderr)
        return 2
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("estimate")
    p.add_argument("--root", required=True), p.add_argument("--docs", required=True), p.add_argument("--large")
    p.add_argument("--store")
    p = sub.add_parser("init")
    p.add_argument("run_dir"), p.add_argument("--root", required=True), p.add_argument("--docs", required=True)
    p.add_argument("--large"), p.add_argument("--store"), p.add_argument("--budget-file")
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("task")
    p.add_argument("run_dir"), p.add_argument("--id", required=True)
    for k in ("doc", "phase", "status", "deps", "outputs", "pending", "note", "review-of"):
        p.add_argument(f"--{k}")
    p = sub.add_parser("checkpoint")
    p.add_argument("run_dir"), p.add_argument("sessions", nargs="+")
    p = sub.add_parser("status")
    p.add_argument("run_dir"), p.add_argument("--json", action="store_true")
    sub.add_parser("hook")
    args = ap.parse_args()
    if args.cmd == "hook":
        return cmd_hook(args)
    return {"estimate": cmd_estimate, "init": cmd_init, "task": cmd_task, "checkpoint": cmd_checkpoint,
            "status": cmd_status}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(reporting.run(main))
