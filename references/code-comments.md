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
- **Cuidado con los comentarios que el compilador o las herramientas leen,** porque cambiarlos cambia el comportamiento: directivas (`// @ts-ignore`, `// eslint-disable-next-line`, `# type: ignore`, `# noqa`, `//go:build`, `#pragma`, `// prettier-ignore`), anotaciones de cobertura (`/* istanbul ignore */`, `# pragma: no cover`), *shebangs* y declaraciones de codificación, comentarios condicionales de HTML y docstrings que se ejecutan (*doctests* de Python, ejemplos de Rust en `///` que corren como pruebas). No los agregues, borres ni muevas; si escribes un ejemplo en un docstring que se ejecuta, debe funcionar.
- **No insertes un comentario entre una directiva y la línea a la que aplica:** `// eslint-disable-next-line` deja de cubrir la línea correcta.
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

## Verificación

- **El diff contiene solo comentarios.** Revísalo completo (`git diff`): ninguna línea de código cambió, ni siquiera espacios o formato. Si el proyecto tiene formateador, no lo corras sobre archivos enteros.
- Si el proyecto tiene lint o comprobación de tipos y su ejecución está autorizada, córrelos y compara con el resultado anterior al cambio: no deben aparecer errores nuevos.
- Cada comentario nuevo describe lo que el código hace hoy. Un comentario que no coincide con el código es peor que ninguno.
- En el resumen final: cuántos archivos y símbolos se comentaron, y qué quedó sin comentar.
