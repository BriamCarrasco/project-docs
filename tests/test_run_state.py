"""run_state.py: run manifest, tasks, budgets, checkpoints, resume and the budget hook."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest

from helpers import SCRIPTS, ProjectCase, run


def msg(mid: str, out: int, cache: int = 1000) -> dict:
    return {"type": "assistant", "message": {"id": mid, "model": "m-a", "usage": {
        "input_tokens": 10, "cache_creation_input_tokens": 0, "cache_read_input_tokens": cache,
        "output_tokens": out}}}


class RunState(ProjectCase):
    def setUp(self) -> None:
        super().setUp()
        self.files({"lib/a.py": "x = 1\n", "docs/M.md": "# M\n"})
        self.run_dir = self.root.parent / "run"

    def rs(self, *args: str):
        return run("run_state.py", *args)

    def init(self, *extra: str):
        r = self.rs("init", str(self.run_dir), "--root", str(self.root), "--docs", "manual,api", *extra)
        self.assertEqual(r.returncode, 0, r.stderr)

    def manifest(self) -> dict:
        return json.loads((self.run_dir / "run.json").read_text(encoding="utf-8"))

    def test_estimate_scales_with_documents_and_says_it_is_an_estimate(self):
        one = self.rs("estimate", "--root", str(self.root), "--docs", "api").stdout
        two = self.rs("estimate", "--root", str(self.root), "--docs", "api,manual").stdout
        self.assertIn("not a measurement", one)
        self.assertIn("| manual | 20 |", two)
        self.assertNotIn("manual", one)

    def test_unknown_document_ids_are_refused_with_a_suggestion(self):
        r = self.rs("estimate", "--root", str(self.root), "--docs", "manual,backup")
        self.assertEqual(r.returncode, 2)
        self.assertIn("did you mean 'backups'", r.stderr)
        self.assertEqual(self.rs("estimate", "--root", str(self.root), "--docs", "api", "--large", "srss").returncode, 2)
        self.init()
        self.assertEqual(self.rs("task", str(self.run_dir), "--id", "w", "--doc", "manuall").returncode, 2)
        self.assertEqual(self.rs("task", str(self.run_dir), "--id", "w", "--doc", "permissions,data").returncode, 0)

    def test_init_records_scope_snapshot_and_budget_outside_the_project(self):
        self.files({"../budget.json": json.dumps({"run": {"calls": 40}, "doc": {"api": {"output": 9}}})})
        self.init("--budget-file", str(self.root.parent / "budget.json"))
        m = self.manifest()
        self.assertEqual(m["docs"], ["manual", "api"])
        self.assertEqual(m["budget"]["run"]["calls"], 40)
        self.assertEqual(m["budget"]["doc"]["api"]["output"], 9)
        self.assertEqual(m["budget"]["nature"], "estimate")
        self.assertIn("skill_version", m)
        self.assertEqual(self.rs("init", str(self.root / "run"), "--root", str(self.root), "--docs", "api")
                         .returncode, 2)                                     # never inside the project
        self.assertEqual(self.rs("init", str(self.run_dir), "--root", str(self.root), "--docs", "api").returncode, 2)

    def test_verified_is_refused_while_incomplete(self):
        self.init()
        self.rs("task", str(self.run_dir), "--id", "srs", "--doc", "srs", "--phase", "writing")
        r = self.rs("task", str(self.run_dir), "--id", "w", "--doc", "manual", "--phase", "writing", "--status",
                    "done", "--outputs", "docs/M.md", "--deps", "srs", "--pending", "sección 4 sin escribir")
        self.assertEqual(r.returncode, 0, r.stderr)
        no = self.rs("task", str(self.run_dir), "--id", "w", "--status", "verified")
        self.assertEqual(no.returncode, 2)
        self.assertIn("pending items", no.stderr)
        self.assertIn("dependencies not done: srs", no.stderr)
        self.rs("task", str(self.run_dir), "--id", "w", "--pending", "")
        self.rs("task", str(self.run_dir), "--id", "srs", "--status", "done")
        self.files({"docs/M.md": "# M cambiado\n"})
        no = self.rs("task", str(self.run_dir), "--id", "w", "--status", "verified")
        self.assertIn("outputs changed", no.stderr)
        self.rs("task", str(self.run_dir), "--id", "w", "--outputs", "docs/M.md")
        self.assertEqual(self.rs("task", str(self.run_dir), "--id", "w", "--status", "verified").returncode, 0)
        self.assertEqual(self.rs("task", str(self.run_dir), "--id", "w", "--phase", "nada").returncode, 2)

    def test_status_resumes_from_disk(self):
        self.init()
        self.rs("task", str(self.run_dir), "--id", "datos", "--status", "done", "--outputs", "docs/M.md")
        self.rs("task", str(self.run_dir), "--id", "srs", "--deps", "datos")
        self.rs("task", str(self.run_dir), "--id", "plan", "--deps", "srs")
        self.files({"docs/M.md": "# editado fuera\n"})
        d = json.loads(self.rs("status", str(self.run_dir), "--json").stdout)
        self.assertEqual(d["ready"], ["srs"])
        self.assertEqual(d["tasks"]["done"], ["datos"])
        self.assertIn("datos", d["outputs_changed"])
        self.assertEqual(self.rs("status", str(self.root.parent / "nada")).returncode, 2)

    def test_checkpoint_against_budgets_and_hook(self):
        self.files({"../budget.json": json.dumps({"run": {"calls": 2, "output": 1000, "new_input": 10 ** 9,
                                                          "cache_read": 10 ** 9}})})
        self.init("--budget-file", str(self.root.parent / "budget.json"))
        session = self.root.parent / "s.jsonl"
        session.write_text(json.dumps(msg("a", 5)) + "\n", encoding="utf-8")
        self.assertEqual(self.rs("checkpoint", str(self.run_dir), str(session)).returncode, 0)

        def hook(tool: str, extra_env: dict | None = None):
            env = dict(os.environ, PYTHONIOENCODING="utf-8", PD_RUN_DIR=str(self.run_dir), **(extra_env or {}))
            ev = json.dumps({"tool_name": tool, "transcript_path": str(session)})
            return subprocess.run([sys.executable, str(SCRIPTS / "run_state.py"), "hook"], input=ev, text=True,
                                  capture_output=True, env=env, timeout=60)
        self.assertEqual(hook("Agent").returncode, 0)
        session.write_text("".join(json.dumps(msg(i, 5)) + "\n" for i in "abc"), encoding="utf-8")
        r = self.rs("checkpoint", str(self.run_dir), str(session))
        self.assertEqual(r.returncode, 1)
        self.assertIn("EXHAUSTED run run calls: 3 of 2", r.stdout)
        self.assertEqual(self.manifest()["exhausted"], ["run:run:calls"])
        self.assertEqual(self.rs("status", str(self.run_dir)).returncode, 1)
        no = self.rs("task", str(self.run_dir), "--id", "w", "--status", "verified")
        self.assertIn("budget is exhausted", no.stderr)
        blocked = hook("Agent")
        self.assertEqual(blocked.returncode, 2)
        self.assertIn("budget is exhausted", blocked.stderr)
        self.assertEqual(hook("Read").returncode, 0)                      # only agent launches, by default
        self.assertEqual(hook("Read", {"PD_HOOK_ALL": "1"}).returncode, 2)
        env = dict(os.environ, PD_RUN_DIR=str(self.root.parent / "nada"))
        bad = subprocess.run([sys.executable, str(SCRIPTS / "run_state.py"), "hook"], input='{"tool_name":"Agent"}',
                             text=True, capture_output=True, env=env, timeout=60)
        self.assertEqual(bad.returncode, 0)                                # a broken hook never blocks the session


if __name__ == "__main__":
    unittest.main()
