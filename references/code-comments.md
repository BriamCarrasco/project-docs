# Comentarios y docstrings en el código

**Idioma:** uno solo, el que ya predomina en los comentarios del proyecto (inglés si no hay). No se duplican comentarios en dos idiomas.

El objetivo es documentar la **interfaz** y el **porqué**, no narrar el código línea por línea.

## Qué documentar

- Funciones, métodos y clases públicas/exportadas: propósito, parámetros, retorno, errores.
- Módulos: un comentario de cabecera breve si el propósito del archivo no es obvio.
- Lógica no evidente: algoritmos, workarounds, reglas de negocio, "por qué se hace así".

## Qué NO hacer

- No comentes lo obvio (`// incrementa i`).
- No cambies lógica, nombres, formato ni orden del código: solo agrega o corrige comentarios. Si ves un bug, menciónalo en el resumen final en vez de arreglarlo.
- No borres comentarios existentes salvo que sean falsos; en ese caso corrígelos.
- No dupliques información que ya expresan los tipos (en TypeScript no hace falta `{string}` en JSDoc si el parámetro ya está tipado).

## Formato por lenguaje

Respeta el estilo que el proyecto ya use. Si no hay ninguno:

| Lenguaje | Formato |
|---|---|
| JavaScript / TypeScript | JSDoc/TSDoc `/** ... */` con `@param`, `@returns`, `@throws` |
| Python | Docstrings estilo Google (o el que ya use el proyecto: NumPy, reST) |
| Java / Kotlin | Javadoc / KDoc |
| C# | XML doc comments `/// <summary>` |
| Go | Comentario que empieza con el nombre del identificador |
| Rust | `///` y `//!` para módulos |
| PHP | PHPDoc |

## Alcance

En proyectos grandes, empieza por los módulos centrales y la API pública. Si documentar todo implicaría tocar cientos de archivos, documenta lo prioritario y en el resumen indica qué quedó pendiente, o pregunta al usuario antes de seguir.
