"""check_drift.py: P1-02 — committed/local changes, renames, deletions, unknown base, no Git, read-only."""
from __future__ import annotations

import json
import unittest

from helpers import ProjectCase, git, git_available, run, run_json, snapshot

MANIFEST = {
    "schema": 1,
    "documents": [
        {"id": "arquitectura", "path": "docs/02-arquitectura/DOCUMENTO-DE-ARQUITECTURA.md", "sources": ["src/core/**", "config.yml"]},
        {"id": "manual", "path": "docs/10-usuario/MANUAL-DE-USUARIO.md", "sources": ["src/ui/**"], "depends_on": ["arquitectura"]},
        {"id": "api", "path": "docs/04-api/REFERENCIA-DE-API.md", "sources": ["src/api/**"]},
    ],
}


class DriftBase(ProjectCase):
    def make(self, with_git: bool = True):
        self.files({"src/core/motor.ts": "a\n", "src/core/viejo.ts": "v\n", "src/ui/pantalla.tsx": "p\n", "src/api/rutas.ts": "r\n",
                    "config.yml": "x: 1\n", "otro/README.txt": "n\n",
                    "docs/02-arquitectura/DOCUMENTO-DE-ARQUITECTURA.md": "# A\n", "docs/10-usuario/MANUAL-DE-USUARIO.md": "# M\n",
                    "docs/04-api/REFERENCIA-DE-API.md": "# API\n",
                    "docs/.manifiesto-docs.json": json.dumps(MANIFEST, indent=2)})
        if with_git:
            git(self.root, "init", "-q")
            git(self.root, "add", "-A")
            git(self.root, "commit", "-qm", "base")

    def statuses(self) -> tuple[int, dict]:
        code, data = run_json("check_drift.py", str(self.root))
        return code, {d["id"]: d for d in data["documents"]}


@unittest.skipUnless(git_available(), "git not installed")
class WithGit(DriftBase):
    def setUp(self):
        super().setUp()
        self.make()

    def test_no_baseline(self):
        code, docs = self.statuses()
        self.assertEqual(code, 1)
        self.assertTrue(all(d["status"] == "sin-linea-base" for d in docs.values()))

    def test_mark_then_clean(self):
        r = run("check_drift.py", str(self.root), "--mark-verified", "all")
        self.assertEqual(r.returncode, 0, r.stderr)
        git(self.root, "commit", "-qam", "baseline")
        code, docs = self.statuses()
        self.assertEqual(code, 0, docs)
        self.assertTrue(all(d["status"] == "sin-cambios" for d in docs.values()))

    def test_verified_at_a_commit_then_no_git_is_not_verifiable(self):
        (self.root / "src/core/motor.ts").write_text("sin commit\n", encoding="utf-8")   # fingerprinted as dirty
        self.assertEqual(run("check_drift.py", str(self.root), "--mark-verified", "all").returncode, 0)
        (self.root / ".git").rename(self.root.parent / "git-oculto")                     # Git no longer sees a repo
        (self.root / "config.yml").write_text("x: 2\n", encoding="utf-8")              # a committed source changes
        code, docs = self.statuses()
        self.assertEqual(docs["arquitectura"]["status"], "no-verificable")              # not "sin-cambios"
        self.assertIn("uncommitted", " ".join(docs["arquitectura"]["reasons"]))
        self.assertEqual(docs["api"]["status"], "no-verificable")

    def test_committed_related_and_unrelated_changes(self):
        run("check_drift.py", str(self.root), "--mark-verified", "all")
        (self.root / "otro/README.txt").write_text("cambio\n", encoding="utf-8")
        (self.root / "src/api/rutas.ts").write_text("r2\n", encoding="utf-8")
        git(self.root, "commit", "-qam", "cambios")
        code, docs = self.statuses()
        self.assertEqual(docs["api"]["status"], "desactualizable")
        self.assertEqual(docs["api"]["changes"][0]["where"], "committed")
        self.assertEqual(docs["arquitectura"]["status"], "sin-cambios")
        self.assertEqual(docs["manual"]["status"], "sin-cambios")

    def test_staged_unstaged_untracked(self):
        run("check_drift.py", str(self.root), "--mark-verified", "all")
        git(self.root, "commit", "-qam", "baseline")
        (self.root / "src/core/motor.ts").write_text("staged\n", encoding="utf-8")
        git(self.root, "add", "src/core/motor.ts")
        (self.root / "src/ui/pantalla.tsx").write_text("unstaged\n", encoding="utf-8")
        (self.root / "src/api/nuevo.ts").write_text("nuevo\n", encoding="utf-8")
        code, docs = self.statuses()
        where = {c["where"] for d in docs.values() for c in d["changes"]}
        self.assertEqual(where, {"staged", "unstaged", "untracked"})
        self.assertTrue(all(d["status"] == "desactualizable" for d in docs.values()))

    def test_rename_delete_and_dependency(self):
        run("check_drift.py", str(self.root), "--mark-verified", "all")
        git(self.root, "commit", "-qam", "baseline")
        git(self.root, "mv", "src/core/motor.ts", "src/core/motor2.ts")
        git(self.root, "rm", "-q", "src/core/viejo.ts")
        git(self.root, "commit", "-qm", "rename")
        code, docs = self.statuses()
        kinds = {c["status"] for c in docs["arquitectura"]["changes"]}
        self.assertTrue({"renamed", "deleted"} <= kinds, kinds)
        self.assertEqual(docs["manual"]["status"], "desactualizable")
        self.assertEqual(docs["manual"]["via"], ["arquitectura"])

    def test_document_edits_never_cause_drift(self):
        run("check_drift.py", str(self.root), "--mark-verified", "all")
        git(self.root, "commit", "-qam", "baseline")
        (self.root / "docs/04-api/REFERENCIA-DE-API.md").write_text("# API v2\n", encoding="utf-8")
        code, docs = self.statuses()
        self.assertEqual(code, 0, docs)

    def test_uncommitted_content_is_fingerprinted(self):
        (self.root / "src/api/rutas.ts").write_text("sin commit\n", encoding="utf-8")
        run("check_drift.py", str(self.root), "--mark-verified", "api")
        data = json.loads((self.root / "docs/.manifiesto-docs.json").read_text(encoding="utf-8"))
        v = [d for d in data["documents"] if d["id"] == "api"][0]["verified"]
        self.assertTrue(v["dirty"])
        self.assertIn("src/api/rutas.ts", v["fingerprints"])
        code, docs = self.statuses()
        self.assertEqual(docs["api"]["status"], "sin-cambios")   # verified with that exact content
        (self.root / "src/api/rutas.ts").write_text("otro cambio\n", encoding="utf-8")
        code, docs = self.statuses()
        self.assertEqual(docs["api"]["status"], "desactualizable")

    def test_unknown_base_commit(self):
        data = json.loads((self.root / "docs/.manifiesto-docs.json").read_text(encoding="utf-8"))
        data["documents"][0]["verified"] = {"commit": "0" * 40, "at": "2026-01-01", "level": "Observado"}
        (self.root / "docs/.manifiesto-docs.json").write_text(json.dumps(data), encoding="utf-8")
        code, docs = self.statuses()
        self.assertEqual(docs["arquitectura"]["status"], "no-verificable")

    def test_analysis_is_read_only(self):
        run("check_drift.py", str(self.root), "--mark-verified", "all")
        git(self.root, "commit", "-qam", "baseline")
        (self.root / "src/ui/pantalla.tsx").write_text("cambio local\n", encoding="utf-8")
        before = snapshot(self.root)
        run("check_drift.py", str(self.root))
        run("check_drift.py", str(self.root), "--json")
        self.assertEqual(before, snapshot(self.root))   # includes .git/index


class WithoutGit(DriftBase):
    def setUp(self):
        super().setUp()
        self.make(with_git=False)

    def test_fingerprint_baseline_without_git(self):
        r = run("check_drift.py", str(self.root), "--mark-verified", "all")
        self.assertEqual(r.returncode, 0, r.stderr)
        code, docs = self.statuses()
        self.assertEqual(code, 0, docs)
        (self.root / "src/core/motor.ts").write_text("cambio\n", encoding="utf-8")
        (self.root / "src/core/nuevo.ts").write_text("nuevo\n", encoding="utf-8")
        (self.root / "src/core/viejo.ts").unlink()
        code, docs = self.statuses()
        kinds = {c["status"] for c in docs["arquitectura"]["changes"]}
        self.assertEqual(kinds, {"modified", "added", "deleted"})

    def test_missing_and_invalid_manifest(self):
        (self.root / "docs/.manifiesto-docs.json").unlink()
        r = run("check_drift.py", str(self.root))
        self.assertEqual(r.returncode, 2)
        self.assertIn("baseline", r.stderr)
        (self.root / "docs/.manifiesto-docs.json").write_text(json.dumps({"documents": [{"id": "x", "path": "a.md", "sources": ["../fuera/**"]}]}), encoding="utf-8")
        code, data = run_json("check_drift.py", str(self.root))
        self.assertEqual(data["documents"][0]["status"], "no-verificable")


if __name__ == "__main__":
    unittest.main()
