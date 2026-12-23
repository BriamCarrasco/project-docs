# Hallazgos antes de escribir

**Para quién:** quien prepara la evidencia antes de redactar: el coordinador en la etapa 1, o quien escribe si no hay subagentes.
**Objetivo:** que los errores se encuentren **antes** de redactar y que cada hecho se compruebe una sola vez. Corregir un documento escrito cuesta más que escribirlo bien, y un hecho mal se copia en cada documento que lo usa.

## Por qué

En una documentación completa de 12 documentos, la revisión final encontró 86 afirmaciones falsas o imprecisas entre 395 (22 %). Casi todas venían de cuatro fuentes que se podían ver antes de escribir:

| Origen | Cantidad | Se evita con |
|---|---|---|
| Citas `archivo:línea` fuera del archivo o en otra línea | ~40 | `check_docs.py` mientras se escribe (ERROR `source-line-out-of-range`); las que apuntan a otra línea dentro del archivo solo se ven abriéndolo (§ 4) |
| Comportamientos que valen con una implementación y no con la otra | ~25 | `scan_risks.py` § not-implemented y la condición de cada hecho |
| Hechos compartidos sin comprobar, copiados en varios documentos | 5 (cada uno en 3 o más documentos) | § 3 |
| Absolutas, conteos y permisos escritos de memoria | ~30 | § 4 |

## 1. Pasada de hallazgos

```bash
python scripts/scan_risks.py "<proyecto>" > "<run>/riesgos.md"
```

Cada línea es un lugar para abrir y confirmar, no un hecho. Ábrelos **en tandas** con `evidence.py snippets` (varios rangos y símbolos por llamada), no de a uno; para ubicar qué rango abrir en un archivo largo, `evidence.py outline`. Por cada sección:

| Sección | Qué confirmar en el código | Qué suele salir mal en el documento |
|---|---|---|
| `not-implemented` | Qué hace cada implementación de la misma función (la otra implementación aparece en la línea). Si una responde 501 y la otra sí hace algo, el comportamiento depende de la configuración | "Al renombrar a un cliente, sus reservas se actualizan" cuando eso solo pasa con la implementación en memoria |
| `env-defaults` | El valor real sin la variable (`DIFFERS`: el código y `compose` dicen distinto) y qué otras condiciones lo cambian | "Sin la variable queda apagado" cuando otra condición lo enciende |
| `retry-keys` | Si la llave de idempotencia es estable entre reintentos o nueva en cada llamada | "Un reintento encuentra la operación anterior" cuando crea otra |
| `name-compare` | Qué pasa después de un renombre: búsquedas, controles de "tiene cosas en su poder" | Reglas que se saltan después de cambiar un nombre |
| `destructive` | Todo lo que borra o sobrescribe una restauración, importación o purga, incluido lo que no vuelve a cargar | "Restaurar recupera todo" cuando vacía una tabla que el respaldo no trae |

Además, a mano (ningún script lo ve bien):

- **Lo que la pantalla ofrece frente a lo que el servidor acepta.** Por cada guardia de ruta, busca el botón que la llama: ¿tiene la misma condición?
- **Reglas que el servidor asegura solo en una entrada.** Crear revisa la sucursal o el propietario, pero editar o eliminar no.
- **Comentarios y documentación existente que contradicen el código.**

## 2. El almacén de evidencias

Los hechos, los hallazgos y el catálogo van a **un solo almacén**, `<run>/evidence.jsonl`, con `evidence.py add` (`scripts.md` § evidence.py). Ya no se escriben secciones "## Hechos compartidos" ni "## Hallazgos" en el inventario: el almacén es la única fuente.

```json
[{"id": "R1", "kind": "finding", "domain": "data", "claim": "Renombrar con la fuente externa no actualiza las reservas",
  "source": "datos/clientes.ts", "symbol": "actualizarCliente", "condition": "solo con la fuente externa",
  "status": "heuristic", "consumers": ["srs", "manual", "api"], "risk": true},
 {"id": "H3", "domain": "data", "claim": "La versión del esquema es 12", "source": "db/schema.sql", "lines": "1",
  "status": "deterministic", "consumers": ["data", "backups"]},
 {"id": "T1", "kind": "term", "domain": "*", "claim": "Carpeta (no «directorio» ni «biblioteca»)"}]
```

- **Una afirmación por registro**, con dominio, fuente relativa, rango (`lines`) o símbolo, **condición** y documentos consumidores. El script calcula los hashes de la fuente y del rango; nunca se escriben a mano.
- **El estado dice cómo se sabe**, y no sube solo: `deterministic` (lo leyó un script), `heuristic` (un patrón: confírmalo), `unverified` (no se comprobó). `model-verified` y `human-confirmed` solo se ponen con `evidence.py verify --by <quién>`. Tener una cita no prueba que la afirmación sea cierta.
- **`risk: true`** en los destructivos, permisos, persistencia, seguridad, configuraciones y excepciones: son los que revisa un revisor independiente (`claim-review.md`).
- Un posible bug se registra como hallazgo, va a la tanda de preguntas y se documenta como lo que hace hoy el código, *En revisión*. Los que encuentren después los redactores y revisores llegan en el campo `problemas_del_codigo` de sus `tasks/<id>.json` (`large-projects.md` § Encargo al redactor).
- Un pedido pequeño (uno o dos documentos, proyecto chico) no necesita almacén: los hechos se comprueban al escribir.

## 3. Hechos revisados antes de repartirlos

1. Cada hecho lleva su ID (`H1`, `R1`, `T1`, o el que genera el script), su fuente y su condición ("con la implementación en memoria", "solo en `compose`", "all").
2. **Los hechos de riesgo** (`risk: true`) los revisa un revisor independiente antes de lanzar la etapa 2, con el formato de `claim-review.md`, sobre el paquete (`evidence.py pack --doc <doc>`) y el código. Lo confirmado se marca con `evidence.py verify --status model-verified --by <revisor>`. El resto no se revisa en esta etapa: se confirma al escribir y en la revisión selectiva.
3. Los documentos citan el ID al repetir un hecho (`<!-- H3 -->` en un documento para usuarios). Al cambiar un hecho, `grep -rn "H3" docs/` y los `consumers` del registro dicen dónde está.
4. Un hecho que se corrige durante la ejecución se corrige en el almacén (`add --replace`) y se avisa a los redactores que siguen trabajando.
5. Si cambia un archivo fuente, `evidence.py check` marca como viejos los hechos cuyo rango cambió (también con cambios sin commit) y los que dependen de ellos; el paquete los deja fuera hasta que se vuelvan a comprobar.

## 4. Comprobar al escribir

El redactor confirma en el código, mientras escribe:

- cada afirmación absoluta ("solo", "nunca", "siempre", "todos"), conteo, límite y permiso;
- en cada una, **si vale con todas las configuraciones** o solo con una;
- cada cita `archivo:línea`, corriendo `check_docs.py --files <su documento>` antes de entregar.

Y devuelve, en su archivo de resultado, su **lista de afirmaciones de riesgo**: las de los tipos de `claim-review.md` § Qué revisar, cada una con línea del documento y `archivo:línea`. El revisor parte de esa lista.

## 5. Muestra temprana, solo con motivo

Pedir 2 o 3 secciones primero y revisar 5 afirmaciones cuesta una revisión adicional. Hazlo solo si hay motivo: el documento tiene muchas afirmaciones de riesgo (acciones destructivas, permisos, sincronización), es el primero de su tipo en el proyecto, o una ejecución anterior encontró más de ~5 % de afirmaciones falsas en ese tipo de documento. No por la extensión ni por el número de documentos.

## 6. Medir

Al cerrar, `cost_report.py` da el consumo por documento, por fase y por agente, y las llamadas. Si la revisión encuentra más de ~5 % de afirmaciones falsas, el problema está en las etapas anteriores (`claim-review.md` § Meta): dilo en el resumen final y anota qué hecho o hallazgo faltó.
