# Mantener la documentación al día

**Para quién:** quien actualiza documentación tras cambios en el código (modo UPDATE) o la valida (VALIDATE).
**Objetivo:** saber qué documentos pueden haber quedado desactualizados, sin releer todo el proyecto, y dejar registro de qué se verificó y cuándo.

## Índice

- [El manifiesto](#el-manifiesto)
- [Línea base](#línea-base)
- [Detectar documentos desactualizables](#detectar-documentos-desactualizables)
- [Evidencias entre ejecuciones](#evidencias-entre-ejecuciones)
- [Migrar inventarios de la versión anterior](#migrar-inventarios-de-la-versión-anterior)
- [Verificación](#verificación)

## El manifiesto

`docs/.manifiesto-docs.json` va en el repositorio, junto a la documentación. Dice de qué archivos sale cada documento:

```json
{
  "schema": 1,
  "documents": [
    {
      "id": "api",
      "path": "docs/04-api/REFERENCIA-DE-API.md",
      "sources": ["apps/api/src/rutas/**", "apps/api/src/esquemas/**"],
      "depends_on": []
    },
    {
      "id": "manual",
      "path": "docs/10-usuario/MANUAL-DE-USUARIO.md",
      "sources": ["apps/web/src/**"],
      "depends_on": ["permisos"]
    }
  ]
}
```

- `id`: corto y estable; es el que se usa en `--mark-verified`.
- `path`: el documento, relativo a la raíz.
- `sources`: patrones relativos a la raíz. `**` cruza carpetas, `*` no; una carpeta sola (`apps/api/src/`) cubre todo su contenido. Sácalos de la tabla "De dónde sale cada dato" de cada guía. Ni demasiado amplios (`**` vuelve todo desactualizable con cualquier cambio) ni demasiado estrechos.
- `depends_on`: documentos cuyo cambio puede afectar a este. Si `permisos` queda desactualizable, `manual` también, "por dependencia".
- `verified`: lo escribe el script; no lo edites a mano.

Los propios documentos y el manifiesto no cuentan como fuentes: editar la documentación no la vuelve desactualizable.

## Línea base

Al terminar un CREATE o un UPDATE, y solo después de revisar el documento contra sus fuentes:

```bash
python scripts/check_drift.py "<proyecto>" --mark-verified api manual --level Observado
python scripts/check_drift.py "<proyecto>" --mark-verified all --level Observado    # todos
```

Registra el commit actual (`HEAD`), la fecha y el nivel de evidencia (`evidence.md`). Si las fuentes tienen cambios sin commit, o el proyecto no usa Git, guarda además la huella SHA-256 de cada archivo revisado: así una verificación hecha sobre archivos modificados no se atribuye al commit. Sube el manifiesto en el mismo commit que la documentación.

`--mark-verified` es la única operación del script que escribe. No la uses en AUDIT ni en VALIDATE.

## Detectar documentos desactualizables

```bash
python scripts/check_drift.py "<proyecto>"
```

| Estado | Significa | Qué hacer |
|---|---|---|
| `sin-cambios` | Ninguna fuente cambió desde la verificación. | Nada. |
| `desactualizable` | Cambió al menos una fuente (en un commit, en el área de preparación, sin preparar, nueva, renombrada o borrada), o un documento del que depende. | Revisar las secciones afectadas. Un cambio no prueba que el documento esté mal. |
| `sin-linea-base` | Nunca se marcó como verificado. | Revisarlo y marcarlo. |
| `no-verificable` | El commit base no existe (clon superficial, historia reescrita), no hay Git ni huellas, o la entrada del manifiesto es inválida. | Revisar a mano y volver a marcar. En CI, clonar con historial completo. |

Salida: `0` si todos están `sin-cambios`, `1` si alguno necesita revisión, `2` si falta el manifiesto o es inválido. Con `--json`, cada documento trae la lista de archivos cambiados y dónde.

El script solo consulta Git (`diff`, `status`, `ls-files`, `cat-file`); no hace `fetch`, `checkout`, `add` ni toca el índice.

## Evidencias entre ejecuciones

El almacén de evidencias (`evidence.py`, `hallazgos.md` § 2) vive en la carpeta de la ejecución, fuera del repositorio. Si el equipo actualiza la documentación seguido, puede conservarlo para que la próxima actualización no investigue de nuevo lo que no cambió:

- fuera del repositorio, en una carpeta estable del equipo, o
- versionado como `docs/.evidencias.jsonl`, con la aprobación del usuario: se comparte con la documentación, así que conviene registrar los hechos sin extracto (los extractos se redactan, pero son código copiado).

En el UPDATE siguiente, `evidence.py check --root <proyecto>` dice qué hechos cambiaron (por hash del rango citado, también sin commit) y qué documentos los usan; complementa a `check_drift.py`, que trabaja por documento y por commit. Un hecho viejo se vuelve a comprobar en el código antes de usarlo.

## Migrar inventarios de la versión anterior

`check_docs.py` es más estricto con `.inventario-manual.md` y `.inventario-permisos.md`. Lo que antes pasaba y ahora da **ERROR**:

- **Enlaces sin ancla.** `→ [Manual](MANUAL-DE-USUARIO.md)` ya no basta: cada elemento enlaza a su sección, `→ [§4.2](MANUAL-DE-USUARIO.md#42-crear-un-pedido)`, y la sección debe existir según el visor.
- **Fuentes que no existen** o que son carpetas, comodines o rutas fuera del repo. La fuente es un archivo concreto; puede llevar línea (`:42`, `:42-60`) o símbolo (`::crearPedido`).
- **Total declarado distinto** de la cantidad de elementos. Actualiza la línea `Total:` o quítala.
- **IDs repetidos.**

Nuevos estados disponibles, además de `[x]` y `[ ]`:

- `[-] … — Excluido: <motivo>` para lo que se decidió no documentar (pantalla interna, función retirada).
- `[?] … — No verificable: <motivo>` para lo que no se pudo comprobar (requiere hardware, licencia o un dato que nadie tiene).

Ninguno de los dos cuenta como cubierto: el informe los muestra aparte y el inventario sigue `INCOMPLETE` mientras existan. Úsalos para decir la verdad, no para cerrar el conteo.

Para migrar: corre `check_docs.py`, corrige cada `inventory-*` que reporte y repite hasta que no quede ninguno.

## Verificación

- Cada documento de `docs/` que tiene fuentes identificables está en el manifiesto.
- Ningún patrón de `sources` es `**` solo.
- Después de un UPDATE, `check_drift.py` sale con 0, o cada documento que sigue desactualizable está explicado en el resumen.
