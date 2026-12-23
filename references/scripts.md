# Scripts de la skill

**Para qué:** opciones y salidas de los scripts, qué secciones del inventario lee cada documento y cómo reutilizar resultados en una ejecución. Los comandos básicos ya están en `SKILL.md` § 3.1 y § 3.7; lee esta guía cuando necesites algo más.

Todos están en `scripts/`, usan solo la biblioteca estándar de Python 3.10+, funcionan en Windows y Linux y **no modifican el proyecto**, salvo `check_drift.py --mark-verified`, que escribe el manifiesto. Salida: `0` sin hallazgos bloqueantes, `1` hay hallazgos, `2` uso incorrecto o error interno (no vale como aprobación).

## scan_project.py

```bash
python scripts/scan_project.py "<proyecto>" > "<temp>/inventario.md"            # una vez por ejecución; --json PATH además
python scripts/scan_project.py --from "<temp>/inventario.md" --summary          # índice: una línea por sección
python scripts/scan_project.py --from "<temp>/inventario.md" --sections tests,ci
```

- Cada hallazgo dice si es `confirmed` (de un manifiesto), `heuristic` (patrón en el código: verifícalo) o `unsupported` (formato visto, no interpretado).
- La cabecera (`Snapshot:`) dice con qué commit y cuántos cambios sin commit se tomó. Los archivos sensibles van **solo por nombre** en la primera sección, que `--summary` y `--sections` conservan siempre.
- Claves de `--sections` (además, `findings` para "## Hallazgos"): `languages`, `frameworks`, `stacks`, `manifests`, `scripts`, `dependencies`, `entrypoints`, `env`, `http`, `screens`, `routes`, `roles`, `messages`, `permissions`, `models`, `migrations`, `jobs`, `evidence`, `docs`, `licenses`, `tests`, `ci`, `release`, `skipped`, `tree`; `evidence.<categoría>` para una categoría de la evidencia por escáner (`--summary` lista las que hay); `catalog` y `facts` para las secciones "## Catálogo compartido" y "## Hechos compartidos" que agrega el coordinador (`large-projects.md`).
- `--from` filtra un inventario guardado sin volver a recorrer el proyecto.

### Secciones del inventario por documento

Punto de partida para cada documento; si hace falta otra sección, se pide. El inventario completo queda en `<temp>/inventario.md`.

| Documento | `--sections` |
|---|---|
| Manual de usuario | `screens,routes,messages,roles,evidence.screen,evidence.i18n` |
| Requisitos (SRS) | `screens,routes,http,models,roles,permissions,jobs` |
| Arquitectura | `languages,frameworks,stacks,manifests,dependencies,entrypoints,env,http,models,evidence,docs,tree` |
| Integraciones | `dependencies,env,http,jobs,evidence.integration` |
| Modelo de datos | `models,migrations,jobs,evidence.migration` |
| API | `http,permissions,roles,env` |
| Desarrollo | `languages,manifests,scripts,dependencies,entrypoints,env,tests,ci,evidence.platform,tree` |
| CONTRIBUTING, README | `stacks,scripts,docs,tests,ci,licenses` |
| Despliegue | `manifests,scripts,env,ci,release,migrations,jobs` |
| Publicación | `manifests,scripts,ci,release,licenses,evidence.release,evidence.platform` |
| Operación | `env,jobs,ci,messages` |
| Respaldos | `models,migrations,jobs,env` |
| Solución de problemas | `messages,env,http,jobs` |
| Plan de pruebas | `tests,ci,scripts` |
| Roles y permisos | `roles,permissions,http,screens,routes` |
| Seguridad | `env,http,permissions,dependencies,licenses,skipped` |
| Privacidad | `models,env,jobs,evidence.device_permission` |

## scan_risks.py

```bash
python scripts/scan_risks.py "<proyecto>" > "<temp>/riesgos.md"
python scripts/scan_risks.py "<proyecto>" --sections not-implemented,env-defaults
```

La pasada de hallazgos antes de escribir (`hallazgos.md`): funciones que una implementación rechaza (501, `NotImplemented`, directamente o por un helper) junto a las otras implementaciones del mismo nombre; variables de entorno con su valor por defecto en el código, en `compose` y en el `.env` de ejemplo (`DIFFERS`); ids aleatorios junto a una llave de idempotencia; comparaciones por nombre; borrados y sobrescrituras (*upserts*) en restaurar, importar, respaldar o purgar. Todo es heurístico: cada línea se abre y se confirma. No lee archivos sensibles y redacta los valores.

## check_docs.py

`--summary` muestra cada error completo y agrupa los avisos por código (cantidad y los 3 primeros), con las mismas comprobaciones y el mismo código de salida; para ver cada aviso, corre sin él o con `--json`. `--files` limita a los documentos tocados; `--viewer` fuerza el visor de las anclas.

- **Errores** (salida 1): citas de código con una línea fuera del archivo (`source-line-out-of-range`: también rutas parciales, sin las primeras carpetas, resueltas por sufijo; listas `:8,25-28`), enlaces y anclas rotos según el visor (GitHub, Docsify, MkDocs), bloques de código sin cerrar, comandos `npm run`/`make` que no existen en su carpeta, textos con pinta de secreto (sin mostrarlos), pares de idioma con distinta estructura e inventarios de cobertura incompletos (fuentes inexistentes, enlaces a secciones que no existen, total que no cuadra, elementos sin `[x]`, `[-]` o `[?]` con motivo).
- **Avisos:** citas con ruta parcial que no corresponde a ningún archivo (`source-ref-unresolved`: suele ser una abreviatura que el lector no puede resolver; escribe la ruta desde la raíz), `TODO` y pendientes (`todo-no-owner` y `pending-no-owner` si no dicen quién responde), afirmaciones *Inferido* (`inferred`), secciones de supuestos (`assumptions-section`), capturas pendientes, documentos sueltos en `docs/`, secciones vacías y anclas que solo sirven en otro visor.

## check_ui_texts.py

Cruza las citas y las **negritas** del manual con los textos del código y las traducciones: `EXACT_MATCH`, `TEMPLATE_MATCH`, `PARTIAL_MATCH`, `NOT_FOUND` o `NOT_VERIFIABLE`. Con `--strict` la meta es salida 0: cada `PARTIAL_MATCH` se corrige o se registra con su motivo en `.triaje-textos-ui.md` (`user-manual.md` § Paso 3: Verificación de cobertura). La salida ya es corta: conteos y solo los textos con problemas.

## cost_report.py

```bash
python scripts/cost_report.py ~/.claude/projects/<proyecto>/<id-de-sesión>.jsonl
```

Tokens por etapa de la ejecución (redactar, revisar, corregir, integrar, coordinar), desde el registro de la sesión y de sus subagentes: entrada nueva, lectura de caché y salida, y la proporción de corrección (la meta es bajo ~5 %). Una fase de un redactor que se reanudó con hallazgos de un revisor cuenta como corrección; los resúmenes de contexto no. Se corre al cerrar y el cuadro va al resumen final.

## check_drift.py

`--json` da los archivos cambiados de cada documento `desactualizable`. Estados, manifiesto y línea base: `maintenance.md`. `--mark-verified` no se usa en AUDIT ni en VALIDATE.

## Reutilizar resultados en una misma ejecución

- **Un solo escaneo;** los demás pasos y los subagentes leen extractos con `--from`.
- **Los hechos comprobados se anotan una vez,** con `archivo:línea`, en "## Hechos compartidos" del inventario guardado, y se reutilizan desde ahí.
- **Antes de reutilizar, comprueba que la fuente no cambió:** compara el `Snapshot:` con `git rev-parse HEAD` y `git status --porcelain` (sin Git, la fecha del archivo). Si cambió el archivo de un hecho, vuelve a leerlo.
- **La revisión de afirmaciones no reutiliza conclusiones:** el revisor usa los hechos compartidos para comparar, pero comprueba cada afirmación en el código (`claim-review.md`).
- **Las salidas de los verificadores se regeneran** después de cada corrección.
