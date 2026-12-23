# Modos de trabajo

**Para quién:** quien usa la skill, una vez elegido el modo (`SKILL.md` § 1). Lee solo la sección del modo.
**Objetivo:** que cada pedido siga un flujo con entradas, pasos, salida y límites claros, y que los modos de solo lectura no escriban nada.

| Modo | Escribe en el repo | Necesita aprobación antes de escribir |
|---|---|---|
| CREATE | sí, documentos nuevos | el alcance (pregunta de alcance) |
| UPDATE | sí, solo lo afectado | el plan de cambios, si toca más de un documento o reescribe secciones |
| AUDIT | no | — |
| VALIDATE | no | — |
| REORGANIZE | sí, mueve y reenlaza | el plan de movimientos completo |

## Índice

- [CREATE](#create)
- [UPDATE](#update)
- [AUDIT](#audit)
- [VALIDATE](#validate)
- [REORGANIZE](#reorganize)

## CREATE

**Cuándo:** no hay documentación del tema, o se pide "documenta el proyecto".

**Entradas:** la ruta del proyecto y el pedido.

**Pasos:** los de `SKILL.md` § 3: inventario con `scan_project.py`, lectura del proyecto, perfil y pregunta de alcance, escritura por guía, preguntas al desarrollador (o, si el usuario no quiere preguntas, `evidence.md` § Cuando no se puede preguntar), verificación con los scripts, revisión de afirmaciones contra el código (`claim-review.md`) y línea base del manifiesto (`maintenance.md`).

**Salida:** los documentos, los inventarios de cobertura que pidan sus guías, `docs/.manifiesto-docs.json` y el resumen final.

**Límites:** no se ejecutan instalaciones, servicios, migraciones, despliegues ni restauraciones para comprobar nada sin autorización explícita. Lo que no se ejecutó queda como *Observado*, nunca *Verificado* (`evidence.md`).

## UPDATE

**Cuándo:** cambió el código ("actualiza la documentación", "agregué el módulo de reportes", "¿qué hay que cambiar en la doc por este PR?"), o se pide completar un documento existente.

**Entradas:** la ruta del proyecto y, si existe, `docs/.manifiesto-docs.json`. Si el usuario indica un PR, rama o rango de commits, úsalo.

**Pasos:**

1. **Encontrar lo afectado.**
   - Con manifiesto: `python scripts/check_drift.py "<proyecto>" --json`. Lista cada documento `desactualizable` con los archivos que cambiaron y dónde (commit, staged, sin stage, nuevo, renombrado, borrado), y los que lo son "por dependencia".
   - Sin manifiesto: `git diff --stat <base>..HEAD` y `git status` (solo lectura), y la tabla "De dónde sale cada dato" de cada guía para saber qué documento depende de cada archivo. Al terminar, ofrece crear el manifiesto.
   - Si hay un almacén de evidencias de una ejecución anterior (`maintenance.md` § Evidencias entre ejecuciones): `evidence.py check --root <proyecto>` dice qué hechos cambiaron, incluidos los cambios sin commit, y qué documentos los usan. Lo que no cambió no se vuelve a investigar.
2. **Ubicar las secciones.** En cada documento afectado, busca dónde se mencionan los archivos, rutas, tablas, pantallas o símbolos que cambiaron (`grep -n` sobre el documento) y lee esas secciones y su contexto, no el documento entero. Un documento "por dependencia" se revisa solo en lo que toma del otro.
3. **Leer el código de forma selectiva.** Lee el diff, los archivos cambiados y sus vecinos directos (quien los llama, sus pruebas, sus migraciones), no todo el proyecto, en tandas (`evidence.py snippets`). `scan_project.py` solo hace falta si el cambio agrega un módulo, un servicio o una tecnología, y entonces basta con las secciones de los documentos afectados (`scripts.md` § Secciones del inventario por documento).
4. **Proponer el plan** si toca más de un documento o reescribe secciones: qué documento, qué sección, qué cambia y por qué archivo. Un cambio de una línea evidente (una ruta nueva en la tabla de la API) no necesita aprobación previa.
5. **Editar solo lo afectado,** con parches localizados y el estilo del documento. Un diff de código no prueba que el documento esté mal: si la sección sigue siendo cierta, no se toca, y se dice. No regeneres un documento entero cuando basta con cambiar una sección. Si cambió un hecho del almacén, actualízalo (`add --replace`) y corrígelo en todos sus consumidores.
6. **Actualizar los inventarios** (`.inventario-manual.md`, `.inventario-permisos.md`): elementos nuevos, retirados (`[-]` con motivo) y fuentes renombradas.
7. **Agregar la entrada del CHANGELOG,** si el proyecto lo lleva y el cambio es visible para alguien.
8. **Verificar** con `check_docs.py --files <documentos tocados> --summary` y, si se tocó el manual, `check_ui_texts.py --strict`. Contrasta con el código cada afirmación nueva o cambiada (`claim-review.md`); las de riesgo, con un revisor independiente si tienes subagentes. Si cambiaste un hecho que otros documentos repiten (una ruta, una versión, un límite), búscalo en todos (`grep -rn` sobre `docs/`) y corrígelo donde aparezca.
9. **Marcar como verificado** cada documento revisado: `python scripts/check_drift.py "<proyecto>" --mark-verified <id> … --level Observado`. Marca también los que revisaste y no necesitaban cambios.

**Salida:** los documentos editados, el manifiesto con la nueva línea base y un resumen por documento: qué cambió, qué se revisó sin cambios y qué sigue `desactualizable` y por qué.

**Límites:** no se reescriben secciones que siguen siendo ciertas; no se reorganizan carpetas (eso es REORGANIZE).

## AUDIT

**Cuándo:** "revisa la documentación", "¿qué le falta?", "¿está completa para la auditoría?".

**Entradas:** la ruta del proyecto.

**Pasos:**

1. Corre los verificadores en modo lectura (ver VALIDATE) y `scan_project.py` una vez hacia una carpeta temporal; lee su índice (`--summary`) y, por documento, solo sus secciones (`scripts.md`).
2. Identifica el perfil del proyecto (`project-profiles.md`) y compara los documentos que existen con los que el perfil recomienda. A cada documento que falta dale su prioridad (`project-profiles.md` § Priorizar): un faltante de prioridad baja no es un hallazgo, es una opción.
3. Por cada documento existente, compara sus secciones con la estructura de su guía y revisa su sección "Verificación": conteos, evidencia, pendientes.
4. Haz la revisión de afirmaciones de `claim-review.md`. Sin lista de riesgo del redactor, el revisor la arma: al menos 10 afirmaciones de riesgo por documento (15 en el manual), priorizando las absolutas, los conteos, las negativas, las acciones destructivas y los hechos que repiten varios documentos, más la muestra reproducible de `evidence.py sample`. Si puedes lanzar subagentes, un revisor por grupo de documentos, todos en un mismo turno; un hecho que repiten varios documentos se comprueba una vez. No te fíes de que los scripts den 0 errores: no ven afirmaciones falsas.
5. Revisa las secciones de supuestos y los pendientes según `evidence.md` § Cuando no se puede preguntar.

**Salida:** un informe en el chat (o en una carpeta temporal, si es largo), **no en el repositorio**:

| Documento | Estado | Hallazgos | Severidad | Recomendación |
|---|---|---|---|---|

Severidades: **Alta** (afirmación falsa, secreto expuesto, procedimiento que no funciona), **Media** (falta una sección exigida, cobertura incompleta, ancla rota), **Baja** (estilo, enlaces a mejorar). Cada hallazgo cita archivo y línea del documento y del código. Al final, una lista priorizada de acciones (primero corregir lo falso, después los faltantes de prioridad alta; los de prioridad baja, aparte y con su motivo) y la pregunta de si quiere aplicarlas (eso sería un UPDATE).

**Límites:** no modifica documentos, inventarios, manifiesto ni código. No ejecuta pruebas, servicios ni comandos del proyecto.

## VALIDATE

**Cuándo:** "¿la documentación está al día?", antes de publicar una versión, en CI.

**Pasos:** solo los scripts, todos de solo lectura:

```bash
python scripts/check_docs.py "<proyecto>" --json
python scripts/check_ui_texts.py "<proyecto>" --strict --json      # si hay manual de usuario
python scripts/check_drift.py "<proyecto>" --json                  # si hay manifiesto
```

**Salida:** para cada script, el código de salida y los hallazgos bloqueantes, y un veredicto: **al día** solo si los tres salen con 0. Códigos de salida comunes: `0` sin hallazgos bloqueantes, `1` hay hallazgos, `2` uso incorrecto o error interno (el resultado no vale como aprobación).

**Límites:** no corrige nada, ni siquiera lo trivial. No uses `--mark-verified` en este modo: escribe el manifiesto.

En CI, el job puede correr los mismos comandos y fallar con salida distinta de 0. `check_drift.py` necesita el historial de Git (en GitHub Actions, `fetch-depth: 0`); con un clon superficial, los documentos quedan `no-verificable`.

## REORGANIZE

**Cuándo:** documentos sueltos en `docs/` o en otra estructura, y el usuario quiere la estructura numerada.

**Pasos:**

1. **Inventario de lo que hay:** cada archivo de `docs/` y la carpeta numerada que le corresponde (`style.md` § Estructura de carpetas). Un archivo que mezcla dos documentos se queda donde está o se divide, según decida el usuario.
2. **Inventario de referencias:** busca cada nombre de archivo en `CLAUDE.md`, `AGENTS.md` (incluidos los `@` de importación), el README, los demás documentos, `_sidebar.md`, `mkdocs.yml`, el código (rutas a documentos en mensajes o ayudas), la CI y el manifiesto.
3. **Plan de movimientos** para aprobación, como tabla: origen → destino, y cada referencia que cambia con su archivo y línea. Incluye lo que no se mueve y por qué.
4. Con la aprobación, **mueve con `git mv`** y actualiza cada referencia. Git no guarda renombres: los deduce después comparando el contenido. `git mv` deja claro qué se movió, y un commit con solo los movimientos (sin editar esos archivos) hace muy probable que `git log --follow` y el diff los muestren como renombres; no es una garantía, y por eso las referencias se actualizan en un commit aparte.
5. Actualiza las rutas del manifiesto (`path` y `sources`) y de los inventarios.
6. Verifica con `check_docs.py` (enlaces y anclas) y, si hay manifiesto, `check_drift.py`.

**Salida:** los archivos movidos, las referencias actualizadas, la sugerencia de mensaje de commit y la lista de enlaces externos que pueden romperse (wikis, marcadores, enlaces en tickets), que no se pueden corregir desde el repo.

**Límites:** no se renombran archivos que el usuario no aprobó; no se hace commit salvo que lo pida.
