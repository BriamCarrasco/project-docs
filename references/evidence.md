# Niveles de evidencia

**Para quién:** quien escribe cualquier documento de esta skill. El lector lo necesita para saber cuánto puede confiar en cada afirmación.
**Objetivo:** que cada afirmación diga de dónde sale y qué tan comprobada está, para no presentar una suposición, un plan o una configuración como un hecho probado.
**Cuándo se aplica:** a todos los documentos. Es obligatorio en lo que el lector usa para decidir: requisitos, atributos de calidad, respaldos (RPO y RTO), pruebas, despliegue y seguridad. En el manual de usuario no se escribe el nivel (ver § Cómo se escribe).

## Dos preguntas distintas

Cada requisito, capacidad o procedimiento responde dos preguntas por separado:

1. **¿En qué estado está?** Es su **estado**.
2. **¿Cómo sabemos que es así?** Es su **nivel de evidencia**.

No se mezclan. Un requisito puede estar *Implementado* con evidencia *Observado* (está en el código, nadie lo ejecutó) o *Verificado* (una prueba que se corrió lo comprueba). Un requisito *Planificado* puede tener evidencia *Confirmado* (el desarrollador dijo que entra en la próxima fase).

### Estados

| Estado | Significa |
|---|---|
| **Implementado** | El código actual lo hace. |
| **Planificado** | Está en un plan, un issue, una ADR propuesta o un `TODO` del código. Todavía no existe. |
| **Retirado** | Existió y se quitó. El identificador queda con este estado y no se reutiliza. |
| **En revisión** | El código y otra fuente se contradicen (un requisito previo, el manual, una prueba, el desarrollador), o el comportamiento parece un bug. No se resuelve eligiendo una de las versiones: se pregunta. |

### Niveles de evidencia

| Nivel | Significa | Qué lo respalda |
|---|---|---|
| **Verificado** | Se comprobó ejecutándolo, y el resultado quedó registrado. | La salida de una ejecución real: el informe de pruebas, una restauración probada con fecha, el resultado de un comando. Se cita dónde está el registro. |
| **Observado** | Se ve en el código o en la configuración, por análisis estático. Nadie lo ejecutó para esta documentación. | Archivo (y línea, si ayuda): `apps/api/src/servicios/horas.ts`, `compose.yml`. |
| **Confirmado** | Lo validó el desarrollador o el responsable, y no está en el código. | Quién lo confirmó (rol, no nombre) y cuándo. |
| **Inferido** | Una deducción razonable, todavía sin confirmar. | El razonamiento y su fuente. Antes de publicar, se pregunta: lo inferido pasa a *Confirmado* o se borra. |
| **Propuesto** | Una recomendación o un diseño futuro. No es un hecho actual. | Quién lo propone. Siempre en una sección o columna de recomendaciones, nunca mezclado con lo que existe. |
| **No verificable** | No hay evidencia suficiente o no hay acceso para comprobarlo. | Qué falta y quién podría responderlo. |

## Cómo se escribe

Una sola convención en todos los documentos técnicos:

- **En tablas**, una columna `Evidencia` con el nivel y su fuente entre paréntesis:

  | ID | Requisito | Estado | Evidencia |
  |---|---|---|---|
  | RNF-SEG-02 | El sistema debe bloquear el ingreso tras 5 intentos fallidos en 15 minutos. | Implementado | Verificado (`informes/2026-12-17-0.1.0.md`, `auth.test.ts`) |
  | RNF-DIS-01 | El sistema debe estar disponible de 8:00 a 20:00 en días hábiles. | Implementado | Confirmado (responsable del sistema, 2026-12-17) |

- **En bloques** (un requisito, un procedimiento), una línea propia:

  ```markdown
  **Evidencia:** Observado (`apps/api/src/servicios/horas.ts`)
  ```

- **Si un documento es entero de un mismo nivel,** se dice una vez en la cabecera y no se repite en cada fila. Por ejemplo, un diccionario de datos reconstruido desde las migraciones: "Todo lo de este documento es *Observado* en `apps/api/migraciones/`, salvo lo marcado".
- **En el manual de usuario no se escribe el nivel.** El lector no lo necesita: todo lo del manual tiene que estar al menos *Observado* en el código y comprobado con `check_ui_texts.py`. Lo que no lo está se pregunta o se marca como pendiente (ver § Pendientes).
- **Lo *Inferido* no se publica.** Se pregunta antes de terminar. Si nadie lo confirma, se escribe como *No verificable* o se omite.

## Errores frecuentes

Cada uno convierte una falta de evidencia en un hecho:

- **Un script en `package.json` no prueba que funcione.** `"test": "vitest"` es *Observado*. "Las pruebas pasan" solo es *Verificado* con una ejecución registrada.
- **Un archivo de prueba no prueba que pase.** Que exista `horas.test.ts` permite escribir "existe prueba" (*Observado*), no "está probado".
- **Una frecuencia de respaldo programada no es un RPO garantizado.** Un cron diario de `pg_dump` es *Observado*. Para afirmar un RPO de 24 horas hacen falta copias exitosas comprobadas y una restauración probada (*Verificado*).
- **Un comportamiento observado no es un requisito aprobado.** El código dice qué hace el sistema, no si eso es lo que se quería. Un bug reconstruido como requisito queda aprobado sin que nadie lo decidiera: va a *En revisión* y se pregunta.
- **Una configuración no prueba que esté activa.** Un `healthcheck` en `compose.yml` o una regla en `nginx.conf` del repositorio no dicen que producción use ese archivo.
- **Un objetivo no es una medición.** "Responde en menos de 2 segundos" es *Confirmado* si lo acordó el negocio. Solo es *Verificado* con una medición registrada.
- **Una recomendación no es parte del sistema.** "Conviene agregar alertas" va como *Propuesto*, en la sección de riesgos o de mejoras.

## Pendientes y TODO

Esta sección es la fuente única del formato de los pendientes; las demás guías la citan. La regla es la misma en todos los documentos:

1. **Primero busca.** No marques lo que el código, la configuración, las pruebas o la documentación existente responden.
2. **Después pregunta** al desarrollador (`SKILL.md` § 3.5). La respuesta entra como hecho, con evidencia *Confirmado*.
3. **Si no hay respuesta** (el desarrollador no lo sabe o pide dejarlo para después), escribe lo que se sabe como *No verificable* y marca, en el lugar donde aplica, quién debe responder y, si el código sugiere una respuesta, cuál:
   - En los documentos técnicos: `TODO: <qué falta> — responde: <rol>`, o `TODO: confirmar <qué> (el código sugiere <respuesta>, <archivo>) — responde: <rol>`.
   - En el manual de usuario, en palabras del lector y sin rutas de código: `> ⚠️ Pendiente de confirmar: <qué falta>. La app sugiere <respuesta> (responde: <rol>)`; sin respuesta sugerida, se omite la frase del medio.
4. **Nunca rellenes el hueco con algo plausible.** "Se respalda a diario" sin evidencia es peor que "No verificable: no se encontró ningún respaldo; responde: TI".

Un `TODO` sin responsable no sirve: nadie sabe a quién pedírselo.

## Cuando no se puede preguntar

A veces no hay a quién preguntar: el usuario pide explícitamente que no le hagas preguntas (una prueba, una primera versión rápida), o la ejecución no es interactiva. Las reglas de evidencia no cambian: lo *Inferido* sigue sin publicarse. Lo que cambia es qué haces con cada duda.

Clasifica cada duda **antes** de escribirla. No la juntes en una sección "Supuestos sin confirmar" al final del documento: ahí el lector no la ve cuando lee el punto afectado, y suelen terminar mezclados hechos, recomendaciones y dudas reales.

| La duda es… | Qué haces | Cómo queda |
|---|---|---|
| Algo que el código, la configuración o las pruebas responden | Búscalo y compruébalo. No es una duda. | Hecho *Observado*, con su fuente. |
| Algo que parece un bug (el código hace lo contrario de lo que dicen su texto, sus reglas o sus pruebas) | Documenta lo que hace hoy y repórtalo. | *En revisión* en el documento; bug en el resumen final. |
| Una recomendación ("conviene fijar la versión", "lo ideal es custodiar la clave en…") | Escríbela como propuesta, no como hecho. | *Propuesto*, en la sección de riesgos, mejoras o recomendaciones. |
| Un dato que solo sabe una persona (custodia de una clave, URL de producción, intención de un diseño) | Escribe lo que se sabe y marca lo que falta **en el lugar donde aplica**, con la respuesta que sugiere el código. | El marcador con respuesta sugerida de § Pendientes. |

Si el usuario dijo "responde tú con lo que recomiendes", la respuesta recomendada va dentro del `TODO` ("el código sugiere…"), no como hecho. Así el documento sigue diciendo la verdad, y quien lo revise sabe exactamente qué confirmar. En el resumen final, lista estas preguntas como "preguntas que habría hecho", con el documento y la línea de cada una.

`check_docs.py` avisa cuando un documento publica algo *Inferido*, tiene una sección de supuestos o deja un pendiente sin `responde:`.

## Verificación

- Cada afirmación sobre resultados ("pasa", "se restauró", "responde en", "está disponible") tiene evidencia *Verificado* con su registro, o se reescribe con el nivel que sí tiene.
- Ningún requisito de §3 a §7 del SRS describe algo *Planificado* o *Propuesto*.
- No quedan afirmaciones *Inferido* en el documento entregado, ni una sección de "supuestos" que las reúna.
- Cada *No verificable* y cada `TODO` dice quién debe responder.
- Ningún pendiente es algo que el código responde, ni una recomendación disfrazada de pregunta.
- Lo *Propuesto* está en una sección de recomendaciones, riesgos o mejoras, no en la descripción del sistema.

## Qué preguntarle al desarrollador

- Lo *Inferido*, una por una: "Inferí X por Y (archivo). ¿Es así?".
- Si existe un registro de ejecución (informe de CI, bitácora de respaldos, prueba de restauración) para lo que hoy es solo *Observado* y el documento necesita como *Verificado*.
- Cada comportamiento *En revisión*: si es lo que se quiere o es un bug.
