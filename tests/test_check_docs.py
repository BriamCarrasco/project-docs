"""check_docs.py: P0-01 (NameError), P0-02 (inventories), P0-04 (links, fences, commands, secrets, CLI)."""
from __future__ import annotations

import os
import unittest

from helpers import FAKE_GITHUB_TOKEN, ProjectCase, run, run_json, snapshot

MANUAL = """# Manual de usuario

## 1. Introducción

Texto.

## 2. Borrar datos

Pulsa **Borrar todo** para borrar los registros.

### 2.1. Iniciar sesión

Escribe tu correo.
"""


def inventory(*items: str, total: int | None = None) -> str:
    head = f"# Inventario\n\nTotal: {total if total is not None else len(items)} elementos.\n\n"
    return head + "\n".join(items) + "\n"


class Pending(ProjectCase):
    def test_pending_warns_and_does_not_crash(self):
        """AC-01: 'Pendiente de confirmar' gives the warning, not a NameError."""
        self.files({"docs/guia.md": "# Guía\n\n## Uso\n\n> ⚠️ Pendiente de confirmar: el horario (responde: TI).\n"})
        r = run("check_docs.py", str(self.root))
        self.assertNotIn("Traceback", r.stderr)
        self.assertNotIn("NameError", r.stderr)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("pendiente de confirmar", r.stdout)

    def test_todo_without_owner_has_its_own_code(self):
        self.files({"docs/guia.md": "# Guía\n\n## Uso\n\nTODO: el horario de soporte.\n\n"
                                    "TODO: la URL de producción — responde: TI\n"})
        code, data = run_json("check_docs.py", str(self.root))
        self.assertEqual(code, 0, data["errors"])
        codes = [w["code"] for w in data["warnings"]]
        self.assertEqual(codes.count("todo-no-owner"), 1, data["warnings"])
        self.assertEqual(codes.count("todo"), 1, data["warnings"])

    def test_mentions_of_markers_are_not_markers(self):
        self.files({"docs/README.md": "# Docs\n\n## Cómo leer\n\nLo abierto se marca con `TODO` o con \"Pendiente de confirmar\".\n\n"
                                      "La duda queda pendiente de confirmar en §3.\n\n"
                                      "> ⚠️ Pendiente de confirmar: el horario (responde: TI).\n\n"
                                      "| Clave | `TODO: confirmar quién la custodia — responde: mantenedor` |\n"})
        code, data = run_json("check_docs.py", str(self.root))
        self.assertEqual(code, 0, data["errors"])
        found = [(w["code"], w["line"]) for w in data["warnings"] if w["code"].startswith(("todo", "pending"))]
        self.assertEqual(found, [("pending", 9), ("todo", 11)], data["warnings"])

    def test_inferred_claims_and_assumption_sections_warn(self):
        self.files({"docs/guia.md": "# Guía\n\n## Uso\n\nLa base vive en la carpeta de datos (*Inferido*).\n\n"
                                    "Lo hemos inferido del código, en minúscula no cuenta.\n\n"
                                    "Niveles: Verificado, Observado, Confirmado, Inferido o No verificable.\n\n"
                                    "## 10. Supuestos sin confirmar\n\nTexto.\n",
                    "docs/01-requisitos/SRS.md": "# SRS\n\n### 2.6. Supuestos y dependencias\n\nTexto.\n"})
        code, data = run_json("check_docs.py", str(self.root))
        self.assertEqual(code, 0, data["errors"])
        inferred = [w for w in data["warnings"] if w["code"] == "inferred"]
        sections = [w for w in data["warnings"] if w["code"] == "assumptions-section"]
        self.assertEqual([w["line"] for w in inferred], [5], inferred)
        self.assertEqual(len(sections), 1, sections)
        self.assertIn("guia.md", sections[0]["file"])

    def test_pending_inside_inventory_is_not_warned(self):
        self.files({"docs/10-usuario/MANUAL.md": MANUAL, "src/a.ts": "x\n",
                    "docs/10-usuario/.inventario-manual.md": inventory(
                        "- [x] Borrar — `src/a.ts` → [§2](MANUAL.md#2-borrar-datos) Pendiente de confirmar en otra versión")})
        r = run("check_docs.py", str(self.root))
        self.assertNotIn("pendiente de confirmar —", r.stdout)


class Inventories(ProjectCase):
    def setUp(self):
        super().setUp()
        self.files({"docs/10-usuario/MANUAL-DE-USUARIO.md": MANUAL, "src/app.ts": "line1\nline2\nexport function borrarTodo() {}\n",
                    "Makefile": "build:\n\techo ok\n"})

    def inv(self, *items, total=None):
        self.files({"docs/10-usuario/.inventario-manual.md": inventory(*items, total=total)})
        return run_json("check_docs.py", str(self.root))

    def test_valid_coverage_is_complete(self):
        code, data = self.inv("- [x] Botón **Borrar todo** — `src/app.ts` → [§2](MANUAL-DE-USUARIO.md#2-borrar-datos)")
        self.assertEqual(code, 0, data["errors"])
        self.assertEqual(data["coverage"][0]["status"], "COMPLETE")
        self.assertEqual(data["coverage"][0]["covered"], 1)

    def test_reported_failure_nonexistent_source_and_no_anchor(self):
        """The case from the review: it used to report 1/1 COMPLETE."""
        code, data = self.inv("- [x] Borrar todo — `src/no-existe.ts` → [Manual](MANUAL-DE-USUARIO.md)")
        self.assertEqual(code, 1)
        self.assertEqual(data["coverage"][0]["status"], "INCOMPLETE")
        self.assertEqual(data["coverage"][0]["covered"], 0)
        codes = {e["code"] for e in data["errors"]}
        self.assertIn("inventory-bad-source", codes)
        self.assertIn("inventory-no-anchor", codes)

    def test_missing_anchor(self):
        code, data = self.inv("- [x] Borrar — `src/app.ts` → [§9](MANUAL-DE-USUARIO.md#9-no-existe)")
        self.assertEqual(code, 1)
        self.assertIn("inventory-bad-anchor", {e["code"] for e in data["errors"]})

    def test_unchecked_item(self):
        code, data = self.inv("- [ ] Borrar — `src/app.ts` → [§2](MANUAL-DE-USUARIO.md#2-borrar-datos)")
        self.assertEqual(code, 1)
        self.assertEqual(data["coverage"][0]["pending"], 1)

    def test_duplicate_id_is_error_and_apparent_duplicate_is_warning(self):
        item = "- [x] UI-001 Borrar — `src/app.ts` → [§2](MANUAL-DE-USUARIO.md#2-borrar-datos)"
        code, data = self.inv(item, item)
        self.assertIn("inventory-duplicate-id", {e["code"] for e in data["errors"]})
        self.assertIn("inventory-apparent-duplicate", {w["code"] for w in data["warnings"]})

    def test_same_text_different_actions_not_flagged_as_duplicate_id(self):
        code, data = self.inv("- [x] UI-001 Borrar — `src/app.ts` → [§2](MANUAL-DE-USUARIO.md#2-borrar-datos)",
                              "- [x] UI-002 Borrar — `src/app.ts:3` → [§2](MANUAL-DE-USUARIO.md#2-borrar-datos)")
        self.assertEqual(code, 0, data["errors"])

    def test_source_escaping_root(self):
        (self.root.parent / "fuera.ts").write_text("x", encoding="utf-8")
        code, data = self.inv("- [x] Borrar — `../fuera.ts` → [§2](MANUAL-DE-USUARIO.md#2-borrar-datos)")
        self.assertEqual(code, 1)
        self.assertTrue(any("outside the repository" in e["message"] for e in data["errors"]))

    def test_folder_and_glob_sources(self):
        code, data = self.inv("- [x] Borrar — `src/` → [§2](MANUAL-DE-USUARIO.md#2-borrar-datos)",
                              "- [x] Borrar 2 — `src/**` → [§2](MANUAL-DE-USUARIO.md#2-borrar-datos)")
        self.assertEqual(len([e for e in data["errors"] if e["code"] == "inventory-bad-source"]), 2)

    def test_file_without_extension_is_valid(self):
        code, data = self.inv("- [x] Tarea build — `Makefile` → [§2](MANUAL-DE-USUARIO.md#2-borrar-datos)")
        self.assertEqual(code, 0, data["errors"])

    def test_line_reference_bounds_and_symbol(self):
        code, data = self.inv("- [x] Borrar — `src/app.ts:3` → [§2](MANUAL-DE-USUARIO.md#2-borrar-datos)",
                              "- [x] Borrar b — `src/app.ts:2-40` → [§2](MANUAL-DE-USUARIO.md#2-borrar-datos)",
                              "- [x] Borrar c — `src/app.ts::noExiste` → [§2](MANUAL-DE-USUARIO.md#2-borrar-datos)")
        msgs = [e["message"] for e in data["errors"]]
        self.assertEqual(len(msgs), 1, msgs)
        self.assertIn("outside", msgs[0])
        self.assertIn("inventory-symbol", {w["code"] for w in data["warnings"]})

    def test_windows_style_source_path(self):
        code, data = self.inv("- [x] Borrar — `src\\app.ts` → [§2](MANUAL-DE-USUARIO.md#2-borrar-datos)")
        self.assertEqual(code, 0, data["errors"])

    def test_excluded_and_unverifiable_states(self):
        code, data = self.inv("- [-] Pantalla interna — `src/app.ts` — Excluido: solo para TI",
                              "- [-] Otra — `src/app.ts`")
        self.assertIn("inventory-exclusion-reason", {e["code"] for e in data["errors"]})
        code, data = self.inv("- [-] Pantalla interna — `src/app.ts` — Excluido: solo para TI",
                              "- [?] Impresión — `src/app.ts` — No verificable: requiere impresora")
        self.assertEqual(data["coverage"][0]["excluded"], 1)
        self.assertEqual(data["coverage"][0]["not_verifiable"], 1)
        self.assertEqual(data["coverage"][0]["status"], "INCOMPLETE")

    def test_declared_total_must_match(self):
        code, data = self.inv("- [x] Borrar — `src/app.ts` → [§2](MANUAL-DE-USUARIO.md#2-borrar-datos)", total=5)
        self.assertIn("inventory-total", {e["code"] for e in data["errors"]})
        self.assertEqual(data["coverage"][0]["status"], "INCOMPLETE")

    def test_link_to_non_doc_is_rejected(self):
        code, data = self.inv("- [x] Borrar — `src/app.ts` → [código](../../src/app.ts#x)")
        self.assertIn("inventory-bad-link", {e["code"] for e in data["errors"]})

    def test_weak_mention_is_a_warning(self):
        code, data = self.inv("- [x] Exportar a Excel — `src/app.ts` → [§2.1](MANUAL-DE-USUARIO.md#21-iniciar-sesión)")
        self.assertEqual(code, 0)
        self.assertIn("inventory-weak-mention", {w["code"] for w in data["warnings"]})


class LinksAndFences(ProjectCase):
    def test_relative_links_encoded_and_broken(self):
        self.files({"docs/01-requisitos/SRS.md": "# SRS\n\n## Alcance\n\n[ok](../02-arq/Mi%20Doc.md#contexto) [roto](../02-arq/nada.md)\n",
                    "docs/02-arq/Mi Doc.md": "# Arq\n\n## Contexto\n\nx\n"})
        code, data = run_json("check_docs.py", str(self.root))
        self.assertEqual([e["code"] for e in data["errors"]], ["broken-link"])

    def test_nested_fences_and_unclosed(self):
        nested = "# Guía\n\n## Plantilla\n\n````markdown\n```bash\nnpm run nada\n```\n````\n\nFin.\n"
        self.files({"docs/a.md": nested, "package.json": '{"scripts": {"dev": "x"}}'})
        code, data = run_json("check_docs.py", str(self.root))
        self.assertNotIn("unclosed-fence", {e["code"] for e in data["errors"]})
        self.files({"docs/a.md": "# A\n\n## B\n\n~~~\ncode\n```\n"})
        code, data = run_json("check_docs.py", str(self.root))
        self.assertIn("unclosed-fence", {e["code"] for e in data["errors"]})

    def test_docsify_anchor_rules(self):
        body = "# M\n\n## 2.1. Iniciar sesión\n\nx\n\n## Editar / borrar\n\ny\n"
        self.files({"docs/_sidebar.md": "- [M](M.md)\n", "docs/M.md": body,
                    "docs/otro.md": "# O\n\n## L\n\n[a](M.md#_21-iniciar-sesión) [b](M.md#editar-borrar) [c](M.md#21-iniciar-sesión)\n"})
        code, data = run_json("check_docs.py", str(self.root))
        self.assertEqual(data["viewer"], "docsify")
        self.assertEqual(code, 0, data["errors"])
        self.assertEqual(len([w for w in data["warnings"] if w["code"] == "anchor-viewer"]), 1)
        self.files({"docs/otro.md": "# O\n\n## L\n\n[d](M.md#editar--borrar)\n"})
        code, data = run_json("check_docs.py", str(self.root))
        self.assertEqual(code, 0)  # GitHub keeps '--': valid there, warned for Docsify
        self.assertIn("anchor-viewer", {w["code"] for w in data["warnings"]})


class Commands(ProjectCase):
    def setUp(self):
        super().setUp()
        self.files({"package.json": '{"name": "raiz", "workspaces": ["apps/*"], "scripts": {"dev": "x"}}',
                    "apps/api/package.json": '{"name": "@p/api", "scripts": {"migrate": "x", "start": "x"}}',
                    "Makefile": "build test:\n\techo\n"})

    def doc(self, block: str):
        self.files({"docs/guia.md": f"# Guía\n\n## Comandos\n\n```bash\n{block}\n```\n"})
        return run_json("check_docs.py", str(self.root))

    def test_missing_script(self):
        code, data = self.doc("npm run nada")
        self.assertIn("command-not-found", {e["code"] for e in data["errors"]})

    def test_monorepo_cd_workspace_prefix(self):
        for block in ("cd apps/api\nnpm run migrate", "npm run migrate --workspace @p/api", "npm --prefix apps/api run migrate",
                      "cd apps/api && npm start", "yarn workspace @p/api migrate", "npm run dev"):
            code, data = self.doc(block)
            self.assertEqual(code, 0, (block, data["errors"]))

    def test_script_in_other_folder(self):
        code, data = self.doc("npm run migrate")
        self.assertIn("migrate", " ".join(e["message"] for e in data["errors"]))

    def test_make_targets(self):
        code, data = self.doc("make test\nmake deploy")
        self.assertEqual([e["code"] for e in data["errors"]], ["make-target-not-found"])


class SecretsAndCli(ProjectCase):
    def test_secret_detected_and_never_printed(self):
        self.files({"docs/a.md": f"# A\n\n## Token\n\nGITHUB_TOKEN={FAKE_GITHUB_TOKEN}\n"})
        r = run("check_docs.py", str(self.root))
        self.assertEqual(r.returncode, 1)
        self.assertIn("possible real secret", r.stdout)
        self.assertNotIn(FAKE_GITHUB_TOKEN, r.stdout + r.stderr)
        r = run("check_docs.py", str(self.root), "--json")
        self.assertNotIn(FAKE_GITHUB_TOKEN, r.stdout)

    def test_placeholders_are_not_secrets(self):
        self.files({"docs/a.md": "# A\n\n## Conexión\n\n`postgres://app:TU_CLAVE@db/app` y password=${DB_PASSWORD}, token: <tu-token>\n"})
        code, data = run_json("check_docs.py", str(self.root))
        self.assertEqual(code, 0, data["errors"])

    def test_exit_codes(self):
        r = run("check_docs.py", str(self.root))
        self.assertEqual(r.returncode, 1)          # nothing to verify is not a success
        self.assertIn("nothing was verified", r.stdout)
        r = run("check_docs.py", str(self.root / "no-existe"))
        self.assertEqual(r.returncode, 2)
        self.files({"docs/a.md": "# A\n\n## B\n\nx\n"})
        r = run("check_docs.py", str(self.root), "--files", "docs/fantasma.md")
        self.assertEqual(r.returncode, 2)
        self.assertIn("does not exist", r.stderr)
        r = run("check_docs.py", str(self.root), "--files", os.path.join("docs", "a.md"))
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("folder-layout check skipped", r.stdout)

    def test_does_not_modify_the_project(self):
        self.files({"docs/10-usuario/MANUAL-DE-USUARIO.md": MANUAL, "src/a.ts": "x",
                    "docs/10-usuario/.inventario-manual.md": inventory("- [ ] Borrar — `src/a.ts` → [§2](MANUAL-DE-USUARIO.md#2-borrar-datos)")})
        before = snapshot(self.root)
        run("check_docs.py", str(self.root))
        run("check_docs.py", str(self.root), "--json")
        self.assertEqual(before, snapshot(self.root))


if __name__ == "__main__":
    unittest.main()


class Summary(ProjectCase):
    def test_summary_groups_warnings_but_keeps_errors_and_exit_code(self):
        todos = "".join(f"TODO: dato {i} — responde: TI\n\n" for i in range(6))
        self.files({"docs/guia.md": "# Guía\n\n## Uso\n\n" + todos + "[roto](no-existe.md)\n"})
        full = run("check_docs.py", str(self.root))
        short = run("check_docs.py", str(self.root), "--summary")
        self.assertEqual(full.returncode, 1)
        self.assertEqual(short.returncode, full.returncode)
        self.assertIn("ERROR", short.stdout)
        self.assertIn("no-existe.md", short.stdout)
        self.assertIn("todo ×6", short.stdout)
        self.assertIn("3 more", short.stdout)
        self.assertEqual(full.stdout.splitlines()[-1], short.stdout.splitlines()[-1])   # same totals
        self.assertLess(len(short.stdout), len(full.stdout))


class Citations(ProjectCase):
    """Code citations in prose: partial paths resolve by suffix and a cited line outside the file is an error."""

    def setUp(self):
        super().setUp()
        self.files({"apps/api/src/externo/cliente.ts": "".join(f"l{i}\n" for i in range(1, 54)),
                    "apps/web/src/config.ts": "a\nb\n", "apps/api/src/config.ts": "".join(f"l{i}\n" for i in range(50))})

    def check(self, text: str) -> dict:
        self.files({"docs/a.md": "# Doc\n\n" + text + "\n"})
        return run_json("check_docs.py", str(self.root))[1]

    def test_partial_path_line_out_of_range_is_error(self):
        data = self.check("Ver `externo/cliente.ts:170-173`.")
        self.assertEqual([e["code"] for e in data["errors"]], ["source-line-out-of-range"])

    def test_line_lists_and_ranges_inside_the_file_pass(self):
        data = self.check("Ver `externo/cliente.ts:8,25-28` y `apps/api/src/externo/cliente.ts:53`.")
        self.assertEqual(data["errors"], [])

    def test_ambiguous_name_passes_if_one_candidate_fits(self):
        data = self.check("Ver `config.ts:40`.")
        self.assertEqual(data["errors"], [])

    def test_unresolved_partial_path_with_line_warns(self):
        data = self.check("Ver `web/areas/x.tsx:3`.")
        self.assertIn("source-ref-unresolved", {w["code"] for w in data["warnings"]})
        self.assertEqual(data["errors"], [])
