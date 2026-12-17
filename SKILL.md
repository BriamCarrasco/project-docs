---
name: project-docs
description: >-
  Documenta proyectos de software en Markdown a partir del código real, en carpetas dentro de docs/:
  especificación de requisitos (SRS), arquitectura (SAD) con diagramas Mermaid, modelo y diccionario de datos,
  API, guía de desarrollo, guía de despliegue, manual de usuario, manual de administración y operación, plan de
  respaldos y recuperación, plan e informe de pruebas, matriz de roles y permisos, README, CHANGELOG, ADR y
  comentarios en el código. Úsala siempre que el usuario pida documentar un proyecto, sistema, módulo o API,
  escribir o actualizar cualquiera de esos documentos o un manual técnico, o "dejar documentado" algo para el
  equipo, el cliente, TI o una auditoría, aunque no diga "documentación". También para revisar, completar,
  reorganizar o poner al día documentación existente. Triggers: "documenta el proyecto", "manual de usuario",
  "requisitos", "diccionario de datos", "matriz de permisos", "plan de pruebas", "respaldos", "cómo se
  despliega", "README", "document this repo".
---

# Project Docs

Produce documentación en Markdown que una persona pueda **usar**: un usuario que hace su trabajo sin pedir ayuda, un técnico que instala el sistema de cero, alguien que diagnostica un error a las 2 a. m. Esa utilidad depende de una sola cosa: que todo lo escrito sea **cierto para el código actual**. Un manual con un botón que no existe o un comando que falla hace que el lector deje de confiar en todo el documento. Por eso esta skill trabaja desde el código, verifica con scripts y marca con `TODO:` lo que no puede saber, en vez de inventarlo.

Todo se entrega como archivos `.md` dentro del repositorio. No se exporta a Word ni a PDF.

> Las rutas de scripts y referencias son relativas al directorio de esta skill.

## Qué documento corresponde a cada pedido

| El usuario pide… | Documento (en `docs/`) | Guía |
|---|---|---|
| "documenta el proyecto" (sin más detalle) | el conjunto que aplique (ver abajo) | todas las que apliquen |
| requisitos / SRS / qué debe hacer el sistema | `01-requisitos/ESPECIFICACION-DE-REQUISITOS.md` | `references/requirements.md` |
| arquitectura / SAD / cómo está armado | `02-arquitectura/DOCUMENTO-DE-ARQUITECTURA.md` | `references/architecture.md` |
| decisiones / ADR | `02-arquitectura/decisiones/NNNN-*.md` | `references/decisions-changelog.md` |
| modelo de datos / tablas / diccionario | `03-datos/MODELO-Y-DICCIONARIO-DE-DATOS.md` | `references/data-dictionary.md` |
| endpoints / API / CLI / librería | `04-api/REFERENCIA-DE-API.md` | `references/api.md` |
| guía de desarrollo / onboarding / CONTRIBUTING | `05-desarrollo/GUIA-DE-DESARROLLO.md` | `references/development.md` |
| cómo se instala / despliega | `06-despliegue/GUIA-DE-DESPLIEGUE.md` | `references/deployment.md` |
| administración / operación / incidentes | `07-operacion/MANUAL-DE-ADMINISTRACION-Y-OPERACION.md` | `references/operations.md` |
| respaldos / recuperación / continuidad | `07-operacion/PLAN-DE-RESPALDOS-Y-RECUPERACION.md` | `references/backup-recovery.md` |
| plan de pruebas / informe de pruebas | `08-pruebas/PLAN-DE-PRUEBAS.md`, `08-pruebas/informes/AAAA-MM-DD-<versión>.md` | `references/testing.md` |
| roles / permisos / quién puede qué | `09-seguridad/MATRIZ-DE-ROLES-Y-PERMISOS.md` + `.inventario-permisos.md` | `references/permissions.md` |
| manual de usuario / guía de uso / instructivo | `10-usuario/MANUAL-DE-USUARIO.md` + `.inventario-manual.md` | `references/user-manual.md` |
| manual técnico (un solo documento) | `00-manual-tecnico/MANUAL-TECNICO.md` | `references/deployment.md` § Manual técnico consolidado |
| documentación técnica (sin pedir un único archivo) | 02, 03, 04, 05, 06 y 09 | sus guías |
| README / CHANGELOG / portada de docs | `README.md`, `CHANGELOG.md` (en la raíz), `docs/README.md` | `references/readme.md`, `references/decisions-changelog.md` |
| comentarios / docstrings / JSDoc | en los archivos fuente | `references/code-comments.md` |

La estructura completa de carpetas y cómo reorganizar un proyecto que ya tiene documentación está en `references/style.md` § Estructura de carpetas.

**"Documenta el proyecto"** sin más detalle cubre README, la portada `docs/README.md` y cada documento de la tabla que aplique:
- requisitos, arquitectura, guía de desarrollo y plan de pruebas, siempre;
- modelo de datos, si hay base de datos propia o un mapeo a otro sistema;
- API, si expone endpoints, una librería o una CLI;
- despliegue, operación y respaldos, si hay algo que desplegar;
- matriz de permisos, si hay más de un rol;
- manual de usuario, si tiene interfaz para personas;
- CHANGELOG, si hay versiones o tags.

Quedan fuera, salvo que se pidan: los comentarios en el código (tocan archivos fuente), el informe de pruebas (requiere ejecutar las pruebas) y los ADR retroactivos.

Como siempre salen muchos documentos grandes, **confirma el alcance antes de empezar** con una pregunta: la lista de lo que aplica, tu recomendación y la opción de elegir una parte. Omite lo que no aplica (un script sin API no lleva referencia de API; un proyecto de 5 archivos lleva la arquitectura como sección del README) y dilo en el resumen final.

Lee siempre `references/style.md` antes de escribir: tiene las convenciones comunes (cabecera, numeración, voz, idiomas, estructura de carpetas, anclas).

### Todos los documentos tienen el mismo nivel de exigencia

Cada guía de `references/` sigue el mismo patrón, y ninguno se escribe sin él:
- **De dónde sale cada dato:** fuentes concretas en el código, nunca de la intuición.
- **Estructura:** las secciones del documento, con lo que va en cada una.
- **Verificación:** cómo comprobar que el documento está completo contra el código, con un conteo que va al resumen final (rutas, tablas, controles de permiso, archivos de prueba, requisitos).
- **Qué preguntarle al desarrollador:** lo que el código no puede responder.

Lo que se puede contar, se cuenta: el manual de usuario y la matriz de permisos llevan su inventario en el repositorio, y `check_docs.py` verifica su cobertura.

### El manual de usuario es exhaustivo

El manual de usuario es la única referencia de alguien que nunca vio el código: lo que no está en el manual, para esa persona no existe. Por eso cubre el **100 % de lo que un usuario puede ver o usar** y se hace en tres pasos obligatorios, detallados en `references/user-manual.md`:

1. **Inventario exhaustivo** de pantallas, formularios y campos, acciones y atajos, roles, mensajes, configuración, importación y exportación, e instalación. Se guarda en `docs/10-usuario/.inventario-manual.md` como lista de verificación, con la ruta de código de cada elemento.
2. **Redacción** con la estructura de 9 secciones de la guía. Cada funcionalidad incluye para qué sirve, cómo se accede, los pasos, el resultado, las limitaciones y los errores posibles.
3. **Verificación de cobertura**: cada elemento del inventario queda marcado `[x]` y enlazado a su sección. `check_docs.py` lo comprueba y `check_ui_texts.py` cruza los textos del manual con los del código. El manual no está terminado mientras quede un elemento sin marcar.

## Flujo de trabajo

### 1. Inventario

```bash
python scripts/scan_project.py "<ruta del proyecto>" > "<carpeta temporal>/inventario.md"
```

Escríbelo en una carpeta temporal (el scratchpad de la sesión o `%TEMP%`), nunca dentro del repo. Este inventario técnico es distinto de los inventarios de cobertura (`.inventario-manual.md`, `.inventario-permisos.md`), que sí van en el repo. Te da el stack, scripts, puntos de entrada, variables de entorno con su ubicación, rutas HTTP con archivo:línea, pantallas, rutas de navegación, roles, controles de permisos con archivo:línea, mensajes, modelos/tablas, migraciones, tareas programadas, docs existentes, tests, CI y el árbol de carpetas. La detección es heurística: úsalo como mapa y verifica en el código lo que vayas a afirmar.

El inventario también lista los **archivos sensibles** (`.env`, claves, tokens, certificados). No los abras ni copies su contenido, aunque estén en el proyecto: la documentación se comparte y un secreto filtrado ahí es difícil de retirar. Las variables se documentan por nombre y propósito, con los valores de `.env.example` o placeholders.

### 2. Leer el proyecto

Además de lo que indique el inventario, lee primero:
- `CLAUDE.md`, `AGENTS.md`, `CONTRIBUTING`, `docs/convenciones.md`: convenciones y reglas del proyecto.
- La documentación existente completa, para respetar su estilo, sus nombres de archivo y su visor (Docsify, MkDocs, GitHub).
- Los puntos de entrada, el router/menú, los esquemas de validación y las migraciones, según el documento.

Cada guía de `references/` tiene una tabla "De dónde sale cada dato" para su documento.

### 3. Documentación existente: actualizar, no reemplazar

Si ya hay documentación:
- Conserva lo correcto, incluido el estilo y las secciones propias del autor.
- Corrige lo desactualizado (comandos, rutas, campos, mensajes, versiones). Compara contra el código, no contra tu intuición.
- **Completa lo que falta, hasta el nivel de la guía.** Un documento existente no cubre su tema solo por existir: un `arquitectura.md` de seis secciones no es todavía el documento de arquitectura. Por cada documento existente:
  1. Identifica a qué documento de la tabla corresponde. Puede corresponder a dos, como un `operacion.md` que mezcla despliegue y operación.
  2. Compara sus secciones con la estructura de la guía y anota las que faltan, por ejemplo "sin contexto, contenedores, atributos de calidad ni riesgos".
  3. Incluye esa brecha en la pregunta de alcance, como una opción más ("Completar arquitectura.md hasta el nivel del documento de arquitectura: faltan…"). Si un archivo mezcla dos documentos, ofrece separarlo o completarlo donde está.
  4. Si te dicen que sí, agrega las secciones que faltan **dentro del archivo existente**, con su estilo, sin reescribir lo que ya está bien.
  5. **Excepción: un documento que `CLAUDE.md` o `AGENTS.md` importa con `@`** se carga entero en cada sesión de Claude Code. Si completarlo lo alarga mucho, ofrece escribir el documento completo en un archivo aparte y dejar el importado como resumen que lo enlaza.
- Mantén los nombres de archivo existentes (`docs/arquitectura.md` no se convierte en `docs/ARQUITECTURA.md`).
- Para mover archivos usa `git mv`, no `mv` ni un script: así git conserva el historial de cada documento y el diff muestra un renombre en vez de un archivo borrado y otro nuevo.
- **Si los documentos están sueltos en `docs/` o en otra estructura,** no los muevas por tu cuenta: propón la reorganización a la estructura de carpetas, con cada archivo y cada referencia que cambia, y pregunta (`style.md` § Proyectos que ya tienen documentación en otra forma). Mover rompe enlaces en `CLAUDE.md`, el README y el código.
- Anota cada cambio relevante para el resumen final.

### 4. Escribir

Por cada documento: lee su guía en `references/`, sigue su estructura y las reglas de `style.md`.

Si el encargo es grande (3 o más documentos grandes, más de ~150 archivos de código, muchas pantallas o migraciones) y puedes lanzar subagentes, lee `references/large-projects.md` y reparte el trabajo en paralelo.

### 5. Preguntar al desarrollador (en vez de dejar pendientes)

Lo que el código no responde **se pregunta**, no se deja marcado. Un `TODO` o un "pendiente de confirmar" obliga después a alguien a volver al documento y completarlo a mano, y es justo lo que esta skill debe evitar.

- **Primero busca.** No preguntes lo que el código, la configuración, los tests o la documentación existente responden.
- **Junta las dudas y pregunta en tandas**, no una por una:
  - **Al inicio, antes de escribir el primer documento**, solo lo indispensable que ningún código tiene y que el documento pedido necesita: la URL de producción, el contacto de soporte, si se pueden tomar capturas levantando la app, para quién es el manual. Si lo preguntas después de redactar, terminas reescribiendo.
  - **Al terminar el borrador**, todas las dudas que quedaron, en una sola tanda.
- **Cómo preguntar:**
  - Cuando la respuesta tiene opciones claras, usa la herramienta de preguntas (AskUserQuestion: hasta 4 preguntas por llamada, en varias rondas si hace falta). Pon primero, como recomendada, la opción que sugiere el código, para que baste con confirmar.
  - Para datos abiertos (una URL, un correo, un nombre), usa una lista numerada en el chat y espera la respuesta.
  - Cada pregunta dice qué encontraste, en qué archivo, y qué necesitas, para que se pueda responder sin abrir el código.
- **Si una respuesta llega vacía** (eligió "Otro" sin escribir nada, o respondió otra cosa), vuelve a preguntar en ese momento, en el chat. No sigas con un texto de relleno.
- **Integra cada respuesta como un hecho** en el documento, no como "según el desarrollador". Si la respuesta contradice el código, avísale: puede ser un bug.
- **El marcador queda solo como último recurso:** `TODO:` en los documentos técnicos y `> ⚠️ Pendiente de confirmar:` en el manual de usuario. Se usa únicamente si el desarrollador no lo sabe o pide dejarlo para después, y dice quién debe responderlo.
- **Si no puedes preguntar** (eres un subagente o la ejecución no es interactiva), no marques: devuelve las preguntas a quien te encargó el trabajo.

### 6. Idioma

Escribe en **español** (o en el idioma de la documentación existente, si es otro). **No traduzcas** salvo que el usuario lo pida explícitamente. Si lo pide, la traducción va al lado del original con sufijo (`MANUAL-DE-USUARIO.en.md`), con la misma estructura y un selector de idioma en la primera línea de ambos archivos. Detalles en `style.md` § Idioma.

### 7. Verificar

```bash
python scripts/check_docs.py "<ruta del proyecto>"
python scripts/check_ui_texts.py "<ruta del proyecto>"     # solo si hiciste el manual de usuario
```

Detecta enlaces y anclas rotos (incluido el formato de Docsify), bloques de código sin cerrar, `npm run`/`make` que no existen, textos con pinta de secreto, pares de idiomas con estructura distinta o sin traducción, `TODO`, `⚠️ Pendiente de confirmar`, capturas pendientes y secciones vacías. Si existe un inventario de cobertura (`.inventario-manual.md`, `.inventario-permisos.md`), también lo verifica: es **ERROR** cada elemento sin marcar, sin enlace a su sección o sin el archivo concreto donde se encontró, y es **WARN** cada elemento que agrupa varias cosas. Corrige todos los **ERROR** y separa los elementos agrupados. Un **WARN** de `TODO` o de pendiente solo puede quedar si el desarrollador no tenía la respuesta (paso 5).

`check_ui_texts.py` cruza el manual con los textos reales de la app en las dos direcciones:
- **Manual → código:** cada texto citado entre comillas en el manual debe existir en el código. Si no aparece, o es un mensaje inventado o parafraseado (corrígelo), o es un dato de ejemplo o un término de otro sistema (cámbialo a `código` o a *marcador*). La meta es 0.
- **Código → manual:** las frases que la app muestra y el manual no menciona. Revisa cada una: documéntala, o descártala si es interna (registro del servidor, herramientas de TI, datos de demostración) o si la interfaz no puede mostrarla.

Además, revisa a mano:
- Una muestra de afirmaciones concretas contra el código: 3–5 mensajes de error, campos obligatorios, permisos por rol y comandos.
- Coherencia entre documentos: los mismos nombres de módulos, roles y estados en todos.
- Si tocaste código (comentarios): que el diff solo tenga comentarios, y corre lint o typecheck si el proyecto los tiene.
- Que cada guía usada tenga cumplida su sección "Verificación", con sus conteos.
- Si hay `_sidebar.md` (Docsify), `mkdocs.yml` o un índice en `docs/README.md`, agrega los documentos nuevos. Con carpetas y Docsify, revisa `relativePath: true` (`style.md` § Anclas).

### 8. Resumen final

Termina con un resumen corto:
- Documentos creados y modificados, con sus rutas.
- Documentos omitidos y por qué.
- Qué preguntaste al desarrollador y dónde quedó cada respuesta.
- Si quedó algún `TODO`, `⚠️ Pendiente de confirmar` o captura sin tomar: cuál es, en qué sección y quién debe responderlo (solo los casos en que el desarrollador no tenía la respuesta).
- Los conteos de verificación de cada documento: rutas de API documentadas, tablas, controles de permiso (y cuántos solo en la pantalla), archivos de prueba, requisitos y su cobertura de pruebas.
- Si hiciste el manual de usuario: cuántos elementos tiene el inventario, la confirmación de que todos están cubiertos (según `check_docs.py`) y qué candidatos de `check_ui_texts.py` descartaste y por qué.
- Problemas que encontraste en el código mientras documentabas (validaciones inconsistentes, textos con errores, permisos que solo se controlan en la pantalla). Repórtalos, no los arregles: el encargo es documentar.

## Errores a evitar

- **Inventar para completar una plantilla.** Si a una sección le falta información, pregúntala (paso 5). Si no existe, la sección se omite o dice que no aplica. Una plantilla con relleno genérico ("El sistema es robusto y escalable") es peor que una sección menos.
- **Parafrasear la interfaz.** Botones, campos y mensajes van con el texto exacto del código; el lector busca lo que vio en pantalla.
- **Documentar lo planeado como si existiera.** Lo que está en un plan, un TODO del código o un feature flag apagado no es funcionalidad.
- **Confundir audiencias.** El manual de usuario no habla de endpoints internos ni de tablas (solo de la API o la configuración que el propio usuario usa). El manual técnico no explica cómo hacer clic en un botón.
- **Copiar datos reales.** Ni secretos, ni correos o nombres de personas sacados de seeds, fixtures o logs. Usa ejemplos ficticios.
- **Dejar pendientes que se podían preguntar.** Cada `TODO` que el desarrollador podía responder en el momento es trabajo manual que le dejas para después.
- **Reemplazar en vez de actualizar** documentación existente que el autor escribió a mano.
- **Anclas del formato equivocado.** Docsify antepone `_` a las anclas que empiezan con número; GitHub no. Revisa `style.md` § Anclas.
