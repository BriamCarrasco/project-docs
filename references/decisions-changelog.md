# Decisiones (ADR), CHANGELOG y documentos de apoyo

## Registro de decisiones (ADR)

Un ADR explica **por qué** se eligió algo y qué se descartó. Es lo primero que se pierde cuando el autor se va.

- Ubicación: `docs/02-arquitectura/decisiones/NNNN-titulo-en-kebab.md`, o la carpeta que el proyecto ya use (`docs/decisiones/`, `docs/adr/`). Numeración correlativa de 4 dígitos.
- Si existe una `plantilla.md` en esa carpeta, úsala tal cual. Si existe un `README.md` con un índice, agrega ahí la nueva decisión. El documento de arquitectura (§9) también la enlaza.
- Solo se documentan decisiones **evidentes en el código o confirmadas por el desarrollador**. Si el porqué no está en el código, pregúntalo (`SKILL.md`, paso 5) en vez de inferirlo. Solo si nadie lo sabe se marca: "Contexto inferido del código".
- No crees ADRs retroactivos en masa sin que se pidan; propón la lista y deja que el usuario elija.

Formato (el que ya usa el usuario):

```markdown
# 0017. <Decisión en una frase afirmativa>

- **Estado:** Propuesta | Aceptada | Reemplazada por [0020](0020-…md)
- **Fecha:** AAAA-MM-DD

## Contexto
<El problema y las fuerzas en juego. Hechos, no opiniones.>

## Decisión
<Qué se decidió, en presente. Dónde vive en el código.>

## Descartado
- <Alternativa>: <por qué no>.

## Consecuencias
<Lo que se gana, lo que se paga, lo que queda pendiente.>
```

## CHANGELOG

- Ubicación: `CHANGELOG.md` en la raíz del repositorio, donde lo buscan GitHub, los gestores de paquetes y las herramientas de versionado. La portada de `docs/` lo enlaza.
- Formato [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/): secciones por versión (`## [1.2.0] - 2026-12-01`) con `Agregado`, `Cambiado`, `Corregido`, `Eliminado`, `Seguridad`. En la traducción: `Added`, `Changed`, `Fixed`, `Removed`, `Security`.
- Fuente: `git log --oneline <tag-anterior>..<tag>`, `git tag`, PRs fusionados. Agrupa commits relacionados y escribe para quien usa el sistema, no el hash ni el mensaje crudo.
- Si no hay tags, pregunta qué versiones quiere marcar el usuario o usa `## [Sin publicar]`.
- Cada versión enlaza su informe de pruebas, si existe (`docs/08-pruebas/informes/`).
- Si el CHANGELOG ya existe, solo se agregan las versiones nuevas: las entradas anteriores no se reescriben.

## Portada de la documentación (`docs/README.md`)

```markdown
# Documentación de <Producto>

**Versión documentada:** `<versión>`

<Una frase de qué es.> Elija el documento que necesita:

## Para quien usa el sistema
- **[Manual de usuario](10-usuario/MANUAL-DE-USUARIO.md)** — cómo usar la aplicación día a día, por rol.

## Para quien lo administra y opera
- **[Manual de administración y operación](07-operacion/MANUAL-DE-ADMINISTRACION-Y-OPERACION.md)** — configuración, monitoreo, tareas periódicas e incidentes.
- **[Plan de respaldos y recuperación](07-operacion/PLAN-DE-RESPALDOS-Y-RECUPERACION.md)** — qué se respalda y cómo se restaura.
- **[Guía de despliegue](06-despliegue/GUIA-DE-DESPLIEGUE.md)** — instalar de cero y publicar versiones.
- **[Matriz de roles y permisos](09-seguridad/MATRIZ-DE-ROLES-Y-PERMISOS.md)** — quién puede hacer qué.

## Para quien lo desarrolla
- **[Especificación de requisitos](01-requisitos/ESPECIFICACION-DE-REQUISITOS.md)** — qué hace el sistema y con qué restricciones.
- **[Documento de arquitectura](02-arquitectura/DOCUMENTO-DE-ARQUITECTURA.md)** — cómo está armado y por qué; [decisiones](02-arquitectura/decisiones/).
- **[Modelo y diccionario de datos](03-datos/MODELO-Y-DICCIONARIO-DE-DATOS.md)** — entidades, tablas, columnas y reglas.
- **[Referencia de API](04-api/REFERENCIA-DE-API.md)** — endpoints y ejemplos.
- **[Guía de desarrollo](05-desarrollo/GUIA-DE-DESARROLLO.md)** — levantar el proyecto y hacer un cambio.
- **[Plan de pruebas](08-pruebas/PLAN-DE-PRUEBAS.md)** — qué se prueba y cómo; [informes](08-pruebas/informes/).
- **[Cambios por versión](../CHANGELOG.md)**
```

Cada línea dice **para quién** es el documento, para que el lector no abra uno que no le sirve. Lista solo los documentos que existen.

## CONTRIBUTING

El contenido completo va en la guía de desarrollo (`development.md`). Si el proyecto tiene o necesita `CONTRIBUTING.md` en la raíz, deja ahí un resumen de diez líneas (cómo levantar el proyecto, convención de commits, comandos antes de un PR) con un enlace a la guía.
