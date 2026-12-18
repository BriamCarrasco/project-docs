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
- Escáner de Flutter, a partir de la prueba con una app real:
  - pantallas = los widgets que construye una ruta (sin widgets privados `_X`); rutas anidadas con su ruta completa, nombre, widget y `ShellRoute`, sin duplicados;
  - tablas de Drift con clave primaria, claves foráneas, nulos, valores por defecto, `unique` y enums; providers por tipo;
  - claves de los ARB y si coinciden con la plantilla; sección `flutter:` (assets, fuentes, shaders); FFI y canales con la plataforma; permisos, filtros de intent y `<queries>` del manifiesto de Android;
  - tipo de cada prueba (unitaria, de widgets, de integración) y qué script, instalador o CI construye cada plataforma.
- Carpetas como `storage`, `bin` o `build` dentro del código fuente ya no se saltan (Rust `src/bin/`, Flutter `lib/data/storage/`); fuera de él se saltan y se informan.
- Sin falsos positivos: tablas sacadas de SQL de pruebas, roles ARIA de EPUB (`doc-*`), "tareas programadas" por palabras como *acronym*, código generado y archivos como `tokens.dart` marcados como sensibles.
- El árbol de carpetas respeta `.gitignore` y coincide con los conteos.
- Se detectan `--dart-define` (`bool/int/String.fromEnvironment`), archivos de publicación (scripts de release, `.iss`, `.desktop`, fastlane…), más manifiestos y documentos como `AGENTS.md` y `ATTRIBUTION.md`.
- Python 3.10: sin `tomllib`, los escáneres de Rust y Python leen `Cargo.toml` y `pyproject.toml` con un lector propio (listas, tablas en línea y secciones con punto), compartido en `scanners/base.py`.
- `check_ui_texts.py`: un mensaje de la app que trae sus propias comillas rectas se verifica completo, en vez de cortarse en varias citas.
- `NameError` (`INVENTORY_NAME`) en `check_docs.py`.
