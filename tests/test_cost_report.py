"""cost_report.py: tokens by stage from a session transcript and its subagents."""
from __future__ import annotations

import json
import unittest

from helpers import ProjectCase, run, run_json


def msg(mid: str, out: int, new: int = 100, cache: int = 1000) -> dict:
    return {"type": "assistant", "message": {"id": mid, "usage": {"input_tokens": new, "cache_creation_input_tokens": 0,
                                                                  "cache_read_input_tokens": cache, "output_tokens": out}}}


def user(text: str) -> dict:
    return {"type": "user", "message": {"content": text}}


class Cost(ProjectCase):
    def lines(self, rel: str, entries: list[dict]) -> None:
        self.files({rel: "".join(json.dumps(e) + "\n" for e in entries)})

    def test_stages_resume_and_duplicates(self):
        self.lines("s.jsonl", [msg("m1", 10), msg("m1", 10)])                      # streaming repeat counts once
        self.lines("s/subagents/agent-a.jsonl", [user("Redacta el manual"), msg("a1", 100),
                                                 user("This session is being continued … revisor …"), msg("a2", 50),
                                                 user("Un revisor independiente revisó: aplica sus hallazgos"), msg("a3", 20)])
        self.files({"s/subagents/agent-a.meta.json": json.dumps({"description": "Redactar manual de usuario"}),
                    "s/subagents/agent-b.meta.json": json.dumps({"description": "Revisar manual"})})
        self.lines("s/subagents/agent-b.jsonl", [user("Revisa"), msg("b1", 30)])
        code, data = run_json("cost_report.py", str(self.root / "s.jsonl"))
        self.assertEqual(code, 0)
        t = data["totals"]
        self.assertEqual(t["coordination"][2], 10)
        self.assertEqual(t["writing"][2], 150)      # the context summary does not start the correction stage
        self.assertEqual(t["correction"][2], 20)
        self.assertEqual(t["review"][2], 30)

    def test_brief_that_mentions_the_reviewer_is_still_writing(self):
        self.lines("s.jsonl", [msg("m1", 1)])
        self.lines("s/subagents/agent-w.jsonl", [user("Redacta el manual y devuelve la lista de la que parte el revisor"),
                                                 msg("w1", 100)])
        self.files({"s/subagents/agent-w.meta.json": json.dumps({"description": "Redactar manual"})})
        t = run_json("cost_report.py", str(self.root / "s.jsonl"))[1]["totals"]
        self.assertEqual(t["writing"][2], 100)
        self.assertEqual(t["correction"][2], 0)

    def test_missing_transcript_exits_2(self):
        self.assertEqual(run("cost_report.py", str(self.root / "nada.jsonl")).returncode, 2)


if __name__ == "__main__":
    unittest.main()
