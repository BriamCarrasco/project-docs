# Scripts de la skill

**Para qué:** opciones y salidas de los scripts, qué secciones del inventario lee cada documento, el almacén de evidencias, el manifiesto de ejecución con sus presupuestos, la medición del costo y cómo reutilizar resultados. Los comandos básicos ya están en `SKILL.md` § 3.1 y § 3.7; lee esta guía cuando necesites algo más.

Todos están en `scripts/`, usan solo la biblioteca estándar de Python 3.10+, funcionan en Windows y Linux y **no modifican el proyecto**, salvo `check_drift.py --mark-verified`, que escribe el manifiesto. `evidence.py` y `run_state.py` escriben solo en la carpeta de la ejecución, fuera del repositorio. Salida: `0` sin hallazgos bloqueantes, `1` hay hallazgos, `2` uso incorrecto o error interno (no vale como aprobación).

## scan_project.py

```bash
python scripts/scan_project.py "<proyecto>" > "<run>/inventario.md"            # una vez por ejecución; --json PATH además
python scripts/scan_project.py --from "<run>/inventario.md" --summary          # índice: una línea por sección
python scripts/scan_project.py --from "<run>/inventario.md" --sections tests,ci
```

- Cada hallazgo dice si es `confirmed` (de un manifiesto), `heuristic` (patrón en el código: verifícalo) o `unsupported` (formato visto, no interpretado).
- La cabecera (`Snapshot:`) dice con qué commit y cuántos cambios sin commit se tomó. Los archivos sensibles van **solo por nombre** en la primera sección, que `--summary` y `--sections` conservan siempre.
- Claves de `--sections` (además, `findings` para "## Hallazgos"): `languages`, `frameworks`, `stacks`, `manifests`, `scripts`, `dependencies`, `entrypoints`, `env`, `http`, `screens`, `routes`, `roles`, `messages`, `permissions`, `models`, `migrations`, `jobs`, `evidence`, `docs`, `licenses`, `tests`, `ci`, `release`, `skipped`, `tree`; `evidence.<categoría>` para una categoría de la evidencia por escáner (`--summary` lista las que hay). `catalog`, `facts` y `findings` leen las secciones "## Catálogo compartido", "## Hechos compartidos" y "## Hallazgos" de inventarios de versiones anteriores; ahora esos datos van al almacén de `evidence.py`.
- `--from` filtra un inventario guardado sin volver a recorrer el proyecto.

### Secciones del inventario por documento

Punto de partida para cada documento; si hace falta otra sección, se pide. El inventario completo queda en `<run>/inventario.md`. `evidence.py pack --doc <id> --inventory <run>/inventario.md` aplica esta misma tabla (una prueba comprueba que coincidan).

| Documento | `--doc` | `--sections` |
|---|---|---|
| Manual de usuario | `manual` | `screens,routes,messages,roles,evidence.screen,evidence.i18n` |
| Requisitos (SRS) | `srs` | `screens,routes,http,models,roles,permissions,jobs` |
| Arquitectura | `architecture` | `languages,frameworks,stacks,manifests,dependencies,entrypoints,env,http,models,evidence,docs,tree` |
| Integraciones | `integrations` | `dependencies,env,http,jobs,evidence.integration` |
| Modelo de datos | `data` | `models,migrations,jobs,evidence.migration` |
| API | `api` | `http,permissions,roles,env` |
| Desarrollo | `development` | `languages,manifests,scripts,dependencies,entrypoints,env,tests,ci,evidence.platform,tree` |
| CONTRIBUTING | `contributing` | `stacks,scripts,docs,tests,ci,licenses` |
| README | `readme` | `stacks,scripts,docs,tests,ci,licenses` |
| Despliegue | `deployment` | `manifests,scripts,env,ci,release,migrations,jobs` |
| Publicación | `release` | `manifests,scripts,ci,release,licenses,evidence.release,evidence.platform` |
| Operación | `operations` | `env,jobs,ci,messages` |
| Respaldos | `backups` | `models,migrations,jobs,env` |
| Solución de problemas | `troubleshooting` | `messages,env,http,jobs` |
| Plan de pruebas | `testing` | `tests,ci,scripts` |
| Roles y permisos | `permissions` | `roles,permissions,http,screens,routes` |
| Seguridad | `security` | `env,http,permissions,dependencies,licenses,skipped` |
| Privacidad | `privacy` | `models,env,jobs,evidence.device_permission` |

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

## evidence.py

```bash
python scripts/evidence.py add "<run>/evidence.jsonl" --root "<proyecto>" --file hechos.json      # o JSON por stdin
python scripts/evidence.py add "<run>/evidence.jsonl" --root "<proyecto>" --file tasks/w-a.facts.json --file tasks/w-b.facts.json --skip-invalid
python scripts/evidence.py verify "<run>/evidence.jsonl" H1 R2 --status model-verified --by revisor-srs
python scripts/evidence.py check "<run>/evidence.jsonl" --root "<proyecto>" --update
python scripts/evidence.py pack "<run>/evidence.jsonl" --root "<proyecto>" --doc manual --inventory "<run>/inventario.md"
python scripts/evidence.py snippets --root "<proyecto>" lib/a.dart:10-40 lib/b.dart::borrar --grep "onDelete|cascade"
python scripts/evidence.py outline --root "<proyecto>" src/actions/usuarios.ts --glob "supabase/migrations/*.sql"
python scripts/evidence.py sample docs/10-usuario/MANUAL-DE-USUARIO.md --n 8 --seed <run> --exclude 40-44,90
```

El almacén de evidencias de la ejecución (`hallazgos.md` § 2): un registro JSON por línea, con ID estable, tipo (`fact`, `finding`, `term`), dominio, afirmación, fuente, rango o símbolo, extracto opcional (`"excerpt": true`, 12 líneas como máximo), hashes de la fuente y del rango, condición, estado, consumidores, dependencias y `risk`.

- `add` rechaza archivos sensibles o de datos, rutas fuera del proyecto, rangos o símbolos inexistentes y estados verificados (eso es `verify`, con quién lo comprobó). Redacta los secretos de afirmaciones y extractos. Acepta varios `--file` (uno por redactor: escriben cada uno el suyo y el coordinador los agrega juntos, sin escrituras simultáneas al almacén); ignora un registro idéntico a uno guardado; con `--skip-invalid` lista y salta los inválidos (salida 1) en vez de rechazar la tanda. Imprime los IDs agregados, para `verify`.
- `check` recalcula los hashes sobre el árbol de trabajo (incluye cambios sin commit): un hecho cuyo rango cambió queda viejo, y también los que dependen de él; dice qué documentos los usan. Salida 1 si hay viejos.
- `pack` arma el paquete de un documento: sus secciones del inventario, el catálogo y los hechos vigentes de sus dominios o que lo nombran como consumidor, agrupados por estado. Los viejos quedan fuera, con su ID para volver a comprobarlos. `--max-chars` lo acota.
- `snippets` trae varios archivos, rangos (`ruta:10-40`), símbolos (`ruta::nombre`, hasta el fin del bloque) y patrones (`--grep`, repetible, con `--glob`) **en una sola llamada**, con números de línea, sin abrir archivos sensibles y con los valores redactados.
- `outline` da el mapa de uno o más archivos sin sus cuerpos: definiciones (funciones, métodos con tipo de retorno, clases, componentes, exportaciones, rutas, tablas, políticas y funciones SQL), los textos que ve el usuario (texto JSX, etiquetas, mensajes, rutas) y las claves de traducción que usa el código (`l10n:clave`; su texto está en el catálogo, y `check_ui_texts.py` lo resuelve), cada uno con su línea; un texto repetido sale una vez. Acepta rutas y `--glob`, y se corta en `--max-chars` (24 000 por omisión) con aviso. En las mediciones, un componente de 16 k caracteres queda en 2 k, una pantalla Flutter de 28 k en 2 k y 45 migraciones (142 k) caben en 24 k. Con eso se eligen los rangos para `snippets`; un archivo se lee completo solo si es corto.
- `sample` elige líneas con afirmaciones de un documento de forma reproducible (mismo documento y semilla, misma muestra), sin las de la lista de riesgo.

## run_state.py

```bash
python scripts/run_state.py estimate --root "<proyecto>" --docs manual,srs,data
python scripts/run_state.py init "<run>" --root "<proyecto>" --docs manual,srs,data [--budget-file presupuesto.json]
python scripts/run_state.py task "<run>" --id w-srs --doc srs --phase writing --status done --outputs docs/01-requisitos/ESPECIFICACION-DE-REQUISITOS.md
python scripts/run_state.py checkpoint "<run>" ~/.claude/projects/<proyecto>/<id-de-sesión>.jsonl
python scripts/run_state.py status "<run>"
```

El manifiesto de la ejecución (`<run>/run.json`): versión de la skill, snapshot del proyecto, documentos, tareas (fase, estado, dependencias, salidas con su hash, pendientes), presupuestos y puntos de control.

- **Presupuestos** por ejecución, documento y fase, en llamadas, entrada nueva, lectura de caché y salida. `estimate` e `init` los calculan con coeficientes iniciales según el número y tamaño de los documentos, el tamaño del código y las evidencias reutilizables; son **estimaciones**, a recalibrar con `cost_report.py`. Un archivo `--budget-file` (`{"run": {...}, "doc": {"manual": {...}}, "phase": {...}}`) los reemplaza.
- `checkpoint` mide las transcripciones y compara: salida 1 si un presupuesto se agotó. Es **cooperativo**: lo aplica la skill.
- `task --status verified` se rechaza si la tarea tiene pendientes, dependencias abiertas, salidas cambiadas desde que se registraron o un presupuesto agotado.
- `status` sirve para reanudar: tareas por estado, las que ya se pueden empezar, salidas cambiadas fuera de la ejecución, evidencias viejas y presupuestos agotados.
- **Límite real (opcional):** `run_state.py hook` como hook `PreToolUse` de Claude Code bloquea el lanzamiento de agentes (con `PD_HOOK_ALL=1`, cualquier herramienta) una vez agotado el presupuesto de la ejecución. Ve lo que la transcripción registró hasta ese momento, no la llamada en curso; si falla, deja pasar. Se instala solo con autorización del usuario, en su configuración:

```json
{"hooks": {"PreToolUse": [{"matcher": "Agent|Task", "hooks": [{"type": "command",
  "command": "python <skill>/scripts/run_state.py hook"}]}]}}
```

con la variable `PD_RUN_DIR=<run>` en el entorno. En una ejecución no interactiva, `claude -p --max-budget-usd <monto>` es el límite duro.

## cost_report.py

```bash
python scripts/cost_report.py --latest "<ruta del proyecto>" --deliverables 3     # la ejecución en curso
python scripts/cost_report.py ~/.claude/projects/<proyecto>/<id-de-sesión>.jsonl [otra-sesión.jsonl] [--json PATH]
python scripts/cost_report.py <sesión>.jsonl --rates tarifas.json --deliverables 6
```

Dónde se fue el consumo de una ejecución, desde la transcripción de la sesión y de sus subagentes:

- **Tokens por separado:** entrada no cacheada, creación de caché, lectura de caché y salida; totales y por fase, documento, modelo y agente. La lectura de caché no se suma a la entrada nueva: cuesta distinto.
- **Llamadas** al modelo y a herramientas por agente, número de agentes y reanudaciones; **tamaño de contexto** por llamada (mediana, p95 y máximo, y su evolución por agente); herramientas usadas y el volumen de sus resultados; archivos y rangos leídos, los que un mismo agente volvió a leer y los que leyeron varios agentes; caracteres que recibió la sesión principal de sus subagentes.
- **Lecturas masivas** («Bulk results»): los resultados de herramientas de más de 15 000 caracteres (un archivo entero o varios volcados de una vez), cuántos son, qué parte del volumen leído representan y qué agentes los hicieron. Son la principal fuente de entrada nueva y de contextos grandes; la cura es `outline` + `snippets`.
- **Métrica principal:** el consumo por documento entregado (los de `docs/` escritos o editados con una herramienta de edición o por consola: redirección, `tee`, `sed -i`, `Set-Content` o un script que abre el archivo para escribir; sin contar archivos de trabajo ocultos como `.inventario-manual.md` ni documentación de terceros en `node_modules`; o `--deliverables N`) y, con `--rates` (precios por millón de tokens por modelo), un costo ponderado. No deduce cuotas de suscripción. La proporción de corrección queda como métrica secundaria.
- **Deduplicación:** un mensaje que el streaming escribió varias veces cuenta una vez, con su uso final; un subagente o un mensaje que aparece en dos sesiones (una rama y su origen) se cuenta una vez; los mensajes que una rama copió de su origen no se cuentan salvo `--include-inherited`.
- **Fases:** explícitas si la descripción del agente lleva `[pd:<fase>:<doc>]` (`large-projects.md`); si no, heurísticas (palabras de la descripción; en la sesión principal, las herramientas de cada llamada), y `unknown` si nada coincide. El informe dice qué parte del consumo tiene cada origen. Una edición después de una revisión no prueba una corrección. Las compactaciones de contexto son llamadas cuyo uso la transcripción no registra.

Se corre al cerrar, y el cuadro va al resumen final.

## check_drift.py

`--json` da los archivos cambiados de cada documento `desactualizable`. Estados, manifiesto y línea base: `maintenance.md`. `--mark-verified` no se usa en AUDIT ni en VALIDATE.

## Reutilizar resultados en una misma ejecución

- **Un solo escaneo;** los demás pasos y los subagentes leen extractos con `--from` o el paquete de `evidence.py pack`.
- **Los hechos comprobados se anotan una vez** en el almacén, con fuente, rango y condición, y se reutilizan desde ahí.
- **Antes de reutilizar, `evidence.py check`:** compara los hashes de cada rango citado con el árbol de trabajo (también sin commit). Solo lo que cambió se vuelve a leer.
- **Consultas agrupadas:** varios rangos, símbolos y patrones en una llamada de `snippets`. Un archivo o rango ya leído no se vuelve a leer sin un motivo (cambió, o hace falta una comprobación independiente).
- **La revisión de afirmaciones no reutiliza conclusiones:** el revisor usa los hechos para comparar, pero comprueba cada afirmación de riesgo en el código (`claim-review.md`).
- **Las salidas de los verificadores se regeneran** después de cada corrección.
