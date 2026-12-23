"""cost_report.py: tokens, calls, context, tools and reads by phase, document and agent, from transcripts."""
from __future__ import annotations

import json
import os
import re
import time
import unittest
from unittest import mock
from pathlib import Path

from helpers import ProjectCase, run, run_json

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "transcript" / "s.jsonl"


def msg(mid: str, out: int, new: int = 100, cache: int = 1000, model: str = "m-a", **extra) -> dict:
    e = {"type": "assistant", "message": {"id": mid, "model": model, "usage": {
        "input_tokens": new, "cache_creation_input_tokens": 0, "cache_read_input_tokens": cache,
        "output_tokens": out}}}
    e.update(extra)
    return e


def tool(mid: str, name: str, out: int, tid: str | None = None, **inp) -> dict:
    e = msg(mid, out)
    e["message"]["content"] = [{"type": "tool_use", "id": tid or "t" + mid, "name": name, "input": inp}]
    return e


def user(text) -> dict:
    return {"type": "user", "message": {"content": text}}


def result(tid: str, text: str) -> dict:
    return user([{"type": "tool_result", "tool_use_id": tid, "content": text}])


class Cost(ProjectCase):
    def lines(self, rel: str, entries: list[dict]) -> None:
        self.files({rel: "".join(json.dumps(e) + "\n" for e in entries)})

    def agent(self, name: str, desc: str, entries: list[dict]) -> None:
        self.lines(f"s/subagents/agent-{name}.jsonl", entries)
        self.files({f"s/subagents/agent-{name}.meta.json": json.dumps({"description": desc})})

    def report(self, *extra: str) -> dict:
        code, data = run_json("cost_report.py", str(self.root / "s.jsonl"), *extra)
        self.assertEqual(code, 0)
        return data

    def test_tokens_apart_streaming_once_inherited_and_synthetic_skipped(self):
        self.lines("s.jsonl", [
            msg("o1", 500, forkedFrom={"sessionId": "origin"}),            # copied from the origin session
            msg("m1", 10), msg("m1", 10),                                   # streaming repeat: one call
            msg("m2", 0, new=0, cache=0, model="<synthetic>"),
            {"type": "assistant", "message": {"id": "m3", "model": "m-a", "usage": {
                "input_tokens": 3, "cache_creation_input_tokens": 40, "cache_read_input_tokens": 900,
                "output_tokens": 7}}}])
        d = self.report()
        t = d["totals"]
        self.assertEqual((t["calls"], t["input"], t["cache_creation"], t["cache_read"], t["output"]),
                         (2, 103, 40, 1900, 17))
        self.assertEqual(t["new_input"], 143)
        self.assertEqual(d["coverage"]["inherited_entries"], 1)
        self.assertEqual(d["coverage"]["synthetic_entries"], 1)
        self.assertEqual(self.report("--include-inherited")["totals"]["output"], 517)

    def test_final_usage_of_a_streamed_message_is_kept(self):
        self.lines("s.jsonl", [msg("m1", 4), msg("m1", 30)])
        self.assertEqual(self.report()["totals"]["output"], 30)

    def test_two_sessions_sharing_a_subagent_count_it_once(self):
        self.lines("s.jsonl", [msg("m1", 1)])
        self.lines("b.jsonl", [msg("b1", 2)])
        for s in ("s", "b"):
            self.lines(f"{s}/subagents/agent-x.jsonl", [user("Redacta"), msg("x1", 50)])
            self.files({f"{s}/subagents/agent-x.meta.json": json.dumps({"description": "Redactar manual"})})
        code, d = run_json("cost_report.py", str(self.root / "s.jsonl"), str(self.root / "b.jsonl"))
        self.assertEqual(d["totals"]["output"], 53)
        self.assertEqual(d["coverage"]["duplicate_agents"], 1)

    def test_phases_resume_and_explicit_tags(self):
        self.lines("s.jsonl", [msg("m1", 10)])
        self.agent("a", "Redactar manual de usuario", [
            user("Redacta el manual y devuelve la lista de la que parte el revisor"), msg("a1", 100),
            user("This session is being continued … revisor …"), msg("a2", 50),
            user("Un revisor independiente revisó: aplica sus hallazgos"), msg("a3", 20)])
        self.agent("b", "Revisar manual", [user("Revisa"), msg("b1", 30)])
        self.agent("c", "[pd:explore:data] Paquete de datos", [user("x"), msg("c1", 7)])
        self.agent("d", "Something else", [user("x"), msg("d1", 3)])
        self.agent("e", "Independent claim review of manual", [user("x"), msg("e1", 40)])
        d = self.report()
        p = d["by_phase"]
        self.assertEqual(p["writing"]["output"], 150)        # the brief and the summary are not resumes
        self.assertEqual(p["correction"]["output"], 20)
        self.assertEqual(p["review"]["output"], 70)
        self.assertEqual(p["exploration"]["output"], 7)
        self.assertEqual(p["unknown"]["output"], 3)          # no guessing: unknown stays unknown
        self.assertEqual(d["by_document"]["data"]["output"], 7)
        self.assertEqual(d["phase_sources"]["explicit"]["output"], 7)
        self.assertEqual(d["resumes"], 1)

    def test_main_session_phase_by_tools(self):
        self.lines("s.jsonl", [
            tool("m0", "Grep", 2, pattern="x"),                                           # before any agent
            tool("m1", "Edit", 5, file_path="C:\\p\\docs\\10-usuario\\MANUAL-DE-USUARIO.md"),
            tool("m2", "Agent", 7, description="Revisar afirmaciones del manual"),
            tool("m3", "Edit", 11, file_path="/p/docs/10-usuario/MANUAL-DE-USUARIO.md"),
            msg("m3", 11),                                                                # streamed repeat
            tool("m4", "Edit", 13, file_path="/p/docs/_sidebar.md"),
            tool("m5", "Read", 17, file_path="/p/src/a.py")])
        d = self.report()
        p = d["by_phase"]
        self.assertEqual(p["exploration"]["output"], 2)
        self.assertEqual(p["writing"]["output"], 5)
        self.assertEqual(p["correction"]["output"], 11)
        self.assertEqual(p["integration"]["output"], 13)
        self.assertEqual(p["coordination"]["output"], 7 + 17)                             # reading after launching
        self.assertEqual(d["by_document"]["manual"]["output"], 16)
        self.assertEqual(d["per_deliverable"]["deliverables"], 1)
        self.assertEqual(d["per_deliverable"]["values"]["output"], 2 + 5 + 7 + 11 + 13 + 17)

    def test_context_tools_reads_and_reports(self):
        self.lines("s.jsonl", [
            tool("m1", "Agent", 1, tid="ta", description="Redactar manual"),
            result("ta", "r" * 300),
            user("<task-notification>done: /tmp/run/w.json</task-notification>")])
        self.agent("w", "Redactar manual", [
            user("brief"),
            tool("w1", "Read", 1, tid="r1", file_path="/p/a.py"), result("r1", "x" * 1000),
            tool("w2", "Read", 1, tid="r2", file_path="/p/a.py"), result("r2", "x" * 1000),
            tool("w3", "Bash", 1, tid="b1", command="grep -n x"), result("b1", "y" * 50)])
        self.agent("v", "Revisar manual", [user("x"), tool("v1", "Read", 1, file_path="/p/a.py")])
        d = self.report()
        self.assertEqual(d["context"]["max"], 1100)
        self.assertEqual(d["tools"]["Read"], {"calls": 3, "result_chars": 2000})
        self.assertEqual(d["tools"]["Bash"]["calls"], 1)
        self.assertEqual(d["reads"]["repeated_reads"], 1)
        self.assertEqual(d["reads"]["read_by_several_agents"], [{"file": "/p/a.py", "agents": 2}])
        self.assertGreaterEqual(d["reports_to_main_chars"], 300 + 40)
        w = next(a for a in d["agents"] if a["key"] == "agent-w")
        self.assertEqual((w["calls"], w["tool_calls"], w["result_chars"]), (3, 3, 2050))

    def test_bulk_results_and_documents_written_by_shell(self):
        self.lines("s.jsonl", [msg("m1", 1)])
        self.agent("w", "[pd:write:data] Diccionario", [
            user("brief"),
            tool("w1", "Bash", 1, tid="b1", command="cd /p; cat src/a.ts src/b.ts | head -c 29500"),
            result("b1", "x" * 29_000),
            tool("w2", "Bash", 1, tid="b2", command="grep -n x src"), result("b2", "y" * 200),
            tool("w3", "Bash", 1, tid="b3", command="cat > docs/PLAN-DE-PRUEBAS.md <<'EOF'\n# Plan\nEOF"),
            result("b3", ""),
            tool("w4", "Bash", 1, tid="b4", command="python - <<'E'\np='docs/DICCIONARIO-DE-DATOS.md'\n"
                                                    "t=open(p).read()\nopen(p,'w').write(t)\nE"), result("b4", ""),
            tool("w5", "Bash", 1, tid="b5", command="sed -i 's/a/b/' docs/.inventario-manual.md "
                                                    "node_modules/x/docs/guide.md"), result("b5", ""),
            tool("w6", "Bash", 1, tid="b6", command="cat docs/ARQUITECTURA.md > /tmp/copia.md"), result("b6", ""),
            tool("w7", "PowerShell", 1, tid="b7", command="Set-Content -Path docs\\MANUAL.md -Value $t"),
            result("b7", "")])
        d = self.report()
        b = d["bulk_results"]
        self.assertEqual((b["count"], b["chars"], b["results"]), (1, 29_000, 7))
        w = next(a for a in d["agents"] if a["key"] == "agent-w")
        self.assertEqual((w["bulk_results"], w["bulk_chars"]), (1, 29_000))
        self.assertEqual(d["per_deliverable"]["documents"],
                         ["diccionario-de-datos.md", "manual.md", "plan-de-pruebas.md"])
        self.assertIn("Bulk results (over 15 k chars): 1 of 7", run("cost_report.py", str(self.root / "s.jsonl")).stdout)

    def test_weighted_cost_and_deliverables(self):
        self.lines("s.jsonl", [msg("m1", 1_000_000, new=1_000_000, cache=1_000_000)])
        self.files({"rates.json": json.dumps({"m-a": {"input": 3, "cache_write": 3.75, "cache_read": 0.3,
                                                      "output": 15}})})
        d = self.report("--rates", str(self.root / "rates.json"), "--deliverables", "2")
        self.assertEqual(d["cost"]["total"], 18.3)
        self.assertEqual(d["per_deliverable"]["values"]["weighted_cost"], 9.15)
        self.assertEqual(d["per_deliverable"]["values"]["output"], 500_000)

    def test_latest_finds_the_newest_session_of_a_project(self):
        project = self.root / "mi proyecto"
        project.mkdir()
        folder = self.root / "cfg" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(project.resolve()))
        folder.mkdir(parents=True)
        (folder / "vieja.jsonl").write_text(json.dumps(msg("m1", 5)) + "\n", encoding="utf-8")
        nueva = folder / "nueva.jsonl"
        nueva.write_text(json.dumps(msg("m2", 77)) + "\n", encoding="utf-8")
        os.utime(folder / "vieja.jsonl", (time.time() - 60, time.time() - 60))
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.root / "cfg")}):
            code, data = run_json("cost_report.py", "--latest", str(project))
            self.assertEqual(code, 0)
            self.assertEqual(data["totals"]["output"], 77)
            self.assertEqual(run("cost_report.py", "--latest", str(self.root)).returncode, 2)

    def test_anonymized_real_sample(self):
        """A slice of a real branched session (content removed): the counts match an independent tally."""
        code, d = run_json("cost_report.py", str(FIXTURE))
        self.assertEqual(code, 0)
        seen = {}
        for f in [FIXTURE, *FIXTURE.with_suffix("").joinpath("subagents").glob("*.jsonl")]:
            for line in f.read_text(encoding="utf-8").splitlines():
                e = json.loads(line)
                if e["type"] == "assistant" and not e.get("forkedFrom") and e["message"]["model"] != "<synthetic>":
                    seen[e["message"]["id"]] = e["message"]["usage"]
        self.assertEqual(d["totals"]["calls"], len(seen))
        for k, u in (("output", "output_tokens"), ("cache_read", "cache_read_input_tokens"),
                     ("cache_creation", "cache_creation_input_tokens")):
            self.assertEqual(d["totals"][k], sum(v[u] for v in seen.values()))
        self.assertGreater(d["coverage"]["inherited_entries"], 0)
        self.assertGreater(d["coverage"]["streaming_repeats"], 0)

    def test_compare_two_runs_against_the_targets(self):
        self.lines("s.jsonl", [msg("m1", 100, new=1000, cache=10_000), msg("m2", 100, new=1000, cache=10_000)])
        run("cost_report.py", str(self.root / "s.jsonl"), "--json", str(self.root / "a.json"), "--deliverables", "1")
        self.lines("s.jsonl", [msg("m1", 40, new=300, cache=2_000)])
        run("cost_report.py", str(self.root / "s.jsonl"), "--json", str(self.root / "b.json"), "--deliverables", "1")
        out = run("cost_report.py", "--compare", str(self.root / "a.json"), str(self.root / "b.json")).stdout
        self.assertIn("| Cache read | 20 k | 2 k | 90 % | 70 % (met) |", out)
        self.assertIn("| Output | 200 | 40 | 80 % | 50 % (met) |", out)
        self.assertIn("| New input (incl. cache creation) | 2 k | 300 | 85 % |", out)
        self.files({"bad.json": "{}"})
        self.assertEqual(run("cost_report.py", "--compare", str(self.root / "bad.json"),
                             str(self.root / "b.json")).returncode, 2)

    def test_text_report_and_missing_transcript(self):
        self.lines("s.jsonl", [msg("m1", 1)])
        out = run("cost_report.py", str(self.root / "s.jsonl")).stdout
        self.assertIn("Context per call", out)
        self.assertIn("Secondary: correction share", out)
        self.assertEqual(run("cost_report.py", str(self.root / "nada.jsonl")).returncode, 2)


if __name__ == "__main__":
    unittest.main()
