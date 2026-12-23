# Hallazgos antes de escribir

**Para quién:** el coordinador, en la etapa 1, antes de lanzar a los redactores. Sin subagentes, quien escribe.
**Objetivo:** que los errores se encuentren **antes** de redactar y no en la revisión final. Corregir un documento escrito cuesta más que escribirlo bien: hay que releerlo, reescribirlo y buscar el mismo error en los demás.

## Por qué

En una documentación completa de 12 documentos, la revisión final encontró 86 afirmaciones falsas o imprecisas entre 395 (22 %) y corregirlas costó cerca del 15 % de todos los tokens. Casi todas venían de cuatro fuentes que se podían ver antes de escribir:

| Origen | Cantidad | Se evita con |
|---|---|---|
| Citas `archivo:línea` fuera del archivo o en otra línea | ~40 | `check_docs.py` mientras se escribe detecta las que pasan del largo del archivo (ERROR `source-line-out-of-range`); las que apuntan a otra línea dentro del archivo solo se ven abriéndolo (§ 4) |
| Comportamientos que valen con una implementación y no con la otra (la implementación en memoria frente a la conectada a otro sistema) | ~25 | `scan_risks.py` § not-implemented y la lista de hallazgos |
| Hechos compartidos sin comprobar, copiados en varios documentos | 5 (cada uno en 3 o más documentos) | § Hechos verificados |
| Absolutas, conteos y permisos escritos de memoria | ~30 | § Comprobar al escribir |

El escaneo inicial era un mapa y la revisión final, el único filtro riguroso. Esta guía pone el rigor al principio.

## 1. Pasada de hallazgos

```bash
python scripts/scan_risks.py "<proyecto>" > "<temp>/riesgos.md"
```

Cada línea es un lugar para abrir y confirmar, no un hecho. Por cada sección:

| Sección | Qué confirmar en el código | Qué suele salir mal en el documento |
|---|---|---|
| `not-implemented` | Qué hace cada implementación de la misma función (la otra implementación aparece en la línea). Si una responde 501 y la otra sí hace algo, el comportamiento depende de la configuración | "Al renombrar a un cliente, sus reservas se actualizan" cuando eso solo pasa con la implementación en memoria |
| `env-defaults` | El valor real sin la variable (`DIFFERS`: el código y `compose` dicen distinto) y qué otras condiciones lo cambian (una cookie que igual sale `Secure` por https) | "Sin la variable queda apagado" cuando otra condición lo enciende |
| `retry-keys` | Si la llave de idempotencia es estable entre reintentos o nueva en cada llamada | "Un reintento encuentra la operación anterior" cuando crea otra |
| `name-compare` | Qué pasa después de un renombre: búsquedas, controles de "tiene cosas en su poder" | Reglas que se saltan después de cambiar un nombre |
| `destructive` | Todo lo que borra o sobrescribe una restauración, importación o purga (también un *upsert* que pisa lo local), incluido lo que no vuelve a cargar | "Restaurar recupera todo" cuando vacía una tabla que el respaldo no trae |

Además, a mano (ningún script lo ve bien):

- **Lo que la pantalla ofrece frente a lo que el servidor acepta.** Por cada guardia de ruta (`requierePermiso`, decoradores, middleware) busca el botón que la llama: ¿tiene la misma condición? Un botón visible que responde 403 o 501 es un hallazgo.
- **Reglas que el servidor asegura solo en una entrada.** Crear revisa la sucursal o el propietario, pero editar o eliminar no.
- **Comentarios y documentación existente que contradicen el código** (decisiones con otros valores, comentarios viejos).

## 2. La lista de hallazgos

Escribe al final del inventario guardado una sección `## Hallazgos`, junto a los hechos compartidos:

```markdown
## Hallazgos

- **[R1] Renombrar con la fuente externa:** el nombre no llega a las reservas (`datos/clientes.ts:81-89`, `actualizarCliente` solo guarda los datos de contacto). Con la implementación en memoria sí. — Afecta: requisitos, manual, API.
- **[R2] Reintento de una reserva:** cada llamada crea una llave nueva (`externo/reservas.ts:91`): con la fuente lenta, puede reservar dos veces. — Afecta: requisitos, solución de problemas. *En revisión.*
```

- Cada hallazgo con ID (`R1`…), `archivo:línea` confirmado, la condición en que vale y los documentos que afecta.
- Un posible bug se marca *En revisión*, va a la tanda de preguntas y se documenta como lo que hace hoy el código (`claim-review.md` § Después de la revisión).
- Los redactores la reciben en su extracto: `--sections <claves>,catalog,facts,findings`.

## 3. Hechos verificados antes de repartirlos

Un hecho compartido mal se copia en cada documento que lo usa. Antes de lanzar la etapa 2:

1. Cada hecho lleva un ID (`H1`…), su `archivo:línea` y **su condición**: con qué configuración, plataforma o implementación vale ("con la implementación en memoria", "con la fuente externa", "solo en `compose`", "en las dos").
2. Un revisor independiente comprueba la lista completa con el formato de `claim-review.md` § Formato del encargo, sobre el inventario y no sobre un documento. Es una lista corta: revisarla cuesta poco y un error ahí se multiplica.
3. Los documentos citan el ID cuando repiten un hecho (`[H3]` en un comentario HTML `<!-- H3 -->` si el documento es para usuarios). Si un hecho cambia, `grep -rn "H3" docs/` encuentra todos los lugares.
4. Un hecho que se corrige durante la ejecución se corrige en la lista **y** se avisa a los redactores que siguen trabajando.

## 4. Comprobar al escribir

El redactor (`large-projects.md` § Formato del encargo) confirma en el código, mientras escribe:

- cada afirmación absoluta ("solo", "nunca", "siempre", "todos"), conteo, límite y permiso;
- en cada una, **si vale con todas las configuraciones** o solo con una (la pregunta que más errores habría evitado);
- cada cita `archivo:línea`, corriendo `check_docs.py --files <su documento>` antes de entregar: un `source-line-out-of-range` es un error que no debe llegar a la revisión.

Y devuelve, junto con el documento, su **lista de afirmaciones de riesgo**: las de los tipos de `claim-review.md` § Qué revisar, cada una con línea del documento y `archivo:línea`. El revisor parte de esa lista.

## 5. Muestra temprana

Con las 2 o 3 primeras secciones de cada documento grande (más de ~300 líneas), un revisor comprueba 5 afirmaciones y le devuelve al redactor qué tipo de error está cometiendo, si hay alguno. Cuesta una fracción de la revisión final y corrige el rumbo antes de que el error se repita en el resto del documento. En documentos chicos no hace falta.

## 6. Medir

Al cerrar, `cost_report.py` da los tokens por etapa. La meta es que la etapa de corrección quede bajo ~5 % y que la revisión final encuentre menos de ~5 % de afirmaciones falsas (`claim-review.md` § Meta). Si no, el problema está en las etapas anteriores: dilo en el resumen final y anota qué hallazgo o hecho faltó.
