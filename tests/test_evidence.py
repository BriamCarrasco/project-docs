"""evidence.py: the evidence store, its invalidation, the packets, batched snippets and reproducible samples."""
from __future__ import annotations

import json
import unittest

from helpers import FAKE_PASSWORD, SKILL, ProjectCase, run, snapshot

CODE = "def borrar(x):\n    db.delete(x)\n    cascade()\n\n\nclass Repo:\n    limite = 5\n"


class Evidence(ProjectCase):
    def setUp(self) -> None:
        super().setUp()
        self.files({"lib/repo.py": CODE, "lib/ui.py": "TITLE = 'Carpetas'\n", ".env": f"PASSWORD={FAKE_PASSWORD}\n",
                    "data/app.db": "x"})
        self.store = self.root.parent / "run" / "ev.jsonl"

    def add(self, records, *extra):
        self.files({"../facts.json": json.dumps(records)})
        return run("evidence.py", "add", str(self.store), "--root", str(self.root),
                   "--file", str(self.root.parent / "facts.json"), *extra)

    def records(self) -> dict:
        return {r["id"]: r for r in map(json.loads, self.store.read_text(encoding="utf-8").splitlines())}

    def base(self):
        r = self.add([
            {"id": "H1", "domain": "data", "claim": "Borrar elimina en cascada", "source": "lib/repo.py",
             "symbol": "borrar", "status": "heuristic", "consumers": ["manual"], "risk": True, "excerpt": True},
            {"id": "H2", "domain": "data", "claim": "Límite de 5", "source": "lib/repo.py", "lines": "6-7",
             "status": "deterministic", "depends_on": ["H1"]},
            {"id": "H3", "domain": "ui", "claim": "El título es Carpetas", "source": "lib/ui.py", "lines": "1",
             "status": "deterministic"},
            {"id": "H4", "domain": "build", "claim": "Compila con make", "status": "unverified"},
            {"id": "T1", "kind": "term", "domain": "*", "claim": "Carpeta (no «directorio»)"}])
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_records_carry_hashes_ranges_and_excerpts_and_change_nothing(self):
        before = snapshot(self.root)
        self.base()
        recs = self.records()
        self.assertEqual(recs["H1"]["resolved_lines"], "1-3")         # the symbol's block, not a fixed window
        self.assertIn("db.delete", recs["H1"]["excerpt"])
        self.assertTrue(recs["H1"]["source_hash"] and recs["H1"]["range_hash"])
        self.assertEqual(recs["H3"]["condition"], "all")
        self.assertEqual(snapshot(self.root), before)
        self.assertEqual(self.add([{"id": "H1", "domain": "data", "claim": "x", "status": "unverified"}]).returncode, 2)
        self.assertEqual(self.add([{"id": "H1", "domain": "data", "claim": "x", "status": "unverified"}],
                                  "--replace").returncode, 0)

    def test_sensitive_sources_and_promotions_are_refused(self):
        for rec in ({"domain": "config", "claim": "x", "source": ".env", "status": "heuristic"},
                    {"domain": "data", "claim": "x", "source": "data/app.db", "status": "heuristic"},
                    {"domain": "data", "claim": "x", "source": "../fuera.py", "status": "heuristic"},
                    {"domain": "data", "claim": "x", "source": "lib/repo.py", "lines": "90", "status": "heuristic"},
                    {"domain": "data", "claim": "x", "source": "lib/repo.py", "status": "model-verified"},
                    {"domain": "data", "claim": "x", "status": "deterministic"},
                    {"domain": "nada", "claim": "x"}):
            r = self.add([rec])
            self.assertEqual(r.returncode, 2, rec)
            self.assertNotIn(FAKE_PASSWORD, r.stdout + r.stderr)

    def test_claims_and_excerpts_are_redacted(self):
        self.files({"lib/cfg.py": f"def conectar():\n    password = '{FAKE_PASSWORD}'\n"})
        r = self.add([{"id": "H9", "domain": "config", "claim": f"usa password={FAKE_PASSWORD}",
                       "source": "lib/cfg.py", "symbol": "conectar", "status": "heuristic", "excerpt": True}])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn(FAKE_PASSWORD, self.store.read_text(encoding="utf-8"))

    def test_verify_needs_who_and_a_current_record(self):
        self.base()
        ok = run("evidence.py", "verify", str(self.store), "H1", "--status", "model-verified", "--by", "revisor-1")
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertEqual(self.records()["H1"]["verified_by"], "revisor-1")
        self.assertEqual(run("evidence.py", "verify", str(self.store), "H1", "--status", "deterministic",
                             "--by", "x").returncode, 2)
        self.assertEqual(run("evidence.py", "verify", str(self.store), "H99", "--status", "human-confirmed",
                             "--by", "x").returncode, 2)

    def test_check_invalidates_by_range_and_dependency_with_uncommitted_changes(self):
        self.base()
        chk = lambda *a: run("evidence.py", "check", str(self.store), "--root", str(self.root), *a)  # noqa: E731
        self.assertEqual(chk().returncode, 0)
        self.files({"lib/repo.py": CODE + "\n# nota al final\n"})            # outside the cited ranges
        self.assertEqual(chk().returncode, 0)
        self.files({"lib/repo.py": CODE.replace("cascade()", "cascade(todo=True)")})
        r = chk("--json")
        self.assertEqual(r.returncode, 1)
        data = json.loads(r.stdout)
        self.assertEqual(set(data["stale"]), {"H1", "H2"})                    # H2 depends on H1
        self.assertEqual(data["documents_affected"], ["manual"])
        chk("--update")
        self.assertTrue(self.records()["H1"]["stale"])
        self.assertEqual(run("evidence.py", "verify", str(self.store), "H1", "--status", "model-verified",
                             "--by", "x").returncode, 2)
        (self.root / "lib/ui.py").unlink()
        self.assertIn("H3", json.loads(chk("--json").stdout)["stale"])

    def test_pack_filters_by_document_and_leaves_stale_facts_out(self):
        self.base()
        pack = lambda doc: run("evidence.py", "pack", str(self.store), "--root", str(self.root),  # noqa: E731
                               "--doc", doc).stdout
        manual = pack("manual")
        for rid in ("[T1]", "[H1]", "[H2]", "[H3]"):
            self.assertIn(rid, manual)
        self.assertNotIn("[H4]", manual)                                   # build domain: not the manual's
        self.assertIn("Heuristic: confirm", manual)
        testing = pack("testing")
        self.assertIn("[T1]", testing)
        self.assertNotIn("[H1]", testing)
        self.files({"lib/repo.py": CODE.replace("cascade()", "cascade(todo=True)")})
        manual = pack("manual")
        self.assertNotIn("- [H1]", manual)
        self.assertIn("stale, check again before using: H1, H2", manual)
        self.assertEqual(run("evidence.py", "pack", str(self.store), "--root", str(self.root), "--doc",
                             "nada").returncode, 2)

    def test_pack_includes_inventory_sections_and_respects_max_chars(self):
        self.base()
        inv = self.root.parent / "inv.md"
        inv.write_text("# Inventory\n\n## ⚠ Sensitive files\n- .env\n\n## UI screens\n- Inicio\n\n## Tests\n- t\n",
                       encoding="utf-8")
        out = run("evidence.py", "pack", str(self.store), "--root", str(self.root), "--doc", "manual",
                  "--inventory", str(inv)).stdout
        self.assertIn("## UI screens", out)
        self.assertIn("- .env", out)                                       # the sensitive list always travels
        self.assertNotIn("## Tests", out)
        short = run("evidence.py", "pack", str(self.store), "--root", str(self.root), "--doc", "manual",
                    "--max-chars", "120").stdout
        self.assertIn("[packet cut at 120", short)

    def test_snippets_batch_ranges_symbols_and_greps_in_one_call(self):
        r = run("evidence.py", "snippets", "--root", str(self.root), "lib/repo.py::borrar", "lib/ui.py:1",
                ".env", "data/app.db", "lib/nada.py", "--grep", "delete", "--grep", "limite")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = r.stdout
        self.assertIn("## lib/repo.py:1-3", out)
        self.assertIn("    1  TITLE = 'Carpetas'", out)
        self.assertEqual(out.count("refused: sensitive"), 2)
        self.assertIn("lib/nada.py", out)
        self.assertIn("lib/repo.py:2: db.delete(x)", out)
        self.assertIn("lib/repo.py:7: limite = 5", out)
        self.assertNotIn(FAKE_PASSWORD, out)

    def test_sample_is_reproducible_and_skips_the_risk_list(self):
        doc = self.root / "docs" / "M.md"
        body = ["# Manual", ""] + [f"- La acción número {i} guarda el registro en la base local." for i in range(40)]
        self.files({"docs/M.md": "\n".join(body) + "\n"})
        s = lambda *a: run("evidence.py", "sample", str(doc), "--n", "5", *a).stdout  # noqa: E731
        self.assertEqual(s("--seed", "r1"), s("--seed", "r1"))
        self.assertNotEqual(s("--seed", "r1"), s("--seed", "r2"))
        picked = s("--seed", "r1", "--exclude", "3-30")
        lines = [int(x.split(":")[1]) for x in picked.splitlines()[1:]]
        self.assertEqual(len(lines), 5)
        self.assertTrue(all(n > 30 for n in lines))


class Agreement(unittest.TestCase):
    def test_document_sections_agree_with_scripts_md(self):
        import re
        import evidence
        table = {}
        for line in (SKILL / "references" / "scripts.md").read_text(encoding="utf-8").splitlines():
            m = re.match(r"\| [^|]+ \| `(\w+)` \| `([\w.,]+)` \|$", line)
            if m:
                table[m.group(1)] = m.group(2)
        self.assertEqual(table, {d: v[1] for d, v in evidence.DOCS.items()})


if __name__ == "__main__":
    unittest.main()
