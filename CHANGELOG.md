# Changelog

## [2.0.0] — sin publicar

### Agregado
- Modos CREATE, UPDATE, AUDIT, VALIDATE y REORGANIZE (`references/workflows.md`).
- `check_drift.py` y manifiesto de documentación (`references/maintenance.md`).
- Escáneres para Flutter, Spring Boot, Angular, React Native/Expo, Rust y SQLite.
- Niveles de evidencia (`references/evidence.md`) y perfiles de proyecto (`references/project-profiles.md`).
- Guías de seguridad, privacidad, publicación, integraciones, solución de problemas y CONTRIBUTING.
- Suite de pruebas `tests/` y CI.

### Cambiado
- `check_docs.py`: valida las fuentes y anclas de los inventarios, estados `[-]`/`[?]`, el total declarado, anclas por visor (GitHub, Docsify, MkDocs), comandos por carpeta y `--json`. Ruta inexistente en `--files` → salida 2; sin documentos → salida 1; los pares de idioma solo se exigen con `--bilingual`.
- `check_ui_texts.py`: estados explícitos, sin aprobación por 60 %, etiquetas en negrita, más formatos i18n, `--strict` y registro de triaje.
- Formato único de pendientes con responsable.

### Corregido
- Python 3.10: sin `tomllib`, los escáneres de Rust y Python leen `Cargo.toml` y `pyproject.toml` con un lector propio (listas, tablas en línea y secciones con punto), compartido en `scanners/base.py`.
- `check_ui_texts.py`: un mensaje de la app que trae sus propias comillas rectas se verifica completo, en vez de cortarse en varias citas.
- `NameError` (`INVENTORY_NAME`) en `check_docs.py`.
