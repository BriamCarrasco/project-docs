# project-docs

Skill de Claude Code que documenta proyectos de software en Markdown, en español, desde el código real, en `docs/` con carpetas numeradas.

- `SKILL.md`: modos (CREATE, UPDATE, AUDIT, VALIDATE, REORGANIZE), selección de documentos y flujo.
- `references/`: una guía por documento, más `style.md`, `evidence.md`, `workflows.md`, `maintenance.md`, `project-profiles.md`, `large-projects.md` y `claim-review.md`.
- `scripts/` (Python 3.10+, solo biblioteca estándar, Windows y Linux):
  - `scan_project.py`: inventario técnico, con escáneres por tecnología en `scanners/`.
  - `check_docs.py`: enlaces, anclas por visor, bloques de código, comandos, secretos e inventarios de cobertura.
  - `check_ui_texts.py`: textos del manual frente al código (`--strict`).
  - `check_drift.py`: documentos que pueden estar desactualizados (manifiesto `docs/.manifiesto-docs.json`).
- Códigos de salida comunes: 0 sin hallazgos bloqueantes · 1 hallazgos · 2 uso incorrecto o error interno.

## Pruebas

```bash
python -m unittest discover -s tests -v
```

Sin dependencias. La CI (`.github/workflows/tests.yml`) las corre en Ubuntu y Windows.
