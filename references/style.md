# Estilo común a todos los documentos

Estas reglas salen de la documentación que el usuario ya escribe a mano (por ejemplo `admin-informatica/docs/` y `control-supervicion/docs/`). Si el proyecto tiene sus propias convenciones (un `docs/convenciones.md`, una `plantilla.md`, un estilo evidente en los docs existentes), **esas mandan** sobre lo de aquí.

## Contenido

- **Se documenta desde la fuente, nunca de memoria.** Cada ruta, campo, mensaje, comando, variable y tabla debe existir en el código. Un manual que describe un botón que no existe le hace perder tiempo a quien lo lee y le quita confianza al resto del documento.
- **Se explica el porqué, no solo el qué.** Las secciones más valiosas son "Stack y por qué", "Piezas no obvias (y por qué son así)", "Descartado". Alguien que mantiene el sistema dentro de un año necesita saber qué no tocar y por qué.
- **Se escribe para diagnosticar.** Cada documento técnico debe ayudar a encontrar la causa de un problema: mensaje que ve el usuario → causa → dónde está la regla en el código → cómo se resuelve.
- **Lo que no se puede saber del código se le pregunta al desarrollador** (ver `SKILL.md`, paso 5), por ejemplo la URL de producción, el contacto de soporte o la política de respaldos acordada con el cliente. Nunca se rellena con algo plausible. Solo si el desarrollador no lo sabe queda marcado: `TODO: <qué falta y quién lo sabe>` en los documentos técnicos y `> ⚠️ Pendiente de confirmar: …` en el manual de usuario.
- **Nada de secretos.** Ni valores de `.env`, ni claves, ni tokens, ni datos personales reales sacados de seeds o fixtures. En los ejemplos se usan placeholders (`<tu-api-key>`, `ana@example.com`).

## Forma

- **Cabecera de cada documento**:
  ```markdown
  # <Tipo de documento> — <Producto>

  **Versión documentada:** `<versión>`   ← de package.json / tag de git; enlazar al release si hay remoto

  <Párrafo: qué cubre este documento y para quién es. Enlaces a los documentos hermanos para lo que NO cubre.>
  ```
- **Índice numerado** con enlaces a cada sección `##` en documentos de más de ~150 líneas.
- **Secciones numeradas** en manuales (`## 1. Introducción`, `### 2.1. Iniciar sesión`). Los documentos cortos de referencia (arquitectura, seguridad, operación) pueden ir sin numerar.
- **Referencias cruzadas** con `§`: `ver [§12.5](#_125-usuarios-solo-administrador)`. Usa el formato de ancla del visor que use el proyecto (ver "Anclas" abajo).
- **Negrita** = texto exacto de la interfaz (botón, campo, menú, pestaña). `Monoespaciada` = valores literales, rutas de URL (`/login`), archivos, comandos, columnas, variables.
- **Notas y advertencias** como cita: `> **Nota:** …`, `> **Importante:** …`. La advertencia va *antes* del paso al que se refiere, no después.
- **Tablas** para todo lo que se consulta (roles, campos, variables, errores, endpoints). Prosa para lo que se lee de corrido (explicaciones, el porqué).
- **Diagramas**: Mermaid o diagramas de texto simples (``` con flechas `──►`), lo que ya use el proyecto. Máximo ~12 nodos por diagrama.

## Voz

- Español neutro y **voz activa**.
- **El trato al lector (tú o usted) lo decide la convención del proyecto**, en este orden:
  1. Lo que digan `CLAUDE.md`, `AGENTS.md`, `CONTRIBUTING` o `docs/convenciones.md` sobre cómo se le habla a la persona (por ejemplo, "mensajes a la persona en usted").
  2. El trato que ya usa la documentación existente.
  3. El trato de los propios textos de la interfaz: si la app le dice "Elija" y "Revise", el manual también usa usted, para que el lector no note el cambio entre la pantalla y el manual.
  4. Si no hay ninguna señal, **tú** ("Haz clic en **Guardar**").
- En documentos técnicos, impersonal o imperativo directo ("Ejecutar…", "Se configura…"). Mantén el que use el proyecto.
- No mezclar voseo, tuteo y usted en un mismo documento.
- Frases cortas. Un paso = una acción.
- En inglés: segunda persona e imperativo ("Open", "Click", "Run").

## Idioma

- Por defecto se escribe **solo en español** (o en el idioma de la documentación existente del proyecto, si es otro). No se generan traducciones por iniciativa propia: duplican el trabajo y el mantenimiento.
- **Solo si el usuario pide una traducción**:
  - El original conserva el nombre simple (`MANUAL-DE-USUARIO.md`); la traducción lleva el sufijo del idioma junto al original (`MANUAL-DE-USUARIO.en.md`). No se traducen los nombres de archivo.
  - Es fiel y completa: mismas secciones, tablas, diagramas y orden. `check_docs.py` compara la estructura del par.
  - Primera línea de ambos archivos: selector de idioma, p. ej. `[Español](MANUAL-DE-USUARIO.md) | [English](MANUAL-DE-USUARIO.en.md)`.
  - No se traducen código, comandos, rutas, identificadores, nombres de tablas/columnas, ni los textos de la interfaz si la app está en un solo idioma (se dejan tal cual y, si ayuda, con la traducción entre paréntesis: **Guardar** (*Save*)).
  - Los enlaces de la traducción apuntan a las traducciones hermanas cuando existen.
- Los comentarios en el código van en el idioma que ya predomina en ellos.

## Estructura de carpetas

La documentación va **en carpetas por tema dentro de `docs/`**, nunca suelta. Las carpetas llevan un número para que se ordenen en el orden en que se lee un proyecto: de los requisitos al uso.

```
README.md                         qué es, inicio rápido, enlace a docs/
CHANGELOG.md                      cambios por versión (en la raíz, donde lo buscan las herramientas)
docs/
├── README.md                     portada: cada documento, para quién es
├── 00-manual-tecnico/            solo si se pide un manual técnico consolidado
│   └── MANUAL-TECNICO.md
├── 01-requisitos/
│   └── ESPECIFICACION-DE-REQUISITOS.md
├── 02-arquitectura/
│   ├── DOCUMENTO-DE-ARQUITECTURA.md
│   └── decisiones/               ADR: NNNN-titulo-en-kebab.md, README.md (índice), plantilla.md
├── 03-datos/
│   └── MODELO-Y-DICCIONARIO-DE-DATOS.md
├── 04-api/
│   └── REFERENCIA-DE-API.md
├── 05-desarrollo/
│   └── GUIA-DE-DESARROLLO.md
├── 06-despliegue/
│   └── GUIA-DE-DESPLIEGUE.md
├── 07-operacion/
│   ├── MANUAL-DE-ADMINISTRACION-Y-OPERACION.md
│   └── PLAN-DE-RESPALDOS-Y-RECUPERACION.md
├── 08-pruebas/
│   ├── PLAN-DE-PRUEBAS.md
│   └── informes/                 AAAA-MM-DD-<versión>.md, uno por ejecución
├── 09-seguridad/
│   ├── MATRIZ-DE-ROLES-Y-PERMISOS.md
│   ├── .inventario-permisos.md
│   └── SEGURIDAD.md              solo si se pide
└── 10-usuario/
    ├── MANUAL-DE-USUARIO.md
    ├── .inventario-manual.md
    └── img/                      capturas: NN-nombre.png
```

Reglas:
- **Los números son fijos por tema**, aunque falten carpetas: un proyecto sin API no tiene `04-api/`, y las demás no se renumeran. Así un enlace o una costumbre ("la operación está en 07") sirve en todos los proyectos.
- **Las imágenes van en un `img/` dentro de la carpeta del documento** que las usa.
- **Los documentos propios del proyecto** que no están en la lista (por ejemplo, `odoo.md` o `ui.md`) van en la carpeta de su tema: una integración en `02-arquitectura/`, un catálogo de piezas de interfaz en `05-desarrollo/`. Si no calzan en ninguna, pregunta dónde van.
- **Los enlaces entre documentos son relativos al archivo:** desde `02-arquitectura/` al modelo de datos es `../03-datos/MODELO-Y-DICCIONARIO-DE-DATOS.md`. `check_docs.py` los verifica así.
- `check_docs.py` avisa si queda un documento suelto en `docs/` cuando el proyecto usa esta estructura.

### Proyectos que ya tienen documentación en otra forma

Mover documentos rompe enlaces: en `CLAUDE.md` (`@docs/arquitectura.md`), en el README, en comentarios del código, en marcadores de las personas. Por eso **no los muevas sin preguntar**:

1. Arma la propuesta: una tabla `Archivo actual → Ubicación nueva`, con cada referencia que habría que actualizar (búscalas con `grep` en todo el repositorio, no solo en `docs/`).
2. Pregunta al desarrollador si se reorganiza.
3. **Si acepta:** mueve con `git mv` (conserva el historial), actualiza todas las referencias, ajusta el `_sidebar.md` o el `mkdocs.yml` y corre `check_docs.py`. Conserva el nombre en minúsculas si el proyecto lo usa (`arquitectura.md` no tiene por qué pasar a mayúsculas): lo que cambia es la carpeta.
4. **Si no acepta:** sigue la estructura existente y pon los documentos nuevos con su misma convención.

## Anclas

Cada visor genera las anclas de los títulos de forma distinta. Detecta cuál usa el proyecto antes de escribir enlaces internos:

- **GitHub / GitLab / VS Code** (por defecto): minúsculas, sin puntuación, espacios → `-`. `### 2.1. Iniciar sesión` → `#21-iniciar-sesión`.
- **Docsify** (hay `docs/index.html` con `docsify`, o `_sidebar.md`): igual, pero si empieza con número se antepone `_`: `#_21-iniciar-sesión`. Si existe `_sidebar.md`, agrega ahí cada documento nuevo. Con documentos en carpetas, Docsify necesita `relativePath: true` en su configuración (`window.$docsify` en `docs/index.html`); sin eso resuelve los enlaces desde la raíz y los relativos se rompen. Si falta, agrégalo y dilo en el resumen.
- **MkDocs** (`mkdocs.yml`): agrega el documento a `nav:`.
