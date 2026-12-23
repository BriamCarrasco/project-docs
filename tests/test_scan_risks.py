"""scan_risks.py: the patterns that become false claims, found before writing; read-only."""
from __future__ import annotations

import unittest

from helpers import ProjectCase, run, snapshot


class Risks(ProjectCase):
    def setUp(self):
        super().setUp()
        self.files({
            "src/errores.ts": "export const soloEnRemoto = (q: string) => { throw new ErrorApi(501, q); };\n",
            "src/fuente-memoria.ts": "export const fuente = {\n  renombrar: (id: string) => {\n    return id;\n  },\n};\n",
            "src/fuente-remota.ts": "export const fuente = {\n  renombrar: (id: string) => {\n    soloEnRemoto('no');\n  },\n};\n",
            "src/mov.ts": "export const registrar = () => {\n  const id = randomUUID();\n  return { origin: 'OP ' + id };\n};\n",
            "src/personas.ts": "export const suyos = (l, nombre) => l.filter(p => p.responsable === nombre);\n"
                               "export const modo = f => f.nombre === 'remoto';\n",
            "src/respaldo.ts": "export const restaurar = async tx => { await tx.delete(usuarios); };\n",
            "src/config.ts": "const env = process.env;\nexport const c = { puerto: Number(env.PORT) || 8080, seg: env.COOKIE_SECURE === '1' };\n",
            "compose.yml": "services:\n  app:\n    environment:\n      PORT: 3000\n      COOKIE_SECURE: ${COOKIE_SECURE:-1}\n",
            ".env.ejemplo": "PORT=3000\n",
            "src/mov.test.ts": "const id = randomUUID(); // origin\n",
        })

    def test_finds_each_pattern_and_changes_nothing(self):
        before = snapshot(self.root)
        r = run("scan_risks.py", str(self.root))
        self.assertEqual(r.returncode, 0, r.stderr)
        out = r.stdout
        self.assertIn("`renombrar` — src/fuente-remota.ts:3 (via `soloEnRemoto`)", out)
        self.assertIn("other implementations: src/fuente-memoria.ts:2", out)
        self.assertIn("src/mov.ts:2", out)
        self.assertNotIn("mov.test.ts", out)
        self.assertIn("src/personas.ts:1", out)
        self.assertNotIn("src/personas.ts:2", out)          # comparing with a literal is not a rename risk
        self.assertIn("src/respaldo.ts:1 in `restaurar`", out)
        self.assertRegex(out, r"`PORT` \| 8080 .*\| 3000 .*DIFFERS")
        self.assertIn("only when === '1'", out)
        self.assertRegex(out, r"`COOKIE_SECURE` .*not in example")
        self.assertEqual(snapshot(self.root), before)

    def test_sections_filter_and_bad_key(self):
        r = run("scan_risks.py", str(self.root), "--sections", "retry-keys")
        self.assertIn("[retry-keys]", r.stdout)
        self.assertNotIn("[env-defaults]", r.stdout)
        self.assertEqual(run("scan_risks.py", str(self.root), "--sections", "nada").returncode, 2)



class NotBehavior(ProjectCase):
    def test_comments_docstrings_and_patterns_are_not_findings(self):
        linter = ('"""Finds handlers that answer 501 and uuid4() next to an origin key; PORT) || 8080."""\n'
                  'import re\n'
                  'NOT_IMPL = re.compile(r"501|NotImplemented|"\n'
                  '                      r"uuid4|origin")\n\n\n'
                  'def not_implemented(lines):\n'
                  '    # a handler that throws 501 is reported\n'
                  '    return [x for x in lines if NOT_IMPL.search(x)]\n\n\n'
                  'def main():\n    return not_implemented([])\n')
        api = ('def exportar(req):\n    raise NotImplementedError("solo en la versión web")\n\n\n'
               'def guardar(req, origin):\n    op = uuid.uuid4()\n    return origin, op\n')
        sql = "-- returns 501 when missing\nselect 1;\n"
        js = "function f(n) {\n  --n;\n  /* 501 here\n     NotImplemented */\n  return n;\n}\n"
        self.files({"tools/linter.py": linter, "app/api.py": api, "db/q.sql": sql, "web/f.js": js})
        out = run("scan_risks.py", str(self.root)).stdout
        self.assertIn("`exportar` — app/api.py:2", out)
        self.assertIn("app/api.py:6", out)                               # a real uuid4 next to an origin
        for noise in ("tools/linter.py", "db/q.sql", "web/f.js", "8080"):
            self.assertNotIn(noise, out)


class RouteHandlers(ProjectCase):
    def test_anonymous_route_handler_and_wrapped_env_default(self):
        self.files({
            "server/exportar.ts": ('exportar.get("/csv", auth, (_req, res) => {\n  res.send("ok");\n});\n\n'
                                   'exportar.get("/pdf", auth, (_req, res) => {\n'
                                   '  res.status(501).json({ error: "no" });\n});\n'),
            "server/config.ts": "export const port = Number(process.env.PORT) || 4000;\n"
                                "export const workers = parseInt(process.env.WORKERS, 10) || 2;\n",
            ".env.example": "PORT=3000\nWORKERS=2\n",
        })
        out = run("scan_risks.py", str(self.root)).stdout
        self.assertIn("`GET /pdf` — server/exportar.ts:6", out)
        self.assertNotIn("GET /csv", out)
        self.assertRegex(out, r"`PORT` \| 4000 \(server/config.ts:1\) \| — \| 3000")
        self.assertIn("2 (server/config.ts:2)", out)


class TypedLanguages(ProjectCase):
    """Java, Kotlin and Dart methods are recognized, and generated code is skipped."""

    def setUp(self):
        super().setUp()
        self.files({
            "src/main/java/a/RemoteSource.java": "public class RemoteSource {\n    @Override\n"
                "    public ResponseEntity<Void> rename(String id) {\n"
                "        return ResponseEntity.status(HttpStatus.NOT_IMPLEMENTED).build();\n    }\n}\n",
            "src/main/java/a/MemorySource.java": "public class MemorySource {\n    @Override\n"
                "    public ResponseEntity<Void> rename(String id) {\n        return ResponseEntity.ok().build();\n    }\n}\n",
            "lib/transfer.dart": "class Transfer {\n  Future<void> importProgress(Db db) async {\n"
                "    await db.delete(db.positions).go();\n    await into(progress).insertOnConflictUpdate(row);\n  }\n}\n",
            "lib/db.g.dart": "bool eq(o) => o.name == this.name;\n",
            "android/Main.kt": "class Main {\n  fun handle(call: Call) {\n    when (call.method) {\n"
                "      \"x\" -> TODO(\"not yet\")\n    }\n  }\n}\n",
        })

    def test_methods_not_implemented_destructive_and_generated(self):
        out = run("scan_risks.py", str(self.root)).stdout
        self.assertIn("`rename` — src/main/java/a/RemoteSource.java:4", out)
        self.assertIn("other implementations: src/main/java/a/MemorySource.java:3", out)
        self.assertIn("lib/transfer.dart:3 in `importProgress`", out)
        self.assertIn("lib/transfer.dart:4 in `importProgress`", out)      # an upsert overwrites local data
        self.assertIn("`handle` — android/Main.kt:4", out)
        self.assertNotIn("`when`", out)
        self.assertNotIn("db.g.dart", out)


if __name__ == "__main__":
    unittest.main()
