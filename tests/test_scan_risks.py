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
            "src/mov.ts": "export const registrar = () => {\n  const id = randomUUID();\n  return { origin: 'CTL ' + id };\n};\n",
            "src/personas.ts": "export const suyos = (l, nombre) => l.filter(p => p.responsable === nombre);\n"
                               "export const modo = f => f.nombre === 'odoo';\n",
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


if __name__ == "__main__":
    unittest.main()
