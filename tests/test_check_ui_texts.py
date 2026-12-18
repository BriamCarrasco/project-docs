"""check_ui_texts.py: P0-03 — explicit statuses, no 60 % approval, short labels, bold, templates, i18n, triage."""
from __future__ import annotations

import json
import unittest

from helpers import ProjectCase, run, run_json, snapshot

CODE = """
export const borrar = () => confirm("Eliminar todo definitivamente");
export const etiquetas = { guardar: "Guardar", cancelar: "Cancelar", cambios: "Guardar cambios" };
export const espera = (n: number) => `Espere ${n} minutos`;
export const saludo = `Hola ${usuario.nombre}, bienvenido`;
export const msg = `Tiene ${n} ${n === 1 ? 'tarea' : 'tareas'} pendientes`;
"""


class UiTexts(ProjectCase):
    def manual(self, body: str, code: str = CODE, extra: dict | None = None):
        files = {"docs/10-usuario/MANUAL-DE-USUARIO.md": "# Manual\n\n## 1. Uso\n\n" + body + "\n", "src/app.ts": code}
        files.update(extra or {})
        self.files(files)
        return run_json("check_ui_texts.py", str(self.root))

    def status(self, data: dict, text: str, kind: str = "quotes") -> str:
        for it in data[kind]["items"]:
            if it["text"] == text:
                return it["status"]
        raise AssertionError(f"{text!r} not reported: {[i['text'] for i in data[kind]['items']]}")

    def test_invented_suffix_is_not_literal(self):
        """AC-03: the 60 % case from the review is PARTIAL, never EXACT; --strict fails."""
        code, data = self.manual('Aparece "Eliminar todo definitivamente sin confirmación".')
        self.assertEqual(self.status(data, "Eliminar todo definitivamente sin confirmación"), "PARTIAL_MATCH")
        self.assertEqual(code, 0)
        r = run("check_ui_texts.py", str(self.root), "--strict")
        self.assertEqual(r.returncode, 1)

    def test_exact_and_trailing_period(self):
        code, data = self.manual('Aparece "Eliminar todo definitivamente." y luego "Guardar cambios".')
        self.assertEqual(self.status(data, "Eliminar todo definitivamente."), "EXACT_MATCH")
        self.assertEqual(self.status(data, "Guardar cambios"), "EXACT_MATCH")
        ev = [i["evidence"] for i in data["quotes"]["items"] if i["text"] == "Guardar cambios"][0]
        self.assertTrue(ev.startswith("src/app.ts:"), ev)

    def test_punctuation_and_case_are_partial(self):
        code, data = self.manual('Botón "Guardar cambios!" y "guardar cambios".')
        self.assertEqual(self.status(data, "Guardar cambios!"), "PARTIAL_MATCH")
        self.assertEqual(self.status(data, "guardar cambios"), "PARTIAL_MATCH")

    def test_short_and_one_word(self):
        code, data = self.manual('Pulsa **Guardar** o **Cancelar** y no **Borrar**. Sale "Guardar".')
        self.assertEqual(self.status(data, "Guardar"), "EXACT_MATCH")
        self.assertEqual(self.status(data, "Guardar", "bold_labels"), "EXACT_MATCH")
        self.assertEqual(self.status(data, "Borrar", "bold_labels"), "NOT_FOUND")
        r = run("check_ui_texts.py", str(self.root), "--strict")
        self.assertEqual(r.returncode, 1)

    def test_editorial_bold_is_ignored(self):
        code, data = self.manual("> **Nota:** texto.\n\n**Lista plana:** algo.\n\n**¿Qué pasa si falla?**\n\n**Subtítulo editorial**\n\nPulsa **Guardar**.")
        labels = [i["text"] for i in data["bold_labels"]["items"]]
        self.assertEqual(labels, ["Guardar"])

    def test_menu_path_and_required_marker(self):
        code, data = self.manual("Entra a **Guardar › Cancelar** y llena **Guardar cambios \\***.")
        self.assertEqual(data["bold_labels"]["counts"]["EXACT_MATCH"], 3, data["bold_labels"]["items"])

    def test_templates(self):
        code, data = self.manual('"Espere *N* minutos", "Espere 5 minutos", "Tiene 3 tareas pendientes" y "Hola Ana, bienvenido".')
        for q in ("Espere *N* minutos", "Espere 5 minutos", "Tiene 3 tareas pendientes", "Hola Ana, bienvenido"):
            self.assertEqual(self.status(data, q), "TEMPLATE_MATCH", q)

    def test_template_cannot_absorb_invented_text(self):
        code, data = self.manual('"Hola Ana, bienvenido de nuevo a tu panel de control personal"')
        self.assertNotIn(self.status(data, "Hola Ana, bienvenido de nuevo a tu panel de control personal"),
                         ("EXACT_MATCH", "TEMPLATE_MATCH"))

    def test_only_placeholders_is_not_verifiable(self):
        code, data = self.manual('Aparece "*mensaje del servidor*".')
        self.assertEqual(self.status(data, "*mensaje del servidor*"), "NOT_VERIFIABLE")

    def test_example_data_in_code_is_not_checked(self):
        code, data = self.manual("El proyecto `Ampliación Subestación Norte` aparece arriba.")
        self.assertEqual(data["quotes"]["items"], [])

    def test_multiline_quote(self):
        code, data = self.manual('Aparece "Eliminar todo\ndefinitivamente".')
        self.assertEqual(self.status(data, "Eliminar todo definitivamente"), "EXACT_MATCH")

    def test_message_with_inner_straight_quotes(self):
        """A message that has its own straight quotes is checked whole, not cut in three."""
        code = CODE + '\nexport const aviso = (p: string) => `No hay cargos: use los de cargo ("${p}…"), marcados como "Job Cost". Pida que los creen.`;\n'
        code, data = self.manual('Aparece "No hay cargos: use los de cargo ("CARGO · …"), marcados como "Job Cost". Pida que los creen."', code=code)
        texts = [i["text"] for i in data["quotes"]["items"]]
        self.assertEqual(len(texts), 1, texts)
        self.assertEqual(data["quotes"]["items"][0]["status"], "TEMPLATE_MATCH")

    def test_separate_quotes_are_not_merged(self):
        code, data = self.manual('Pulsa "Guardar" y después "Cancelar", o "Guardar cambios".')
        texts = sorted(i["text"] for i in data["quotes"]["items"])
        self.assertEqual(texts, ["Cancelar", "Guardar", "Guardar cambios"])

    def test_i18n_arb_icu_properties(self):
        extra = {"lib/l10n/app_es.arb": json.dumps({"@@locale": "es", "bandeja": "Tienes {count, plural, =1{un mensaje} other{# mensajes}}",
                                                     "@bandeja": {"description": "x"}, "salir": "Cerrar sesión"}),
                 "src/main/resources/messages_es.properties": "error.campo=El campo {0} es obligatorio\nbtn.enviar=Enviar solicitud\n"}
        code, data = self.manual('"Tienes 4 mensajes", "Tienes un mensaje", "Cerrar sesión", "El campo *nombre* es obligatorio" y "Enviar solicitud".', extra=extra)
        for q in ("Tienes 4 mensajes", "Tienes un mensaje", "El campo *nombre* es obligatorio"):
            self.assertEqual(self.status(data, q), "TEMPLATE_MATCH", q)
        self.assertEqual(self.status(data, "Cerrar sesión"), "EXACT_MATCH")
        ev = [i["evidence"] for i in data["quotes"]["items"] if i["text"] == "Enviar solicitud"][0]
        self.assertIn("[btn.enviar]", ev)

    def test_dart_and_android_strings(self):
        extra = {"lib/pantalla.dart": "Text('Hola $nombre, bienvenido'); final t = 'Sincronizar ahora';",
                 "android/app/src/main/res/values/strings.xml": '<resources><string name="app">Mis Notas</string></resources>'}
        code, data = self.manual('"Hola *nombre*, bienvenido", "Sincronizar ahora" y "Mis Notas".', extra=extra)
        self.assertEqual(self.status(data, "Hola *nombre*, bienvenido"), "TEMPLATE_MATCH")
        self.assertEqual(self.status(data, "Sincronizar ahora"), "EXACT_MATCH")
        self.assertEqual(self.status(data, "Mis Notas"), "EXACT_MATCH")

    def test_triage_register(self):
        triage = ("## Candidatos descartados\n\n- `Este texto es solo para soporte interno` — lo ve solo TI\n\n"
                  "## Citas revisadas\n\n- `Eliminar todo definitivamente sin confirmación` — el código lo arma en dos partes\n"
                  "- `Texto que ya no existe` — viejo\n- `Otro sin motivo`\n")
        code_text = CODE + '\nexport const t = "Este texto es solo para soporte interno";\n'
        code, data = self.manual('"Eliminar todo definitivamente sin confirmación"', code=code_text,
                                 extra={"docs/10-usuario/.triaje-textos-ui.md": triage})
        self.assertEqual(self.status(data, "Eliminar todo definitivamente sin confirmación"), "REVIEWED")
        self.assertEqual(data["code_to_manual"]["discarded_with_reason"], 1)
        self.assertIn("Texto que ya no existe", data["triage"]["stale"])
        self.assertTrue(any("without a reason" in p for p in data["triage"]["problems"]))
        r = run("check_ui_texts.py", str(self.root), "--strict")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_no_manual_and_no_code_are_not_success(self):
        self.files({"src/app.ts": CODE})
        r = run("check_ui_texts.py", str(self.root))
        self.assertEqual(r.returncode, 2)
        self.assertIn("Nothing was verified", r.stderr)
        self.files({"docs/10-usuario/MANUAL-DE-USUARIO.md": '# M\n\n"Hola"\n', "src/app.ts": ""})
        (self.root / "src" / "app.ts").unlink()
        r = run("check_ui_texts.py", str(self.root))
        self.assertEqual(r.returncode, 2)
        self.assertIn("no source code", r.stderr)

    def test_does_not_modify_the_project(self):
        self.manual('"Guardar"')
        before = snapshot(self.root)
        run("check_ui_texts.py", str(self.root), "--strict")
        self.assertEqual(before, snapshot(self.root))


if __name__ == "__main__":
    unittest.main()
