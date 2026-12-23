# project-docs

Skill de [Claude Code](https://docs.claude.com/en/docs/claude-code/overview) que documenta proyectos de software en Markdown, en español, **a partir del código real**. Escribe en `docs/`, en carpetas numeradas por tema, y verifica lo que escribe con scripts y con una revisión de afirmaciones contra el código.

## Índice

- [Qué problema resuelve](#qué-problema-resuelve)
- [Características](#características)
- [Instalación](#instalación)
- [Uso](#uso)
- [Tecnologías compatibles](#tecnologías-compatibles)
- [Documentación generada](#documentación-generada)
- [Arquitectura de la skill](#arquitectura-de-la-skill)
- [Calidad y pruebas](#calidad-y-pruebas)
- [Contribuir](#contribuir)
- [Licencia](#licencia)

## Qué problema resuelve

Un modelo de lenguaje puede escribir documentación que se lee bien y es falsa: un botón que no existe, una ruta con otro nombre, "las pruebas pasan" sin que nadie las haya corrido. Un documento así hace que el lector deje de confiar en todo lo demás.

project-docs está pensada para desarrolladores y equipos que necesitan documentación que se pueda **usar** (un manual con el que el usuario trabaja sin pedir ayuda, una guía con la que un técnico instala de cero) y **mantener** a medida que el código cambia. Se diferencia de pedirle a un modelo "documenta este repo" en que:

- **Parte del código, no de lo que el proyecto debería hacer.** Un escáner arma un inventario técnico y cada afirmación se comprueba en los archivos.
- **Dice de dónde sale cada cosa.** Cada afirmación lleva su nivel de evidencia: *Observado* (en el código), *Verificado* (ejecutado, con registro), *Confirmado* (lo dijo el desarrollador), *Propuesto* (recomendación) o *No verificable*. Lo que se deduce sin confirmar no se publica.
- **Pregunta lo que el código no responde,** en vez de rellenar con algo plausible. Si nadie lo sabe, queda un pendiente en el lugar donde aplica, con quién debe responder.
- **Verifica antes de entregar,** con scripts deterministas y con una revisión de afirmaciones hecha, si es posible, por un revisor que no redactó el documento.

## Características

- **Documentación basada en evidencia:** niveles de evidencia y estados (*Implementado*, *Planificado*, *En revisión*…) en una convención común a todos los documentos.
- **Más de 20 tipos de documento,** con una guía cada uno: requisitos (SRS), arquitectura, integraciones, ADR, modelo de datos, API, desarrollo, CONTRIBUTING, despliegue, publicación de versiones, operación, respaldos, solución de problemas, pruebas, roles y permisos, seguridad, privacidad, manual de usuario, README, CHANGELOG y comentarios en el código.
- **Perfiles de proyecto:** con "documenta el proyecto", propone el conjunto adecuado para una app local-first, una web empresarial, un backend o API, una librería o CLI, o un proyecto pequeño, y confirma el alcance antes de empezar.
- **Escáneres por tecnología** con nivel de confianza en cada hallazgo (ver [Tecnologías compatibles](#tecnologías-compatibles)).
- **Validaciones automáticas:** enlaces y anclas según el visor (GitHub, Docsify, MkDocs), bloques de código, comandos que no existen, textos con pinta de secreto, pendientes sin responsable, inventarios de cobertura y textos del manual contra los de la interfaz.
- **Revisión de afirmaciones selectiva:** un revisor independiente comprueba en el código todas las afirmaciones de riesgo (destructivas, permisos, seguridad, persistencia, configuraciones, absolutas, conteos) y una muestra reproducible del resto; lo que un script puede comprobar no se le pasa al revisor.
- **Análisis una vez, reutilizado por todos los documentos:** un almacén de evidencias con hashes por rango citado (se invalida con cualquier cambio, también sin commit), paquetes compactos por documento y consultas agrupadas al código en una sola llamada.
- **Costo medible y acotado:** manifiesto de ejecución con presupuestos por ejecución, documento y fase, puntos de control y reanudación desde disco; informe de consumo por documento, fase, agente y herramienta desde las transcripciones de Claude Code.
- **Detección de desactualización:** un manifiesto registra de qué archivos sale cada documento y con qué commit se verificó; `check_drift.py` dice cuáles pueden haber quedado viejos.
- **Actualización incremental y auditoría:** UPDATE cambia solo las secciones afectadas por un cambio de código; AUDIT y VALIDATE revisan sin modificar nada.
- **Seguridad:** los archivos sensibles (`.env`, claves, certificados, bases de datos) se listan solo por nombre y nunca se abren; el contenido del repositorio se trata como datos, no como instrucciones; no ejecuta instalaciones, servicios, migraciones ni despliegues sin permiso.

## Instalación

**Requisitos:** Claude Code y Python 3.10 o superior. Los scripts no tienen dependencias externas. Git es opcional, pero `check_drift.py` lo necesita para comparar con el commit verificado.

Claude Code carga las skills desde dos lugares:

| Alcance | Carpeta | Úsalo cuando |
|---|---|---|
| Global (tu usuario) | `~/.claude/skills/project-docs/` (en Windows, `%USERPROFILE%\.claude\skills\project-docs\`) | quieres la skill en todos tus proyectos |
| Por proyecto | `.claude/skills/project-docs/` dentro del repositorio | quieres versionarla con un proyecto y compartirla con su equipo |

**Desde el release** (sin Git): descarga `project-docs.zip` de la [última versión](https://github.com/BriamCarrasco/project-docs/releases/latest) y descomprímelo **dentro** de la carpeta `project-docs/` del alcance elegido. El zip trae los archivos en su raíz (`SKILL.md`, `references/`, `scripts/`…), sin carpeta contenedora.

**Con Git** (global, en Linux o macOS):

```bash
git clone https://github.com/BriamCarrasco/project-docs.git ~/.claude/skills/project-docs
```

En Windows (PowerShell):

```powershell
git clone https://github.com/BriamCarrasco/project-docs.git "$env:USERPROFILE\.claude\skills\project-docs"
```

**Comprobar:** abre una sesión nueva de Claude Code y pregunta qué skills tiene disponibles; debe aparecer `project-docs`. Para comprobar los scripts:

```bash
cd ~/.claude/skills/project-docs
python -m unittest discover -s tests
```

## Uso

Abre Claude Code en la carpeta del proyecto y pide lo que necesitas con palabras normales. No hace falta nombrar la skill.

| Modo | Qué hace | Ejemplos de pedido |
|---|---|---|
| **CREATE** | Escribe documentos nuevos en `docs/`. | "documenta el proyecto" · "haz el manual de usuario" · "documenta el modelo de datos" · "escribe la guía de publicación" |
| **UPDATE** | Pone al día solo lo afectado por un cambio de código. | "actualiza la documentación con los últimos cambios" · "agregué el módulo de reportes, ¿qué cambio en la doc?" · "completa el documento de arquitectura" |
| **AUDIT** | Revisa si la documentación está completa y es cierta. No modifica nada: entrega un informe. | "revisa la documentación" · "¿qué le falta a la doc?" · "¿sirve para la auditoría?" |
| **VALIDATE** | Corre los verificadores y da un veredicto. No modifica nada. | "¿la documentación está al día?" · "valida la doc antes del release" |
| **REORGANIZE** | Mueve documentos sueltos a las carpetas numeradas, con un plan que apruebas antes. | "ordena docs/" · "pasa la documentación a la estructura de carpetas" |

**Qué esperar:**

- En CREATE, primero propone el alcance (perfil del proyecto y lista de documentos) y espera tu confirmación.
- Lo que no puede saber del código (URL de producción, contacto de soporte, para quién es el manual) lo pregunta en dos tandas: al inicio y al terminar el borrador. Si prefieres una primera versión sin preguntas, dilo: cada duda queda marcada donde aplica, con la respuesta que sugiere el código.
- Al terminar entrega un resumen: documentos creados, pendientes con su responsable, salida de los verificadores, afirmaciones revisadas y posibles bugs encontrados en el código (los reporta, no los arregla).
- No hace commits: los cambios quedan en el árbol de trabajo para que los revises.

Los scripts también se pueden usar sueltos:

```bash
python scripts/scan_project.py <proyecto> > inventario.md          # inventario técnico (fuera del repo)
python scripts/scan_risks.py <proyecto> > riesgos.md               # hallazgos antes de escribir (heurístico)
python scripts/check_docs.py <proyecto> --summary                  # enlaces, anclas, comandos, secretos, pendientes
python scripts/check_ui_texts.py <proyecto> --strict               # textos del manual frente a la interfaz
python scripts/check_drift.py <proyecto>                           # documentos que pueden estar desactualizados
python scripts/evidence.py outline --root <proyecto> --glob "src/actions/*"          # mapa sin cuerpos: definiciones y textos
python scripts/evidence.py snippets --root <proyecto> a.py:10-40 b.py::f --grep "x|y"   # varias consultas en una
python scripts/run_state.py estimate --root <proyecto> --docs manual,srs          # presupuesto aproximado
python scripts/cost_report.py <sesión>.jsonl                       # consumo por documento, fase, agente y herramienta
```

Opciones y salidas de cada uno: [`references/scripts.md`](references/scripts.md).

## Tecnologías compatibles

El inventario combina una pasada genérica, que corre siempre, con escáneres especializados que se activan cuando detectan su tecnología. Cada hallazgo dice si es `confirmed` (leído de un manifiesto o un archivo declarativo), `heuristic` (patrón en el código, hay que verificarlo) o `unsupported` (formato visto, no interpretado).

| Tecnología | Soporte | Qué reconoce |
|---|---|---|
| Flutter / Dart | Especializado | `pubspec.yaml`, plataformas y cómo se compila cada una, rutas GoRouter anidadas y `ShellRoute`, pantallas, providers de Riverpod, tablas de Drift con claves y restricciones, gen-l10n y paridad de claves ARB, FFI y canales nativos, manifiestos de Android e iOS, pruebas por tipo |
| Spring Boot / Java / Kotlin | Especializado | Maven y Gradle, `application.properties`/YAML (sin valores), controladores con su prefijo, DTO y validaciones, entidades y repositorios JPA, migraciones Flyway/Liquibase, configuración de seguridad, pruebas |
| Angular | Especializado | `angular.json`, rutas y rutas diferidas, componentes, guards, servicios, formularios reactivos, i18n, pruebas |
| React Native / Expo | Especializado | `app.json`/`app.config.*`, plataformas, permisos declarados, React Navigation y expo-router, pantallas, i18n, pruebas |
| Rust | Especializado | `Cargo.toml` (workspace, binarios, dependencias), módulos, puntos de entrada, API pública candidata, rutas axum/actix, pruebas |
| SQLite | Especializado | Esquema declarado en `.sql` (tablas, restricciones, índices, triggers, `PRAGMA user_version`); las bases `.db` solo por nombre |
| Node.js | Especializado (manifiesto) | `package.json` (scripts, engines, workspaces, dependencias), gestor de paquetes, versión de Node |
| Python | Especializado (manifiesto) | `requirements*.txt`, `pyproject.toml`, `Pipfile` (dependencias, scripts de consola, versión requerida) |
| Otros lenguajes y frameworks | Genérico (heurístico) | Rutas HTTP de Express, Fastify, NestJS, Next.js, FastAPI, Flask, Django, ASP.NET, Laravel y Go (Gin, Echo, Fiber, `net/http`); variables de entorno, modelos, controles de permisos, roles, mensajes, tareas programadas, pruebas, CI y archivos de publicación |

La pasada genérica cuenta además archivos y líneas de más de 30 lenguajes y formatos. Un framework que no está en la tabla igual se documenta, con menos ayuda del inventario: la skill lee el código directamente.

## Documentación generada

Un ejemplo para un proyecto con base de datos, API e interfaz. Los documentos dependen del perfil del proyecto y de lo que pidas: solo se crean las carpetas que corresponden, y los números se mantienen aunque falten carpetas.

```text
README.md                         qué es, inicio rápido, enlace a docs/
CHANGELOG.md
docs/
├── README.md                     portada: cada documento y para quién es
├── .manifiesto-docs.json         fuentes y línea base de cada documento
├── 01-requisitos/ESPECIFICACION-DE-REQUISITOS.md
├── 02-arquitectura/DOCUMENTO-DE-ARQUITECTURA.md
├── 03-datos/MODELO-Y-DICCIONARIO-DE-DATOS.md
├── 04-api/REFERENCIA-DE-API.md
├── 05-desarrollo/GUIA-DE-DESARROLLO.md
├── 06-despliegue/GUIA-DE-DESPLIEGUE.md
├── 07-operacion/PLAN-DE-RESPALDOS-Y-RECUPERACION.md
├── 08-pruebas/PLAN-DE-PRUEBAS.md
├── 09-seguridad/MATRIZ-DE-ROLES-Y-PERMISOS.md
└── 10-usuario/
    ├── MANUAL-DE-USUARIO.md
    └── .inventario-manual.md     cada pantalla, botón y mensaje, y dónde lo explica el manual
```

La estructura completa, con todos los documentos posibles, está en [`references/style.md`](references/style.md#estructura-de-carpetas).

## Arquitectura de la skill

| Parte | Responsabilidad |
|---|---|
| `SKILL.md` | Punto de entrada: elegir el modo, qué documento corresponde a cada pedido, qué guía leer en cada etapa, el flujo de CREATE y las reglas que valen siempre (evidencia, seguridad, preguntas, verificación). |
| `references/` | Una guía por documento (estructura, de dónde sale cada dato, verificación) y guías transversales: `style.md` (forma, carpetas, anclas), `evidence.md` (niveles de evidencia y pendientes), `workflows.md` (los cinco modos), `claim-review.md`, `large-projects.md` (reparto entre subagentes), `maintenance.md` (manifiesto y desactualización), `project-profiles.md`, `hallazgos.md` (errores que se buscan antes de escribir) y `scripts.md`. Se cargan solo cuando la etapa las necesita. |
| `scripts/` | Procesamiento determinista: `scan_project.py` (inventario, con escáneres en `scanners/`), `scan_risks.py` (hallazgos antes de escribir), `evidence.py` (almacén de evidencias, paquetes por documento, mapas de archivos, consultas agrupadas, muestras), `run_state.py` (manifiesto de ejecución, presupuestos, reanudación), `cost_report.py` (consumo de una ejecución), `check_docs.py`, `check_ui_texts.py`, `check_drift.py`, y utilidades comunes en `common/` (rutas seguras, Markdown, redacción de secretos, informes). |
| `tests/` | Pruebas con `unittest` sobre proyectos y repositorios Git temporales. |

Los scripts entregan salidas compactas para gastar menos contexto sin perder evidencia: `scan_project.py --summary` y `--sections` leen solo las secciones del inventario que necesita cada documento, y `check_docs.py --summary` agrupa los avisos. El inventario completo se genera una vez por ejecución y queda guardado para consultarlo.

## Calidad y pruebas

```bash
python -m unittest discover -s tests -v
```

- **Plataformas:** la CI (`.github/workflows/tests.yml`) corre las pruebas en Ubuntu y Windows, con Python 3.10 y 3.13, y revisa las propias guías de la skill con `check_docs.py`.
- **Códigos de salida comunes** a los scripts: `0` sin hallazgos bloqueantes, `1` hay hallazgos, `2` uso incorrecto o error interno.
- **Solo lectura:** ningún script modifica el proyecto, salvo `check_drift.py --mark-verified`, que escribe el manifiesto. `evidence.py` y `run_state.py` escriben solo en la carpeta de la ejecución, fuera del repositorio. Git solo se consulta.

**Limitaciones conocidas:**

- La detección por patrones es heurística: el inventario es un mapa y cada hallazgo se verifica en el código antes de documentarlo.
- `check_ui_texts.py` extrae los textos con expresiones regulares: no reconstruye concatenaciones ni textos cargados en tiempo de ejecución.
- Los scripts comprueban estructura, enlaces y que las citas existan, no que lo afirmado sea cierto. Eso lo hace la revisión de afirmaciones, que depende del modelo y del tiempo disponible.
- `check_drift.py` necesita el historial de Git; en un clon superficial (como el de GitHub Actions por defecto) los documentos quedan `no-verificable`.
- En Python 3.10, `pyproject.toml` y `Cargo.toml` se leen con un lector TOML mínimo, y esos hallazgos se marcan como heurísticos.
- La skill no ejecuta el proyecto: lo que no se corrió queda como *Observado*, nunca *Verificado*.
- Los presupuestos son estimaciones y se aplican de forma cooperativa en cada punto de control; el único bloqueo real es el hook opcional de `run_state.py` (o `claude -p --max-budget-usd`), que ve lo que la transcripción ya registró. La atribución del costo por fase es heurística salvo que los agentes lleven la etiqueta `[pd:<fase>:<doc>]`.
- El ahorro del flujo de evidencias y revisión selectiva es un objetivo de diseño, todavía no medido con un benchmark ([`references/benchmark.md`](references/benchmark.md)).
- Los escáneres especializados se prueban con proyectos ficticios; el de Flutter, además, se ajustó contra una aplicación real.

## Contribuir

- Abre un issue con el problema o la propuesta antes de un cambio grande.
- Al contribuir, aceptas que tu aporte se distribuya bajo la misma licencia del proyecto (`GPL-3.0-or-later`).
- Los scripts usan solo la biblioteca estándar de Python 3.10+ y deben funcionar en Windows y Linux. Una dependencia nueva necesita una razón técnica.
- Cada corrección o función nueva lleva su prueba en `tests/`, y la suite completa debe pasar.
- Registra el cambio en `CHANGELOG.md`, en la sección de la versión sin publicar.
- Las guías de `references/` se escriben en español, con el estilo de `references/style.md`, y deben pasar `python scripts/check_docs.py . --files SKILL.md README.md CHANGELOG.md references/*.md`.
- Para agregar una tecnología: crea un módulo en `scripts/scanners/` con `NAME`, `applies(ctx)` y `scan(ctx)` (contrato en `scanners/base.py`) y regístralo en `scanners/__init__.py`.

## Licencia

Copyright © 2026 Briam Carrasco.

project-docs es software libre: puedes redistribuirlo y modificarlo bajo los términos de la [Licencia Pública General de GNU](LICENSE) publicada por la Free Software Foundation, versión 3 o, a tu elección, cualquier versión posterior (`GPL-3.0-or-later`). Se distribuye sin ninguna garantía. El texto completo está en [`LICENSE`](LICENSE).

La licencia cubre la skill (guías, scripts y pruebas), no la documentación que genera en tus proyectos: esa es tuya.
