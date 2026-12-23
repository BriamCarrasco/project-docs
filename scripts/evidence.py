#!/usr/bin/env python3
"""Evidence store of a documentation run: facts checked once, reused by every document, invalidated by content hash.

Usage:
    python evidence.py add      <store.jsonl> --root <project> [--file FACTS.json ...| -] [--replace] [--skip-invalid]
    python evidence.py verify   <store.jsonl> <ID> [<ID> ...] --status model-verified|human-confirmed --by WHO
    python evidence.py check    <store.jsonl> --root <project> [--update] [--json]
    python evidence.py pack     <store.jsonl> --root <project> --doc <doc> [--inventory inv.md] [--max-chars N]
    python evidence.py snippets --root <project> SPEC [SPEC ...] [--grep REGEX ...] [--glob PATTERN] [--max-lines 60]
    python evidence.py outline  --root <project> [PATH ...] [--glob PATTERN] [--max-lines 120] [--max-chars 24000]
    python evidence.py sample   <document.md> --n 5 [--seed RUN] [--exclude 12,40-44]

The store is one JSON object per line (JSONL), outside the project by default (the run folder). It replaces the
"## Hechos compartidos" and "## Hallazgos" sections of the saved inventory: one source of truth.

A record:
  id          stable: given (H1, R1, T1) or derived from domain + claim + source ("F-<hash>")
  kind        fact | finding | term (a catalog name: the one every document uses)
  domain      ui, data, api, auth, integration, config, platform, build, release, deploy, ops, backup, tests,
              security, privacy, architecture, or "*" for every document
  claim       one atomic statement
  source      repository-relative file; lines "12-30" or symbol "name" (the definition is located)
  excerpt     the cited lines (at most 12, secrets redacted), added with "excerpt": true; optional
  source_hash sha256 of the file, range_hash sha256 of the cited lines: computed here, never by hand
  condition   the configuration, platform or implementation in which the claim holds ("all" if it always does)
  status      deterministic (a script read it) | heuristic (a pattern: confirm it) | model-verified (a model read the
              code) | human-confirmed (the developer said so) | unverified. add never accepts model-verified or
              human-confirmed: that takes `verify`, with who checked it. A citation does not prove the claim.
  consumers   documents that use it; depends_on: ids whose change invalidates it; risk: true for the claims a
              separate reviewer must check (claim-review.md)

check   recomputes the hashes on the working tree (uncommitted changes included): a fact whose cited lines changed
        (or whose file changed, without lines) is stale, and so is every fact that depends on it; it lists the
        documents that consume them. --update writes "stale": true. Exit 1 if anything is stale.
pack    the compact packet for one document: its inventory sections (with --inventory), the catalog terms, and the
        current facts and findings of its domains or that name it as consumer, grouped by status. Stale facts are
        not included: their ids are listed to be checked again.
snippets several files, line ranges or symbols, and several regexes, in ONE call ("path:10-40", "path::symbol",
        "path"), with line numbers. Sensitive and data files are refused; everything printed is redacted.
outline the map of one or more files, without their bodies: definitions (functions, typed methods, classes,
        components, exports, routes, SQL tables, policies and functions), the texts a user sees (JSX text, labels,
        messages, routes) and the translation keys the code uses (l10n:key; their texts are in the catalogs),
        each with its line number, repeated texts once. Read a file whole only when it is short; for the rest, outline
        first and then `snippets` on the ranges that matter. Same refusals and redaction as snippets.
add     several --file (one per writer: each writes its own file, the coordinator adds them in one call). A record
        identical to one already stored (same id, claim and source) is skipped. --skip-invalid lists and skips the
        records that fail (exit 1) instead of rejecting the whole batch. Prints the ids it added.
sample  a reproducible sample of claim lines of a document (same document + seed = same lines), skipping the
        lines already in the writer's risk list (--exclude), for the reviewer to look for what was missed.
Exit codes: 0 ok · 1 stale facts (check) or skipped invalid records (add) · 2 usage error. Standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import paths, reporting, security  # noqa: E402

KINDS = {"fact", "finding", "term"}
STATUSES = ("deterministic", "heuristic", "model-verified", "human-confirmed", "unverified")
VERIFIED = {"model-verified", "human-confirmed"}
DOMAINS = {"ui", "data", "api", "auth", "integration", "config", "platform", "build", "release", "deploy", "ops",
           "backup", "tests", "security", "privacy", "architecture", "*"}
# Document id -> domains whose facts its packet carries, and its inventory sections: the table of scripts.md
# § Secciones del inventario por documento (tests/test_evidence.py checks that both agree).
DOCS = {
    "manual": ("ui auth data platform config", "screens,routes,messages,roles,evidence.screen,evidence.i18n"),
    "srs": ("ui api data auth integration config", "screens,routes,http,models,roles,permissions,jobs"),
    "architecture": ("architecture platform data integration config",
                     "languages,frameworks,stacks,manifests,dependencies,entrypoints,env,http,models,evidence,docs,tree"),
    "integrations": ("integration config api", "dependencies,env,http,jobs,evidence.integration"),
    "data": ("data", "models,migrations,jobs,evidence.migration"),
    "api": ("api auth config", "http,permissions,roles,env"),
    "development": ("build tests config platform",
                    "languages,manifests,scripts,dependencies,entrypoints,env,tests,ci,evidence.platform,tree"),
    "contributing": ("build tests", "stacks,scripts,docs,tests,ci,licenses"),
    "readme": ("build tests platform", "stacks,scripts,docs,tests,ci,licenses"),
    "deployment": ("deploy config data platform", "manifests,scripts,env,ci,release,migrations,jobs"),
    "release": ("release build platform", "manifests,scripts,ci,release,licenses,evidence.release,evidence.platform"),
    "operations": ("ops config deploy", "env,jobs,ci,messages"),
    "backups": ("data backup ops", "models,migrations,jobs,env"),
    "troubleshooting": ("ops config ui platform", "messages,env,http,jobs"),
    "testing": ("tests", "tests,ci,scripts"),
    "permissions": ("auth ui api", "roles,permissions,http,screens,routes"),
    "security": ("security auth config", "env,http,permissions,dependencies,licenses,skipped"),
    "privacy": ("privacy data config", "models,env,jobs,evidence.device_permission"),
}
MAX_EXCERPT = 12
SYMBOL_DEF = r"(?:def|class|function|fun|fn|func|interface|enum|struct|trait|type|const|let|var|val|async)\s+{name}\b|" \
             r"\b{name}\s*(?:=|:)\s*(?:async\s*)?(?:\(|function)|^\s*(?:[\w<>\[\],?]+\s+)+{name}\s*\("


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()[:16]


def block_end(lines: list[str], start: int, cap: int = 80) -> int:
    """Last line of the definition that starts at `start` (1-based): up to the next line indented as much or less
    (a closing brace at that indent is included), at most `cap` lines."""
    indent = len(lines[start - 1]) - len(lines[start - 1].lstrip())
    end = start
    for j in range(start + 1, min(len(lines), start + cap - 1) + 1):
        ln = lines[j - 1]
        if not ln.strip():
            continue
        if len(ln) - len(ln.lstrip()) <= indent:
            return j if ln.strip()[0] in "}])" else end
        end = j
    return end


class Source:
    """Safe, cached reads of project files: inside the root, never sensitive or data files."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.walker = paths.Walker(root, respect_gitignore=False)
        self.cache: dict[str, str | None] = {}

    @staticmethod
    def clean(rel: str) -> str:
        rel = rel.replace("\\", "/")
        while rel.startswith("./"):
            rel = rel[2:]
        return rel

    @staticmethod
    def secret_name(rel: str) -> bool:
        """The same rule as the scanners: sensitive names are refused unless they are source code (logic)."""
        name = rel.rsplit("/", 1)[-1]
        if security.is_data_file(name):
            return True
        return security.is_sensitive(name) and Path(name).suffix.lower() not in paths.CODE_EXTS

    def text(self, rel: str) -> str | None:
        rel = self.clean(rel)
        if rel not in self.cache:
            ok = not self.secret_name(rel) and paths.safe_join(self.root, rel) is not None
            self.cache[rel] = self.walker.read(rel) if ok else None
        return self.cache[rel]

    def refused(self, rel: str) -> str | None:
        rel = self.clean(rel)
        if self.secret_name(rel):
            return "sensitive or data file: cite it by name only"
        if paths.safe_join(self.root, rel) is None:
            return "outside the project root"
        if self.text(rel) is None:
            return "missing, unreadable or over the size limit"
        return None

    def locate(self, rel: str, lines: str | None, symbol: str | None) -> tuple[int, int] | None:
        text = self.text(rel)
        if text is None:
            return None
        all_lines = text.splitlines()
        if lines:
            m = re.fullmatch(r"(\d+)(?:-(\d+))?", str(lines).strip())
            if not m:
                return None
            a, b = int(m.group(1)), int(m.group(2) or m.group(1))
            return (a, min(b, len(all_lines))) if 1 <= a <= len(all_lines) and a <= b else None
        if symbol:
            rx = re.compile(SYMBOL_DEF.format(name=re.escape(symbol)))
            for i, ln in enumerate(all_lines, 1):
                if rx.search(ln):
                    return i, block_end(all_lines, i)
        return None

    def span(self, rel: str, a: int, b: int) -> str:
        return "\n".join((self.text(rel) or "").splitlines()[a - 1:b])


# ----------------------------------------------------------------------------------------------- store
def load(store: Path) -> list[dict]:
    if not store.exists():
        return []
    out = []
    for n, line in enumerate(store.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise reporting.UsageError(f"{store}:{n}: invalid JSON ({e.msg})") from e
    return out


def save(store: Path, records: list[dict]) -> None:
    store.parent.mkdir(parents=True, exist_ok=True)
    tmp = store.with_suffix(store.suffix + ".tmp")
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records), encoding="utf-8")
    tmp.replace(store)


def fingerprint(src: Source, rec: dict) -> dict:
    """source_hash, range_hash and the resolved line range of a record, from the working tree."""
    rel = rec.get("source")
    if not rel:
        return {}
    text = src.text(rel)
    if text is None:
        return {"source_hash": None, "range_hash": None}
    out = {"source_hash": sha(text)}
    rng = src.locate(rel, rec.get("lines"), rec.get("symbol"))
    if rec.get("lines") or rec.get("symbol"):
        out["range_hash"] = sha(src.span(rel, *rng)) if rng else None
        out["resolved_lines"] = f"{rng[0]}-{rng[1]}" if rng else None
    return out


def normalize(raw: dict, src: Source) -> dict:
    rec = {k: v for k, v in raw.items() if v not in (None, "", [])}
    for k in ("claim", "domain"):
        if not rec.get(k):
            raise reporting.UsageError(f"record without '{k}': {json.dumps(raw, ensure_ascii=False)[:120]}")
    rec["kind"] = rec.get("kind", "fact")
    rec["status"] = rec.get("status", "unverified")
    if rec["kind"] not in KINDS:
        raise reporting.UsageError(f"kind must be one of {sorted(KINDS)}")
    if rec["domain"] not in DOMAINS:
        raise reporting.UsageError(f"unknown domain '{rec['domain']}' (valid: {', '.join(sorted(DOMAINS))})")
    if rec["status"] not in STATUSES:
        raise reporting.UsageError(f"status must be one of {', '.join(STATUSES)}")
    if rec["status"] in VERIFIED:
        raise reporting.UsageError(f"{rec.get('id', rec['claim'][:40])}: '{rec['status']}' is set with `verify`, "
                                   "naming who checked it")
    rec["claim"] = security.redact(str(rec["claim"]))
    if rec.get("source"):
        rec["source"] = Source.clean(str(rec["source"]))
        why = src.refused(rec["source"])
        if why:
            raise reporting.UsageError(f"{rec.get('id', rec['claim'][:40])}: {rec['source']}: {why}")
        if (rec.get("lines") or rec.get("symbol")) and not src.locate(rec["source"], rec.get("lines"),
                                                                       rec.get("symbol")):
            raise reporting.UsageError(f"{rec.get('id', rec['claim'][:40])}: {rec['source']}: lines or symbol "
                                       "not found in the file")
    elif rec["kind"] != "term" and rec["status"] in ("deterministic", "heuristic"):
        raise reporting.UsageError(f"{rec.get('id', rec['claim'][:40])}: a {rec['status']} record needs a source")
    if rec.pop("excerpt", None) is True and rec.get("source"):
        rng = src.locate(rec["source"], rec.get("lines"), rec.get("symbol"))
        if rng:
            a, b = rng[0], min(rng[1], rng[0] + MAX_EXCERPT - 1)
            rec["excerpt"] = security.redact(src.span(rec["source"], a, b))
    for k in ("consumers", "depends_on"):
        if isinstance(rec.get(k), str):
            rec[k] = [x.strip() for x in rec[k].split(",") if x.strip()]
    rec.setdefault("condition", "all")
    rec["id"] = rec.get("id") or "F-" + sha(f"{rec['domain']}|{rec['claim']}|{rec.get('source', '')}")[:8]
    rec.update(fingerprint(src, rec))
    rec.pop("stale", None)
    return rec


def cmd_add(args) -> int:
    root = reporting.resolve_root(args.root)
    src = Source(root)
    data: list = []
    for name in args.file or ["-"]:
        text = sys.stdin.read() if name == "-" else Path(name).read_text(encoding="utf-8")
        try:
            got = json.loads(text)
        except json.JSONDecodeError:
            try:
                got = [json.loads(ln) for ln in text.splitlines() if ln.strip()]
            except json.JSONDecodeError as e:
                raise reporting.UsageError(f"{name}: invalid JSON ({e.msg})") from e
        data += got if isinstance(got, list) else [got]
    store = Path(args.store)
    records = load(store)
    index = {r["id"]: i for i, r in enumerate(records)}
    added, replaced, same, invalid = [], 0, 0, []
    for raw in data:
        try:
            rec = normalize(raw, src)
        except reporting.UsageError as e:
            if not args.skip_invalid:
                raise
            invalid.append(str(e))
            continue
        if rec["id"] in index:
            old = records[index[rec["id"]]]
            if (old.get("claim"), old.get("source")) == (rec["claim"], rec.get("source")) and not args.replace:
                same += 1
                continue
            if not args.replace:
                raise reporting.UsageError(f"{rec['id']} is already in the store (use --replace to change it)")
            records[index[rec["id"]]] = rec
            replaced += 1
        else:
            index[rec["id"]] = len(records)
            records.append(rec)
            added.append(rec["id"])
    save(store, records)
    print(f"{len(added)} added, {replaced} replaced, {same} already stored, {len(invalid)} skipped · "
          f"{len(records)} records in {store.name}")
    if added:
        print("added: " + " ".join(added))
    for why in invalid:
        print(f"skipped: {why}")
    return 1 if invalid else reporting.EXIT_OK


def cmd_verify(args) -> int:
    if args.status not in VERIFIED:
        raise reporting.UsageError(f"--status must be one of {sorted(VERIFIED)}")
    store = Path(args.store)
    records = load(store)
    ids = set(args.ids)
    for r in records:
        if r["id"] in ids:
            if r.get("stale"):
                raise reporting.UsageError(f"{r['id']} is stale: check the code again and add it with --replace first")
            r["status"], r["verified_by"] = args.status, args.by
            ids.discard(r["id"])
    if ids:
        raise reporting.UsageError(f"not in the store: {', '.join(sorted(ids))}")
    save(store, records)
    print(f"{len(args.ids)} record(s) marked {args.status} by {args.by}")
    return reporting.EXIT_OK


def stale_ids(records: list[dict], src: Source) -> dict[str, str]:
    """id -> reason, including the records that depend on a stale one."""
    out: dict[str, str] = {}
    for r in records:
        if not r.get("source"):
            continue
        now = fingerprint(src, r)
        if now.get("source_hash") is None:
            out[r["id"]] = "source missing or no longer readable"
        elif "range_hash" in r or r.get("lines") or r.get("symbol"):
            if now.get("range_hash") != r.get("range_hash"):
                out[r["id"]] = "cited lines changed" if now.get("range_hash") else "cited lines or symbol not found"
        elif now["source_hash"] != r.get("source_hash"):
            out[r["id"]] = "source file changed"
    changed = True
    while changed:
        changed = False
        for r in records:
            if r["id"] not in out:
                dep = next((d for d in r.get("depends_on", []) if d in out), None)
                if dep:
                    out[r["id"]] = f"depends on {dep}"
                    changed = True
    return out


def cmd_check(args) -> int:
    root = reporting.resolve_root(args.root)
    store = Path(args.store)
    records = load(store)
    stale = stale_ids(records, Source(root))
    docs = sorted({c for r in records if r["id"] in stale for c in r.get("consumers", [])})
    if args.update:
        for r in records:
            if r["id"] in stale:
                r["stale"] = True
            else:
                r.pop("stale", None)
        save(store, records)
    if args.json:
        reporting.write_json({"records": len(records), "stale": stale, "documents_affected": docs}, "-")
    else:
        print(f"{len(records)} records · {len(stale)} stale · documents affected: {', '.join(docs) or 'none'}")
        for i, why in stale.items():
            print(f"- {i}: {why}")
    return reporting.EXIT_FINDINGS if stale else reporting.EXIT_OK


def wants(r: dict, doc: str, domains: set[str]) -> bool:
    if r["kind"] == "term" or r.get("domain") == "*":
        return True
    return doc in r.get("consumers", []) or r.get("domain") in domains


def cmd_pack(args) -> int:
    root = reporting.resolve_root(args.root)
    records = load(Path(args.store))
    doc = args.doc.lower()
    domains = set((DOCS.get(doc, ("", ""))[0]).split()) | set(filter(None, (args.domains or "").split(",")))
    if doc not in DOCS and not args.domains:
        raise reporting.UsageError(f"unknown document '{doc}' (known: {', '.join(DOCS)}); pass --domains")
    stale = stale_ids(records, Source(root))
    picked = [r for r in records if wants(r, doc, domains)]
    out = [f"# Evidence packet: {doc}", f"Domains: {', '.join(sorted(domains))} · records: "
           f"{len(picked) - len([r for r in picked if r['id'] in stale])} current"
           + (f" · stale, check again before using: {', '.join(r['id'] for r in picked if r['id'] in stale)}"
              if any(r["id"] in stale for r in picked) else ""), ""]
    terms = [r for r in picked if r["kind"] == "term" and r["id"] not in stale]
    if terms:
        out.append("## Catalog (use these names)")
        out += [f"- [{r['id']}] {r['claim']}" for r in terms] + [""]
    for title, sts in (("Verified (model or developer)", VERIFIED), ("Deterministic (read by a script)",
                                                                     {"deterministic"}),
                       ("Heuristic: confirm in the code before writing", {"heuristic"}),
                       ("Unverified: do not state as fact", {"unverified"})):
        rows = [r for r in picked if r["kind"] != "term" and r["status"] in sts and r["id"] not in stale]
        if not rows:
            continue
        out.append(f"## {title}")
        for r in rows:
            where = r.get("source", "")
            where += f":{r.get('resolved_lines') or r.get('lines')}" if (r.get("lines") or r.get("symbol")) else ""
            extra = [f"condition: {r['condition']}"] if r.get("condition") not in (None, "all") else []
            extra += ["RISK"] if r.get("risk") else []
            extra += [f"by {r['verified_by']}"] if r.get("verified_by") else []
            out.append(f"- [{r['id']}] {r['claim']} — `{where}`" + (f" ({'; '.join(extra)})" if extra else ""))
            if r.get("excerpt"):
                out += ["  ```", *[f"  {ln}" for ln in r["excerpt"].splitlines()], "  ```"]
        out.append("")
    if args.inventory:
        import scan_project  # noqa: PLC0415 - only needed with --inventory
        inv = Path(args.inventory).read_text(encoding="utf-8")
        out.append(scan_project.filter_inventory(inv, DOCS.get(doc, ("", "catalog"))[1] or None, False))
    text = "\n".join(out).rstrip() + "\n"
    if args.max_chars and len(text) > args.max_chars:
        cut = text[:args.max_chars].rsplit("\n", 1)[0]
        text = cut + f"\n\n[packet cut at {args.max_chars} characters: ask for more with `snippets` or --domains]\n"
    sys.stdout.write(text)
    return reporting.EXIT_OK


def cmd_snippets(args) -> int:
    root = reporting.resolve_root(args.root)
    src = Source(root)
    out: list[str] = []
    for spec in args.specs:
        m = re.fullmatch(r"(.+?)(?:::(\w[\w.$]*)|:(\d+(?:-\d+)?))?", spec)
        rel, symbol, lines = m.group(1), m.group(2), m.group(3)
        why = src.refused(rel)
        if why:
            out.append(f"## {rel}\n(refused: {why})\n")
            continue
        n_lines = len(src.text(rel).splitlines())
        rng = src.locate(rel, lines, symbol) if (lines or symbol) else (1, min(n_lines, args.max_lines))
        if not rng:
            out.append(f"## {spec}\n(not found)\n")
            continue
        a, b = rng[0], min(rng[1], rng[0] + args.max_lines - 1)
        body = src.span(rel, a, b).splitlines()
        out.append(f"## {rel}:{a}-{b}" + (f" (of {n_lines})" if b < n_lines or a > 1 else ""))
        out += [f"{a + i:>5}  {security.redact(ln)}" for i, ln in enumerate(body)] + [""]
    if args.grep:
        rxs = [re.compile(p) for p in args.grep]
        glob = paths.glob_to_regex(args.glob) if args.glob else None
        hits, files = 0, 0
        for rel in src.walker.files():
            if glob and not glob.search(rel) or src.refused(rel):
                continue
            text = src.text(rel) or ""
            found = [(i, ln) for i, ln in enumerate(text.splitlines(), 1) if any(rx.search(ln) for rx in rxs)]
            if found:
                files += 1
                for i, ln in found[: args.max_lines]:
                    out.append(f"{rel}:{i}: {security.redact(ln.strip())[:200]}")
                    hits += 1
                if len(found) > args.max_lines:
                    out.append(f"{rel}: … {len(found) - args.max_lines} more")
            if hits >= args.max_hits:
                out.append(f"[stopped at {args.max_hits} matches: narrow the pattern or --glob]")
                break
        out.append(f"\n{hits} match(es) in {files} file(s) for {', '.join(args.grep)}")
    print("\n".join(out))
    return reporting.EXIT_OK


OUTLINE_DEF = re.compile(
    r"^\s*(?:export\s+(?:default\s+)?)?(?:public\s+|private\s+|protected\s+|internal\s+|static\s+|abstract\s+|"
    r"final\s+|override\s+|suspend\s+|async\s+|pub(?:\(\w+\))?\s+)*"
    r"(?:def|class|function\*?|interface|type|enum|struct|trait|impl|module|mixin|extension|fn|func|fun|object)\s+\w"
    r"|^\s*export\s"
    r"|^\s*(?:const|let|var|val|final)\s+\w+\s*(?::[^=]+)?=\s*(?:async\s*)?(?:\([^)]*\)\s*(?::[^=]+)?=>|function|\w+\s*=>)"
    r"|^\s*@\w+(?:\.\w+)*\(\s*['\"]/"
    r"|^\s*\w+\.(?:get|post|put|patch|delete|route|use)\(\s*['\"]/"
    r"|^\s*(?:create|alter|drop)\s+(?:or\s+replace\s+)?(?:unique\s+)?"
    r"(?:table|view|materialized\s+view|function|procedure|policy|trigger|index|type|extension|schema)\b"
    r"|^\s*(?:grant|revoke)\s", re.I)
# Typed methods and functions (Dart, Java, Kotlin, C#, Swift, TS class members): modifiers, a return type, a name
# and "(" — a declaration line, not a call: no keyword first, no "=" or ":" before the name, and it ends opening a
# body, an arrow or a parameter list.
TYPED_DEF = re.compile(
    r"^\s*(?:@\w+(?:\([^)]*\))?\s+)*(?:(?:static|final|const|external|factory|abstract|override|public|private|"
    r"protected|internal|virtual|sealed|open|suspend|async|readonly|partial|unsafe|extern|new)\s+)*"
    r"(?:[\w$.]+(?:<[^()=]*>)?[?!]?(?:\[\])*\s+)+(?:get\s+|set\s+|operator\s*\S+\s*)?[\w$]+\s*(?:<[^()=]*>)?\s*\("
    r"[^;=]*(?:\)\s*(?:async\*?|sync\*?|throws\s+[\w.,\s]+|const)?\s*(?:\{|=>.*|:.*\{)\s*$|,?\s*$)")
NOT_A_DEF = re.compile(r"^\s*(?:return|new|await|throw|if|else|for|foreach|while|switch|case|yield|print|assert|"
                       r"using|catch|do|try|in|is|as|var|val|let|const\s+\w+\s*\()\b")
# Translation keys: the visible texts of a translated interface live in the catalogs (ARB, JSON, .strings), and
# the code names them by key. The outline lists the key; check_ui_texts.py resolves it.
L10N_KEY = re.compile(
    r"(?:\bl10n|AppLocalizations\.of\([^)]*\)!?|\bS\.of\([^)]*\)|\bS\.current|\bloc|\bstrings|\bR\.string|"
    r"\bLocaleKeys)\.(\w+)"
    r"|(?<![\w.])(?:\$?t|i18n\.t|translate|tr|intl\.formatMessage)\(\s*\{?\s*(?:id:\s*)?['\"]([\w.\-]+)['\"]"
    r"|['\"]([\w.\-]+)['\"]\s*\.tr\(")
OUTLINE_MARKUP = {".tsx", ".jsx", ".vue", ".svelte", ".html", ".htm", ".astro", ".erb", ".blade.php", ".razor"}
OUTLINE_COMMENT = ("//", "/*", "*", "#", "--", "<!--", "{/*")
OUTLINE_SKIP = re.compile(r"(?:className|class|import|from|require|import\(|cn\(|clsx\(|cva\(|twMerge\()\s*[=(]?\s*\{?\s*$")
OUTLINE_UTILITY = re.compile(r"^[a-z0-9:\-\[\]/.%#!&>()_,=]+$")
STRING_LIT = re.compile(r"([\"'`])((?:\\.|(?!\1).){2,200}?)\1")
JSX_TEXT = re.compile(r">([^<>{}]*[A-Za-zÀ-ÿ]{2}[^<>{}]*)<")
BARE_TEXT = re.compile(r"^\s*[A-Za-zÀ-ÿ¿¡][^<>{}=;()\[\]]*[.!?:A-Za-zÀ-ÿ0-9)]\s*$")


def visible_texts(line: str, markup: bool) -> list[str]:
    """Strings a user may see in one line: literals that read as words or routes, and text between tags."""
    out = []
    for m in STRING_LIT.finditer(line):
        t = m.group(2).strip()
        if not re.search(r"[A-Za-zÀ-ÿ]", t) or OUTLINE_SKIP.search(line[:m.start()]) or t in ("use client", "use server"):
            continue
        if t.startswith(("./", "../", "@/", "~/", "http://", "https://")) or "${" in t and len(t) < 6:
            continue
        if t.startswith("/") and not re.fullmatch(r"/[\w\-/\[\]:.]*", t):
            continue
        if " " not in t and not t.startswith("/") and (not t[0].isupper() or len(t) > 30 or not t.isalpha()):
            continue                                        # a key, identifier or code, not a sentence or a title
        tokens = t.split()
        if len(tokens) > 1 and all(OUTLINE_UTILITY.match(x) for x in tokens) and any(c in t for c in "-:"):
            continue                                        # a list of CSS utility classes
        out.append(t)
    if markup:
        out += [m.group(1).strip() for m in JSX_TEXT.finditer(line)
                if not re.search(r"&&|\|\||==|=>|;", m.group(1))]
        if BARE_TEXT.match(line) and not STRING_LIT.search(line) and len(line.split()) > 1:
            out.append(line.strip())
    return out


def outline(text: str, rel: str) -> list[tuple[int, str]]:
    markup = any(rel.lower().endswith(x) for x in OUTLINE_MARKUP)
    seen: set[str] = set()
    entries = []
    for i, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s or s.startswith(OUTLINE_COMMENT) and not s.startswith("#[") or re.match(r"^\s*import\s", line):
            continue
        if OUTLINE_DEF.search(line) or (TYPED_DEF.match(line) and not NOT_A_DEF.match(line)
                                        and not re.search(r"\)\s*\.\w", line)):      # a chained call, not a def
            entries.append((i, s[:160]))
            continue
        keys = [f"l10n:{next(g for g in m.groups() if g)}" for m in L10N_KEY.finditer(line)]
        texts = [t for t in keys + visible_texts(line, markup) if t not in seen]
        if texts:
            seen.update(texts)
            entries.append((i, " · ".join(t if t.startswith("l10n:") else f"«{t[:120]}»" for t in texts)))
    return entries


def cmd_outline(args) -> int:
    root = reporting.resolve_root(args.root)
    src = Source(root)
    rels = [Source.clean(p) for p in args.paths]
    if args.glob:
        rx = paths.glob_to_regex(args.glob)
        rels += [r for r in src.walker.files() if rx.search(r) and r not in rels]
    if not rels:
        raise reporting.UsageError("name files or a --glob")
    out: list[str] = []
    for rel in rels:
        why = src.refused(rel)
        if why:
            out.append(f"## {rel}\n(refused: {why})\n")
            continue
        text = src.text(rel)
        entries = outline(text, rel)
        n = len(text.splitlines())
        shown = entries[: args.max_lines]
        cut = f", first {len(shown)} of {len(entries)} entries" if len(entries) > len(shown) else ""
        out.append(f"## {rel} ({n} lines{cut})")
        out += [f"{i:>5}  {security.redact(t)}" for i, t in shown] + [""]
    text = "\n".join(out)
    if len(text) > args.max_chars:
        text = text[: args.max_chars].rsplit("\n", 1)[0] + \
            f"\n\n[outline cut at {args.max_chars} characters: pass fewer files or a narrower --glob]"
    print(text)
    return reporting.EXIT_OK


CLAIM_LINE = re.compile(r"^\s*(?:[-*+]\s+|\d+[.)]\s+|\|)?.*[A-Za-zÁÉÍÓÚáéíóúñÑ].*")


def cmd_sample(args) -> int:
    path = Path(args.document)
    if not path.is_file():
        raise reporting.UsageError(f"document not found: {args.document}")
    lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    excluded: set[int] = set()
    for part in filter(None, (args.exclude or "").split(",")):
        a, _, b = part.strip().partition("-")
        excluded.update(range(int(a), int(b or a) + 1))
    fence, candidates = False, []
    for i, ln in enumerate(lines, 1):
        if ln.lstrip().startswith("```"):
            fence = not fence
            continue
        s = ln.strip()
        if fence or not s or s.startswith(("#", "<!--", ">")) or set(s) <= set("|-: ") or i in excluded:
            continue
        if len(re.findall(r"\w+", s)) >= 6 and CLAIM_LINE.match(s):
            candidates.append(i)
    rnd = random.Random(f"{args.seed}|{path.name}|{sha(chr(10).join(lines))}")
    picked = sorted(rnd.sample(candidates, min(args.n, len(candidates))))
    print(f"Sample of {len(picked)} of {len(candidates)} claim lines (seed '{args.seed}', excluded {len(excluded)}):")
    for i in picked:
        print(f"{path.name}:{i}: {lines[i - 1].strip()[:220]}")
    return reporting.EXIT_OK


ADD_HELP = f"""Each record is a JSON object; a file holds one object or a list:
  {{"claim": "Only admin deletes tools; the button shows for every role",   (required, redacted)
   "domain": "auth",                       (required) {", ".join(sorted(DOMAINS))}
   "kind": "finding",                      fact (default) | finding | term (a catalog entry)
   "source": "server/routes/tools.ts",     repository path; required for heuristic and deterministic
   "lines": "12-18",                       or "symbol": "deleteTool" (located again when the code moves)
   "condition": "PORT unset",              when the claim holds; default "all"
   "status": "heuristic",                  {" | ".join(s for s in STATUSES if s not in VERIFIED)} (default unverified);
                                           {" and ".join(sorted(VERIFIED))} only through `verify`
   "risk": true,                           a claim the reviewer must check
   "consumers": ["permissions", "manual"], documents that repeat it (ids of `pack --doc`)
   "id": "F-delete-role",                  optional; derived from domain, claim and source
   "excerpt": true}}                        optional: store up to {MAX_EXCERPT} lines of the range (redacted)
A record whose source is sensitive, missing or whose lines are not found is refused; with --skip-invalid the
others are added and the refused ones listed. --replace overwrites a record with the same id."""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add", formatter_class=argparse.RawDescriptionHelpFormatter, epilog=ADD_HELP,
                       description="Add records to the store from --file (repeatable) or a JSON list on stdin.")
    p.add_argument("store"), p.add_argument("--root", required=True), p.add_argument("--file", action="append")
    p.add_argument("--replace", action="store_true"), p.add_argument("--skip-invalid", action="store_true")
    p = sub.add_parser("verify")
    p.add_argument("store"), p.add_argument("ids", nargs="+"), p.add_argument("--status", required=True)
    p.add_argument("--by", required=True)
    p = sub.add_parser("check")
    p.add_argument("store"), p.add_argument("--root", required=True), p.add_argument("--update", action="store_true")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("pack")
    p.add_argument("store"), p.add_argument("--root", required=True), p.add_argument("--doc", required=True)
    p.add_argument("--domains", help="extra domains, comma-separated"), p.add_argument("--inventory")
    p.add_argument("--max-chars", type=int)
    p = sub.add_parser("snippets")
    p.add_argument("--root", required=True), p.add_argument("specs", nargs="*")
    p.add_argument("--grep", action="append"), p.add_argument("--glob")
    p.add_argument("--max-lines", type=int, default=60), p.add_argument("--max-hits", type=int, default=200)
    p = sub.add_parser("outline")
    p.add_argument("--root", required=True), p.add_argument("paths", nargs="*"), p.add_argument("--glob")
    p.add_argument("--max-lines", type=int, default=120), p.add_argument("--max-chars", type=int, default=24000)
    p = sub.add_parser("sample")
    p.add_argument("document"), p.add_argument("--n", type=int, default=5), p.add_argument("--seed", default="0")
    p.add_argument("--exclude")
    args = ap.parse_args()
    return {"add": cmd_add, "verify": cmd_verify, "check": cmd_check, "pack": cmd_pack, "snippets": cmd_snippets,
            "outline": cmd_outline, "sample": cmd_sample}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(reporting.run(main))
