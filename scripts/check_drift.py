#!/usr/bin/env python3
"""Detect documentation that may be out of date, from the changes in its sources since it was last verified.

Usage:
    python check_drift.py <project_root> [--manifest docs/.manifiesto-docs.json] [--json [PATH]]
    python check_drift.py <project_root> --mark-verified <id> [<id> ...] [--level Observado]   (writes the manifest)

The manifest (default docs/.manifiesto-docs.json, versioned with the project) lists each document, the source
patterns it is built from, the documents it depends on, and when it was last verified:

    {"schema": 1,
     "documents": [
       {"id": "arquitectura", "path": "docs/02-arquitectura/DOCUMENTO-DE-ARQUITECTURA.md",
        "sources": ["apps/api/src/**", "compose.yml"], "depends_on": ["requisitos"],
        "verified": {"commit": "<full sha>", "at": "2026-12-17", "level": "Observado", "dirty": false,
                     "fingerprints": {"compose.yml": "sha256:…"}}}]}

Statuses (per document):
    sin-cambios        no change in its sources since the verified commit (or fingerprints)
    desactualizable    its sources changed (committed, staged, unstaged, untracked, renamed or deleted) — it MAY be
                       out of date; a diff never proves the document is wrong. Also set, "por dependencia", when a
                       document it depends on is desactualizable.
    sin-linea-base     the document has never been verified (no commit and no fingerprints)
    no-verificable     the base commit is missing (shallow clone, rewritten history), Git is not available and there
                       are no fingerprints, or the manifest entry is invalid

Read-only by default: Git is only queried (no fetch, reset, checkout, add, or index refresh: GIT_OPTIONAL_LOCKS=0).
--mark-verified is the only write: it records HEAD and, for sources with uncommitted changes (or without Git), a
SHA-256 fingerprint of each file actually inspected, so a later run does not claim a commit was verified when the
files differed from it. Run it only after reviewing the sources for real.

Exit codes: 0 every document sin-cambios · 1 any other status (review needed) · 2 bad arguments, missing or invalid
manifest, or an internal error.
Standard library only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import paths, reporting  # noqa: E402
from common.reporting import UsageError  # noqa: E402

DEFAULT_MANIFEST = "docs/.manifiesto-docs.json"
LEVELS = {"Verificado", "Observado", "Confirmado", "Inferido", "Propuesto", "No verificable"}
MAX_FINGERPRINTS = 2000


# --------------------------------------------------------------------------- git (read-only)

class Git:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", LC_ALL="C")
        self.ok = False
        self.prefix = ""
        self.shallow = False
        try:
            top = self.run("rev-parse", "--show-toplevel")
            self.prefix = self.run("rev-parse", "--show-prefix").strip()
            self.ok = bool(top.strip())
            self.shallow = self.run("rev-parse", "--is-shallow-repository").strip() == "true"
            self.head = self.run("rev-parse", "HEAD").strip()
        except (OSError, subprocess.CalledProcessError):
            self.ok = False
            self.head = ""

    def run(self, *args: str) -> str:
        r = subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, env=self.env, timeout=60)
        if r.returncode != 0:
            raise subprocess.CalledProcessError(r.returncode, args, r.stdout, r.stderr)
        return r.stdout.decode("utf-8", errors="replace")

    def has_commit(self, sha: str) -> bool:
        try:
            self.run("cat-file", "-e", f"{sha}^{{commit}}")
            return True
        except subprocess.CalledProcessError:
            return False

    def _strip(self, p: str) -> str | None:
        """Toplevel-relative → root-relative (None if outside the analysed root)."""
        if self.prefix and not p.startswith(self.prefix):
            return None
        return p[len(self.prefix):]

    def _name_status(self, *args: str) -> list[tuple[str, str, str | None]]:
        out = self.run("diff", "--name-status", "-z", "-M", "--no-relative", *args)
        parts = out.split("\0")
        res, i = [], 0
        while i < len(parts) and parts[i]:
            st = parts[i]
            if st[0] in "RC":
                old, new = parts[i + 1], parts[i + 2]
                res.append((st[0], new, old))
                i += 3
            else:
                res.append((st[0], parts[i + 1], None))
                i += 2
        return res

    def changes_since(self, base: str) -> list[dict]:
        """Every change between `base` and the working tree, labelled by where it is."""
        found = []
        for where, args in (("committed", (base, "HEAD")), ("staged", ("--cached", "HEAD")), ("unstaged", ())):
            for st, path, old in self._name_status(*args):
                for p, role in ((path, "new"), (old, "old")):
                    if p is None:
                        continue
                    rp = self._strip(p)
                    if rp is not None:
                        found.append({"path": rp, "status": {"A": "added", "D": "deleted", "M": "modified", "R": "renamed",
                                                             "C": "copied", "T": "type-changed"}.get(st, st),
                                      "where": where, "role": role})
        for p in self.run("ls-files", "--others", "--exclude-standard", "--full-name", "-z").split("\0"):
            rp = self._strip(p) if p else None
            if rp:
                found.append({"path": rp, "status": "untracked", "where": "untracked", "role": "new"})
        return found

    def dirty_paths(self) -> set[str]:
        return {c["path"] for c in self.changes_since("HEAD") if c["where"] != "committed"}


# --------------------------------------------------------------------------- manifest

def load_manifest(path: Path) -> dict:
    if not path.is_file():
        raise UsageError(f"manifest not found: {path}. Create it (see references/maintenance.md) to set a baseline.")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise UsageError(f"manifest is not valid JSON: {e}") from e
    if not isinstance(data, dict) or not isinstance(data.get("documents"), list):
        raise UsageError("manifest must be an object with a 'documents' list")
    return data


def validate_entry(doc: dict, ids: set[str]) -> list[str]:
    problems = []
    if not isinstance(doc.get("id"), str) or not doc["id"]:
        problems.append("missing 'id'")
    if not isinstance(doc.get("path"), str):
        problems.append("missing 'path'")
    srcs = doc.get("sources")
    if not isinstance(srcs, list) or not srcs:
        problems.append("'sources' must be a non-empty list of repo-relative patterns")
    else:
        for s in srcs:
            if not isinstance(s, str) or s.startswith(("/", "\\")) or ".." in s.replace("\\", "/").split("/") or (len(s) > 1 and s[1] == ":"):
                problems.append(f"invalid source pattern {s!r} (must be relative, inside the repository)")
    for d in doc.get("depends_on", []) or []:
        if d not in ids:
            problems.append(f"depends_on '{d}' is not a document id of the manifest")
    lvl = (doc.get("verified") or {}).get("level")
    if lvl and lvl not in LEVELS:
        problems.append(f"verified.level '{lvl}' is not one of {sorted(LEVELS)}")
    return problems


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return "sha256:" + h.hexdigest()


def matching_files(root: Path, patterns: list[str], exclude: set[str]) -> list[str]:
    rxs = [paths.glob_to_regex(p) for p in patterns]
    walker = paths.Walker(root)
    return sorted(f for f in walker.files() if f not in exclude and any(r.match(f) for r in rxs))


# --------------------------------------------------------------------------- analysis

def analyse(root: Path, manifest_rel: str, data: dict, git: Git) -> list[dict]:
    docs = data["documents"]
    ids = {d.get("id") for d in docs if isinstance(d, dict)}
    doc_paths = {d.get("path") for d in docs if isinstance(d, dict)}
    exclude = {p for p in doc_paths if p} | {manifest_rel}   # the task's own outputs never cause drift
    results: dict[str, dict] = {}
    change_cache: dict[str, list[dict] | None] = {}
    for d in docs:
        if not isinstance(d, dict):
            continue
        res = {"id": d.get("id"), "path": d.get("path"), "status": "", "reasons": [], "changes": [], "via": []}
        problems = validate_entry(d, ids)
        if problems:
            res.update(status="no-verificable", reasons=problems)
            results[str(d.get("id"))] = res
            continue
        if not (root / d["path"]).is_file():
            res["reasons"].append(f"the document {d['path']} does not exist")
        rxs = [paths.glob_to_regex(p) for p in d["sources"]]
        v = d.get("verified") or {}
        fps: dict = v.get("fingerprints") or {}
        base = v.get("commit")
        if not base and not fps:
            res.update(status="sin-linea-base", reasons=res["reasons"] + ["never verified: run --mark-verified after reviewing it"])
            results[d["id"]] = res
            continue
        changes: list[dict] = []
        if base:
            if not git.ok:
                # Verified at a commit: its fingerprints, if any, cover only the files that were uncommitted then.
                # Comparing them alone would miss changes to every other source and new files ("sin-cambios" wrongly).
                why = ("its fingerprints cover only the files that were uncommitted when it was verified" if fps
                       else "there are no fingerprints")
                res.update(status="no-verificable",
                           reasons=res["reasons"] + [f"verified at commit {base[:12]} but Git is not available: {why}"])
                results[d["id"]] = res
                continue
            elif not git.has_commit(base):
                why = "the repository is a shallow clone" if git.shallow else "the commit is not in this repository (rewritten history?)"
                res.update(status="no-verificable", reasons=res["reasons"] + [f"base commit {base[:12]} not available: {why}"])
                results[d["id"]] = res
                continue
            else:
                if base not in change_cache:
                    change_cache[base] = git.changes_since(base)
                for c in change_cache[base]:
                    if c["path"] in exclude or not any(r.match(c["path"]) for r in rxs):
                        continue
                    if c["path"] in fps and (root / c["path"]).is_file() and sha256(root / c["path"]) == fps[c["path"]]:
                        continue   # verified with this exact uncommitted content
                    changes.append(c)
        if fps:
            current = set(matching_files(root, d["sources"], exclude)) if not base else set()
            for rel, h in fps.items():
                p = root / rel
                if not p.is_file():
                    if not any(c["path"] == rel for c in changes):
                        changes.append({"path": rel, "status": "deleted", "where": "fingerprint", "role": "old"})
                elif sha256(p) != h and not any(c["path"] == rel for c in changes):   # incl. reverted to the base
                    changes.append({"path": rel, "status": "modified", "where": "fingerprint", "role": "new"})
            for rel in sorted(current - set(fps)):
                changes.append({"path": rel, "status": "added", "where": "fingerprint", "role": "new"})
        if changes:
            res["status"] = "desactualizable"
            res["changes"] = sorted({(c["path"], c["status"], c["where"]): c for c in changes}.values(), key=lambda c: c["path"])
            res["reasons"].append(f"{len(res['changes'])} change(s) in its sources since it was verified")
        else:
            res["status"] = "sin-cambios"
        results[d["id"]] = res
    # propagation: a document that depends on one that may be outdated must be reviewed too
    changed = True
    while changed:
        changed = False
        for d in docs:
            if not isinstance(d, dict) or d.get("id") not in results:
                continue
            r = results[d["id"]]
            if r["status"] != "sin-cambios":
                continue
            ups = [u for u in d.get("depends_on", []) or [] if results.get(u, {}).get("status") == "desactualizable"]
            if ups:
                r["status"] = "desactualizable"
                r["via"] = ups
                r["reasons"].append(f"por dependencia: {', '.join(ups)} may be out of date")
                changed = True
    return list(results.values())


def mark_verified(root: Path, manifest_path: Path, manifest_rel: str, data: dict, ids: list[str], level: str, git: Git) -> list[str]:
    docs = {d.get("id"): d for d in data["documents"] if isinstance(d, dict)}
    targets = list(docs) if ids == ["all"] else ids
    unknown = [i for i in targets if i not in docs]
    if unknown:
        raise UsageError(f"unknown document id(s): {', '.join(unknown)}")
    all_ids = set(docs)
    exclude = {d.get("path") for d in docs.values()} | {manifest_rel}
    dirty = git.dirty_paths() if git.ok else set()
    done = []
    for i in targets:
        d = docs[i]
        problems = validate_entry(d, all_ids)
        if problems:
            raise UsageError(f"{i}: {'; '.join(problems)}")
        files = matching_files(root, d["sources"], exclude)
        if not git.ok and len(files) > MAX_FINGERPRINTS:
            raise UsageError(f"{i}: {len(files)} source files without Git; narrow 'sources' (limit {MAX_FINGERPRINTS})")
        to_fp = [f for f in files if f in dirty] if git.ok else files
        v = {"at": dt.date.today().isoformat(), "level": level, "dirty": bool(to_fp) if git.ok else None}
        if git.ok and git.head:
            v["commit"] = git.head
        if to_fp:
            v["fingerprints"] = {f: sha256(root / f) for f in to_fp}
        d["verified"] = v
        done.append(f"{i}: " + (f"commit {git.head[:12]}" if git.ok else "no Git") +
                    (f", {len(to_fp)} fingerprint(s) of uncommitted/inspected files" if to_fp else ""))
    manifest_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return done


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--manifest", default=DEFAULT_MANIFEST, help=f"repo-relative path (default {DEFAULT_MANIFEST})")
    ap.add_argument("--mark-verified", nargs="+", metavar="ID", help="record the current state as verified for these ids ('all' for every one)")
    ap.add_argument("--level", default="Observado", choices=sorted(LEVELS), help="evidence level recorded with --mark-verified")
    ap.add_argument("--json", nargs="?", const="-", metavar="PATH", help="structured output: to stdout, or to PATH")
    args = ap.parse_args()

    root = reporting.resolve_root(args.root)
    manifest_path = paths.safe_join(root, args.manifest)
    if manifest_path is None:
        raise UsageError("--manifest must be a path inside the root")
    manifest_rel = manifest_path.relative_to(root).as_posix()
    data = load_manifest(manifest_path)
    git = Git(root)

    if args.mark_verified:
        for line in mark_verified(root, manifest_path, manifest_rel, data, args.mark_verified, args.level, git):
            print(f"VERIFIED  {line}")
        print(f"Manifest updated: {manifest_rel}")
        return reporting.EXIT_OK

    results = analyse(root, manifest_rel, data, git)
    counts: dict[str, int] = {}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    code = reporting.EXIT_OK if all(r["status"] == "sin-cambios" for r in results) and results else reporting.EXIT_FINDINGS
    info = {"git": git.ok, "head": git.head[:12] if git.ok else None, "shallow": git.shallow if git.ok else None}
    if args.json:
        reporting.write_json({"root": str(root), "manifest": manifest_rel, "repository": info, "counts": counts,
                              "documents": results, "exit_code": code}, args.json)
        return code
    print(f"Manifest: {manifest_rel} · Git: {'yes, HEAD ' + info['head'] if git.ok else 'not available'}"
          + (" (shallow clone)" if git.ok and git.shallow else ""))
    for r in results:
        print(f"\n{r['status'].upper():<16} {r['id']} — {r['path']}")
        for why in r["reasons"]:
            print(f"    {why}")
        for c in r["changes"][:40]:
            print(f"    {c['status']:<10} {c['where']:<11} {c['path']}")
        if len(r["changes"]) > 40:
            print(f"    … {len(r['changes']) - 40} more")
    print("\n" + ", ".join(f"{k}: {v}" for k, v in sorted(counts.items())) + (" — nothing to review" if code == 0 else " — review the documents above"))
    print("A change in a source means the document MAY be out of date: read the diff before editing it.")
    return code


if __name__ == "__main__":
    sys.exit(reporting.run(main))
