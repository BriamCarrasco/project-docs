# Manual de usuario

El manual de usuario es la única referencia que tendrá una persona que nunca ha visto el código. Cualquier función, opción o error que no aparezca en el manual, para el usuario no existe o es un misterio. Por eso el manual debe cubrir el **100 % de la funcionalidad que un usuario puede ver o usar**, con calidad de documentación profesional publicada.

**Para quién:** quien usa el sistema día a día (operadores, administradores funcionales, usuarios finales). No sabe ni necesita saber cómo está construido.
**Objetivo:** que pueda hacer cada tarea sin ayuda y que, si aparece un error, sepa qué significa y qué hacer.
**Archivos:** el manual en `docs/10-usuario/MANUAL-DE-USUARIO.md` (o la ubicación que ya use el proyecto, ver `style.md` § Estructura de carpetas) y su inventario al lado, en `docs/10-usuario/.inventario-manual.md`.

El trabajo tiene tres pasos y ninguno es opcional: **inventario → redacción → verificación de cobertura**.

## Paso 1: Inventario exhaustivo (antes de escribir)

Recorre el proyecto completo y arma un inventario de todo lo que el usuario puede ver o tocar. Revisa como mínimo:

- Pantallas, vistas, rutas y menús, incluidos modales, diálogos y estados vacíos
- Formularios: cada campo, sus validaciones, valores por defecto y límites
- Acciones y botones, incluidos los atajos de teclado
- Comandos CLI, subcomandos, flags y argumentos
- Endpoints de API pública, si el usuario los consume
- Archivos de configuración y variables de entorno que el usuario puede modificar
- Roles, permisos y lo que cada rol puede o no puede hacer
- Mensajes de error, advertencias y notificaciones que ve el usuario
- Integraciones externas, importación y exportación de datos
- Requisitos del sistema, instalación, actualización y desinstalación

"Que el usuario puede ver o tocar" define el alcance. Los endpoints internos que solo usa el frontend, las variables de entorno que solo configura TI y las tablas de la base de datos **no** van en el inventario. Van en la referencia de API, la guía de despliegue y el modelo y diccionario de datos, y el manual enlaza a ellos cuando hace falta.

### De dónde sale cada elemento

Empieza por el inventario técnico de `scan_project.py`. Lista las pantallas (`UI screens / views`), las rutas de navegación (`Client-side routes`), los roles y una **muestra** de mensajes. Es solo un punto de partida: la exhaustividad sale de leer el código.

| Necesitas | Búscalo en |
|---|---|
| Módulos y menú | componente de navegación / sidebar / layout (`menu`, `nav`, `sidebar`, `layout`); orden del menú = orden de las secciones del manual |
| Pantallas y URL | router (`app/**/page.tsx`, `pages/`, `<Route path>`, `routes.ts`, vue-router, `urls.py`, vistas Blade/Razor) |
| Modales, diálogos, estados vacíos | componentes `*Dialog`, `*Modal`, `Sheet`, `Drawer`, `confirm(`; ramas `length === 0`, `EmptyState`, textos "No hay…" |
| Campos de cada formulario | el formulario + su esquema de validación (Zod, Yup, Pydantic, class-validator, FormRequest, DataAnnotations): obligatorio, largo máximo, formato, valores permitidos, valor por defecto (`defaultValues`, `default=`) |
| Texto exacto de botones, campos y títulos | el JSX/plantilla o los archivos de i18n (`es.json`, `messages.php`, `.resx`) |
| Atajos de teclado | `onKeyDown`, `useHotkeys`, `keydown`, `Mousetrap`, `accesskey`, `⌘`/`Ctrl+` en textos |
| Comandos CLI | la definición real (argparse, click, typer, commander, yargs, cobra, clap) y su `--help` |
| Roles y qué ve cada uno | guards, middleware, `permisos`, `can()`, `hasRole`, políticas RLS, condiciones que ocultan botones (`rol === 'admin' &&`) |
| Mensajes de error, advertencias, notificaciones | esquemas de validación, acciones/servicios del servidor, `throw`/`raise` con texto para la persona, `toast(`, `alert(`, `notify(`, archivos de errores (`errores.ts`), `raise exception` de triggers SQL, correos y notificaciones push que se envían |
| Estados y transiciones | enums, máquinas de estado, columnas `estado`/`status`, funciones que cambian el estado |
| Efectos automáticos | lo que pasa al guardar: correos, cambios de estado, descuento de stock, transacciones |
| Importación y exportación | botones de carga y descarga, endpoints CSV/XLSX/PDF, columnas esperadas y generadas, plantillas |
| Integraciones | inicio de sesión con terceros (Microsoft, Google), sincronización con otros sistemas que el usuario nota |
| Requisitos e instalación | navegadores soportados, PWA (`manifest`, service worker), app de escritorio o móvil, instaladores, `engines`, comandos de actualización |

Lee también los tests E2E (Playwright, Cypress) si existen: describen los flujos reales de punta a punta.

> **Importante:** Documenta solo lo que la interfaz permite **hoy**. Lo que está a medio construir, detrás de un *feature flag* apagado o en el backend sin pantalla no es funcionalidad del usuario, y no entra ni al inventario ni al manual.

### Formato del inventario

Guarda el inventario en `.inventario-manual.md`, en la misma carpeta del manual, como una lista de verificación agrupada por tipo. Cada elemento lleva la ruta del archivo de código donde se encontró:

```markdown
# Inventario del manual de usuario — <Producto>

Construido desde el código el AAAA-MM-DD. Total: <N> elementos.
Estados: `[ ]` pendiente · `[x]` documentado (con enlace a su sección) · `[-]` excluido (con "Excluido: motivo") · `[?]` no verificable (con "No verificable: motivo").

## Pantallas, vistas y menús
- [ ] Inicio de sesión (`/login`) — `src/app/(auth)/login/page.tsx`
- [ ] Diálogo "Eliminar activo" — `src/components/activos/eliminar-dialog.tsx`
- [ ] Estado vacío del listado de activos — `src/app/activos/page.tsx`

## Formularios y campos
- [ ] Crear activo › campo **Código** (máx. 20, único) — `src/lib/validations/activo.schema.ts`

## Acciones, botones y atajos
- [ ] Atajo `Ctrl+K` (buscador global) — `src/components/buscador.tsx`

## Roles y permisos
## Mensajes de error, advertencias y notificaciones
- [ ] "Selecciona un activo" — `src/lib/validations/asignacion.schema.ts`
## Configuración que el usuario puede modificar
## Importación, exportación e integraciones
## Comandos CLI / API pública (si aplica)
## Requisitos, instalación, actualización y desinstalación
```

Formato de un elemento: `- [x] <ID opcional> <descripción> — `<fuente>` → [§N](MANUAL-DE-USUARIO.md#ancla)`. La fuente es un archivo del repositorio, con línea (`:42`, `:42-60`) o símbolo (`::crearActivo`) opcionales.

Reglas del inventario (`check_docs.py` las verifica):
- **Un elemento por cosa verificable**: un campo, un mensaje, un botón, un estado vacío. "Estados vacíos de Mis proyectos (cargando, sin empleado, sin proyectos…)" son varios elementos, no uno. Un elemento agrupado se puede marcar `[x]` aunque una de sus partes no esté documentada, y entonces la verificación de cobertura deja de servir.
- **Cada elemento nombra el archivo concreto** donde se encontró (`apps/web/src/areas/horas/pantalla.tsx`), no una carpeta ni un comodín (`apps/web/src/**`), y ese archivo debe existir dentro del repositorio. Si aparece en varios archivos, nómbralos todos. Un mismo mensaje va una sola vez; un ID repetido es error.
- **El `Total:` de la cabecera coincide** con la cantidad de elementos. Si no, es error.
- **Lo que no existe no va en el inventario.** "No hay exportación" o "No aplica: no hay CLI" no son elementos: la sección del manual lo dice en una frase.

## Paso 2: Redacción

### Estructura del manual

1. **Introducción**: qué es, para quién es, qué problema resuelve. Incluye las *Convenciones de este documento*.
2. **Requisitos e instalación**: navegador o dispositivo, cómo obtener acceso, cómo instalar (PWA, app, CLI), cómo actualizar y cómo desinstalar. En una aplicación web sin instalación, esta sección cubre los requisitos y el acceso.
3. **Primeros pasos**: iniciar sesión, cambiar la contraseña, recorrer la interfaz general y hacer **un recorrido guiado de principio a fin** de la tarea más representativa, con datos de ejemplo realistas.
4. **Guía por funcionalidad**: una subsección por cada módulo del inventario, en el orden del menú.
5. **Configuración**: todas las opciones en tablas (Nombre | Tipo | Valor por defecto | Descripción). Primero las opciones de la interfaz (preferencias, ajustes) y después, en un apartado de *configuración avanzada*, los archivos y variables que el usuario puede modificar.
6. **Roles y permisos**: una matriz con cada rol y lo que **puede y no puede** hacer, y cómo se asigna un rol.
7. **Referencia de errores**: cada mensaje del inventario, con su causa y su solución.
8. **Solución de problemas y preguntas frecuentes**: problemas que no son un mensaje concreto (no carga, sesión expirada, no veo un botón, sin conexión) y preguntas que surgen del uso real.
9. **Glosario**: cada término de negocio, estado y rol que usa el manual, en orden alfabético.

Las 9 secciones siempre están. Si alguna no tiene contenido (por ejemplo, no hay opciones de configuración), déjala con una frase que lo diga, para que el lector sepa que no se omitió por descuido.

```markdown
# Manual de usuario — <Producto>

**Versión documentada:** `<versión>`

<Qué es, para quién es y qué problema resuelve, en lenguaje de negocio.>

Este manual describe, pantalla por pantalla, cada campo que debes completar, cada botón que debes
presionar y cada mensaje que el sistema puede mostrarte. Para instalar o mantener el sistema, consulta
el [manual de administración y operación](../07-operacion/MANUAL-DE-ADMINISTRACION-Y-OPERACION.md).

### Convenciones de este documento
- **Negrita**: nombre exacto de un botón, campo, pestaña o menú, tal como aparece en la interfaz. Las rutas de menú van separadas por `›`: **Ajustes › Usuarios**.
- `Monoespaciada`: valores literales, direcciones (`/login`), nombres de columnas de un archivo.
- Un asterisco (`*`) junto a un campo indica que es **obligatorio**.
- `> ⚠️ Pendiente de confirmar`: dato que nadie pudo confirmar todavía. Esta línea va solo si quedó alguno.

## Índice
1. [Introducción](#…)
2. [Requisitos e instalación](#…)
3. [Primeros pasos](#…)
4. [Guía por funcionalidad](#…)
   4.1. [<Módulo A>](#…)
   4.2. [<Módulo B>](#…)
5. [Configuración](#…)
6. [Roles y permisos](#…)
7. [Referencia de errores](#…)
8. [Solución de problemas y preguntas frecuentes](#…)
9. [Glosario](#…)

---

## 4. Guía por funcionalidad
### 4.1. <Módulo>
<Para qué sirve, cómo se accede (menú, y la URL solo en una app web) y quién puede usarlo.>
#### 4.1.1. Campos de un <objeto>
<Tabla Campo | Obligatorio | Valor por defecto | Reglas y límites. Se escribe una vez y los procedimientos la referencian.>
#### 4.1.2. Crear un <objeto>
#### 4.1.3. Editar …
#### 4.1.4. Cambiar el estado …   ← tabla de estados y transiciones
#### 4.1.5. Eliminar …
#### 4.1.6. Filtros, búsqueda y orden del listado
#### 4.1.7. Exportar …

## 6. Roles y permisos
| Acción | Administrador | Técnico | Colaborador |
|---|---|---|---|
| Crear activo | Sí | Sí | No |

## 7. Referencia de errores
| Mensaje | Dónde aparece | Causa | Solución |
|---|---|---|---|
| "Selecciona un activo" | Crear asignación ([§4.2.1](#…)) | No se eligió un activo | Elige un activo con estado **Disponible**. |
```

### Cómo documentar cada funcionalidad

Para cada funcionalidad documenta: **para qué sirve**, **cómo se accede**, **los pasos numerados**, **el resultado esperado**, **las limitaciones** y **los errores posibles**.

```markdown
#### 4.2.1. Crear una asignación

Registra que un equipo queda a cargo de una persona o de un departamento. Úsala cada vez que
entregues un equipo. Antes de empezar, el activo debe estar en estado **Disponible**.

**Cómo se accede:** menú **Asignaciones** → **Nueva asignación** (`/asignaciones`), o el botón **Asignar** en la ficha de un activo.

La URL va solo si la persona la ve en la barra del navegador (app web). En una app móvil o de escritorio, las rutas de navegación (`/library`, `ReaderRoute`) son nombres internos que el lector nunca ve: se describe el camino por menús y botones.

1. Haz clic en **Nueva asignación**.
2. En **Activo** *, elige el equipo. Solo aparecen los activos con estado "Disponible".
3. En **Asignar a** *, elige **Colaborador** o **Departamento** y selecciona a quién.
4. Haz clic en **Asignar**.

**Resultado:** la asignación aparece en el listado y el activo pasa automáticamente a estado **Asignado**.
Por ejemplo, al asignar el notebook `NB-0142` a María González, verás la fila
"NB-0142 · María González · Pendiente de entrega".

**Limitaciones:** no puedes asignar un activo que ya está asignado; primero debes registrar su devolución ([§4.2.5](#…)).
Los colaboradores inactivos no aparecen en la lista.

**Validaciones y errores posibles**

| Situación | Mensaje |
|---|---|
| No elegiste un activo | "Selecciona un activo" |
| El activo dejó de estar disponible mientras completabas el formulario | Mensaje del sistema, que se muestra tal cual. |
```

Cada mensaje aparece en la tabla de su funcionalidad **y** en la referencia de errores (sección 7), que es el índice completo para quien busca un mensaje que acaba de ver.

### Normas de redacción

- Dirígete al usuario en **segunda persona** y usa **voz activa**: "Haz clic en **Guardar**", no "Se debe presionar el botón Guardar". Para elegir entre **tú** y **usted** manda la convención del proyecto (`style.md` § Voz): si el proyecto o su interfaz le hablan de usted a la persona ("Elija", "Revise"), el manual también, con "Haga clic en **Guardar**". Nunca mezcles las dos en un mismo documento.
- Escribe los nombres de botones, menús y campos **exactamente** como aparecen en la interfaz: mismas mayúsculas, tildes y puntos suspensivos, copiados del código.
- Copia los mensajes **literales** y entre comillas. Si el mensaje incluye una variable, escribe esa parte en cursiva: "Espera *N* minutos e intenta de nuevo."
- **Las comillas son solo para textos que la app muestra tal cual.** `check_ui_texts.py` busca cada texto entre comillas en el código, así que todo lo que pongas entre comillas tiene que estar en él:
  - Un dato de ejemplo (un nombre, un proyecto, una actividad, lo que la persona escribe) va en `código`: toca la tarjeta `Ampliación Subestación Norte`, escribe `perez soto`.
  - Un texto de la app que muestra datos va con las partes variables como marcador en cursiva: "*Trabajador* · *fecha* · *horas*", no "Juan Pérez · 2026-12-10 · 9 h".
  - Un término de otro sistema (un campo de Odoo, una opción de Windows) va en `código`, no entre comillas ni en negrita: la negrita es solo para la interfaz de este sistema, y `check_ui_texts.py` la busca en el código.
- **La negrita es solo para etiquetas de la interfaz.** `check_ui_texts.py` comprueba cada una. No cuentan como etiqueta (y por eso puedes usarlas para dar formato): los títulos, la negrita de entrada que termina en `:` (**Nota:**, **Resultado:**), una línea entera en negrita y una frase en negrita que termina en `.`, `?` o `!`. Fuera de esos casos, no uses negrita para enfatizar: usa *cursiva*.
- **Si el mensaje de la app trae sus propias comillas,** cópialas tal cual: "Use "Abrir en Outlook" para enviarlo." `check_ui_texts.py` prueba primero la cita completa contra el código. Solo cuando las comillas internas son tuyas (un nombre de archivo de ejemplo, no un texto de la app) van tipográficas: "No se encontró el archivo “informe.pdf”".
- Usa la **misma terminología** en todo el manual y define cada término en el glosario. Si la interfaz dice "Colaborador", no escribas "empleado" ni "usuario" para lo mismo.
- Incluye **ejemplos concretos y realistas** (un código de activo, un nombre, una fecha), no genéricos ("ingrese el valor"). Los datos de ejemplo son ficticios: nunca copies datos de personas reales de seeds o fixtures.
- Escribe para alguien **sin conocimientos técnicos**, salvo en el apartado de configuración avanzada.
- Un paso = una acción. El resultado va justo después.
- Explica el porqué cuando ayuda a evitar errores, por ejemplo: "El mensaje es deliberadamente genérico para no revelar si el email existe".
- No repitas un mismo formulario: descríbelo una vez y referencia con `ver [§4.1.1](#…)`.
- Las advertencias van **antes** del paso al que se refieren.

### Capturas de pantalla

Las capturas ayudan, pero solo si son reales:
- Al inicio, pregúntale al desarrollador si quiere capturas y cómo: tomarlas levantando la app en local, que él las entregue, o ninguna.
- Si la app se puede levantar en local y tienes herramientas de navegador (la skill `run`, `claude-in-chrome` o el navegador integrado), puedes tomarlas con su permiso. Guárdalas en `docs/10-usuario/img/NN-nombre.png`, enlázalas con `![Pantalla de inicio de sesión](img/01-login.png)` y usa datos de demostración, nunca datos reales de personas.
- Si el desarrollador las entregará después, deja un marcador que `check_docs.py` cuenta como pendiente: `> [CAPTURA: Pantalla de inicio de sesión con los campos Email y Contraseña]`. Ponlo solo donde una imagen realmente aclara (pantallas complejas, un botón difícil de encontrar), no en cada paso.

### Lo que no se puede deducir del código

No lo inventes ni lo dejes pendiente: **pregúntaselo al desarrollador** (`SKILL.md` § 3.5). Junta las dudas mientras inventarías y redactas, y hazlas en una tanda al terminar el borrador. Cada pregunta dice qué viste, en qué archivo, y la respuesta que sugiere el código:

> En `apps/api/src/correo.ts` se envía un correo al crear la asignación, pero la plantilla vive en Microsoft Graph. ¿A quién le llega y qué dice? (a) al colaborador, con el detalle del equipo *(recomendada: es lo que sugiere el código)*; (b) a TI; (c) otro.

Casos típicos: un correo cuya plantilla vive en un servicio externo, un comportamiento que depende de datos de producción, un permiso que se decide en otro sistema, la URL de producción o el contacto de soporte.

Solo si el desarrollador no lo sabe o pide dejarlo para después, o si el usuario pidió que no le hicieras preguntas, documenta lo que sí se sabe y marca el resto, indicando quién debe responder. Si el código sugiere una respuesta, inclúyela con palabras del lector, sin rutas de archivo: así quien revise el manual solo tiene que confirmar o corregir.

```markdown
> ⚠️ Pendiente de confirmar: a quién llega el correo de bienvenida. La app sugiere que le llega a la persona asignada (responde: TI).
```

## Paso 3: Verificación de cobertura (obligatoria antes de terminar)

1. Compara el inventario con el manual **elemento por elemento**. Marca cada uno como documentado e indica la sección donde aparece:
   `- [x] "Selecciona un activo" — `src/lib/validations/asignacion.schema.ts` → [§4.2.1](MANUAL-DE-USUARIO.md#421-crear-una-asignación)`
   Usa el formato de ancla del visor del proyecto (ver `style.md` § Anclas).
2. Corre `python scripts/check_docs.py "<proyecto>"`. Además de los enlaces, verifica la cobertura:
   - Es **ERROR** cada elemento sin `[x]`, sin enlace a una sección que exista, con una fuente que no existe o no es un archivo concreto, un `[-]` o `[?]` sin motivo, un ID repetido o un `Total:` que no cuadra.
   - Es **WARN** cada elemento que agrupa varias cosas (sepáralo), una línea o símbolo que no se encuentra en la fuente, y la sección enlazada que no menciona el elemento ("mención débil": revisa que el enlace sea el correcto).
   - Informa el estado: `COMPLETE` solo si todos los elementos están `[x]`. Los `[-]` y `[?]` se informan aparte y dejan el inventario `INCOMPLETE`: excluir algo es una decisión que se dice, no una forma de cerrar el conteo.
   - Esta verificación es **estructural** (cada elemento tiene fuente y sección); que la sección explique bien el elemento sigue siendo trabajo de lectura.
3. Corre `python scripts/check_ui_texts.py "<proyecto>" --strict`. Cada texto citado y cada etiqueta en negrita recibe un estado:

   | Estado | Significa | Qué hacer |
   |---|---|---|
   | `EXACT_MATCH` | Está tal cual en el código (se tolera solo un `.` o `…` final). | Nada. |
   | `TEMPLATE_MATCH` | Calza con un texto con variables (`${n}`, `{0}`, ICU, `%s`). | Nada; revisa que las partes variables estén en *cursiva*. |
   | `PARTIAL_MATCH` | Se parece, pero difiere: texto agregado o cortado, mayúsculas, puntuación. | Corrígelo al texto exacto. Si es correcto (el código lo arma en partes), regístralo en el triaje. |
   | `NOT_FOUND` | No está en el código ni en las traducciones. | Si es de la app, corrígelo. Si es un dato de ejemplo o de otro sistema, cámbialo a `código`. |
   | `NOT_VERIFIABLE` | Es solo marcador (*mensaje del servidor*), o no hay de qué compararlo. | Revísalo a mano y regístralo. |

   El informe da la evidencia (archivo:línea o clave de traducción) de cada coincidencia. La meta es salida 0 con `--strict`.
   - **Código → manual:** revisa cada candidato. Si la persona puede verlo, agrégalo al inventario y al manual. Si es interno (registro del servidor, herramientas de TI, datos de demostración) o la interfaz no puede mostrarlo, descártalo **con su motivo** en el registro de triaje.
   - **Registro de triaje** (`.triaje-textos-ui.md`, junto al manual, en el repositorio): lo revisado a mano, para no revisarlo de nuevo en cada ejecución.

     ```markdown
     # Triaje de textos de interfaz

     ## Candidatos descartados
     - `Error interno del servidor` — solo aparece en el registro del servidor

     ## Citas revisadas
     - `Se guardó el turno de Ana` — el código arma el texto en dos partes (`turnos.ts:88`)
     ```

     Una entrada sin motivo, o que ya no corresponde a nada, aparece en el informe para que se limpie.
4. **No des el manual por terminado** mientras quede algún elemento sin marcar. Si al redactar descubres algo que no estaba en el inventario, agrégalo y documéntalo.
5. En el resumen final informa cuántos elementos tiene el inventario y su estado según `check_docs.py`, los conteos por estado de `check_ui_texts.py`, qué candidatos descartaste y por qué, y menciona si quedó algún `⚠️ Pendiente de confirmar` (solo los que el desarrollador no pudo responder).

Conserva `.inventario-manual.md` en el repositorio: la próxima actualización del manual parte de él y solo agrega lo nuevo.

## Errores que hay que evitar

- Inventar pasos "típicos" que el código no hace (por ejemplo, "recibirás un correo de confirmación").
- Meter en el manual detalles internos: endpoints que solo usa el frontend, tablas o variables de despliegue. Esos van en los documentos técnicos, salvo que el usuario realmente los use.
- Parafrasear mensajes: el usuario busca el texto exacto que vio en pantalla.
- Omitir lo que un rol **no** puede hacer: es justo lo que genera consultas a soporte.
- Resumir o agrupar elementos del inventario para acortar el manual. El objetivo es cubrir todo, no que sea breve.
- **Suponer que una acción se comporta igual desde todos sus puntos de entrada.** Archivar desde el menú puede mostrar un aviso con **Deshacer** y, desde la ficha, solo cerrarla. Abre el código de cada entrada antes de escribir "en los dos casos".
- **Documentar una sola variante de un mensaje.** Un mismo diálogo puede tener dos o más textos según el caso: con o sin carpeta, uno o varios elementos. Busca todas las claves o ramas que lo muestran.
- **Advertencias de borrado incompletas.** Antes de decir qué se pierde al borrar o quitar algo, sigue las cascadas de la base de datos y los borrados explícitos, y enumera todo: progreso, estadísticas, colecciones, favoritos. Si el aviso de la app omite algo, el manual lo dice igual, y se reporta como posible problema del código.
- **Convertir en "supuesto" un texto que la app muestra mal por un bug.** Por ejemplo, argumentos invertidos en un mensaje. Documenta lo que ve hoy la persona, sin citar un texto que la app no muestra, y repórtalo como bug.
- **Rutas de código, nombres de archivo fuente, rutas de navegación internas o niveles de evidencia en el texto para el lector,** incluidos los pendientes. En una app móvil o de escritorio, `/library` o `/settings` son identificadores del código, no algo que la persona vea. Esos datos van en el inventario, el triaje o el resumen final, no en el manual.
