# Plan de respaldos y recuperación

**Para quién:** TI y el responsable del sistema. También quien lo audita.
**Objetivo:** que nunca se pierda más información de la aceptada y que el sistema vuelva a funcionar en el tiempo acordado, siguiendo pasos ya probados.
**Archivo:** `docs/07-operacion/PLAN-DE-RESPALDOS-Y-RECUPERACION.md`.

## Este documento se escribe casi entero con el desarrollador

El código muestra qué datos existen, pero casi nunca si se respaldan, dónde ni cada cuánto. Por eso:

- **Nunca afirmes que existe un respaldo sin evidencia:** un script, un cron, la configuración del proveedor o la respuesta del desarrollador. Un plan que dice "se respalda a diario" sin que sea cierto es peor que no tener plan.
- **Pregunta temprano** (`SKILL.md`, paso 5) y en una sola tanda: qué se respalda hoy, cómo, dónde y cada cuánto; el RPO y el RTO aceptados; cuándo se probó una restauración por última vez.
- **Si no hay respaldos o nunca se probó una restauración,** el documento lo dice al inicio, como un riesgo, con lo que habría que hacer. No es un `TODO`: es el hallazgo más importante del documento.

## Conceptos

- **RPO** (punto de recuperación): cuánta información se acepta perder, medida en tiempo. Un respaldo diario da un RPO de hasta 24 horas.
- **RTO** (tiempo de recuperación): en cuánto tiempo tiene que volver a funcionar el sistema.

Ambos los decide el negocio, no el código. Si nadie los definió, propón valores coherentes con los respaldos actuales y pide que los confirmen.

## De dónde sale cada dato

| Necesitas | Búscalo en |
|---|---|
| Qué datos tiene el sistema | modelo y diccionario de datos, migraciones, volúmenes del `compose.yml`, buckets de almacenamiento |
| Qué datos son de otro sistema | integraciones: si la fuente de verdad es otro sistema (Odoo, un ERP), el respaldo es suyo; aquí se dice qué se pierde y cómo se reconstruye lo propio |
| Configuración y secretos | variables de entorno, archivos de configuración del servidor (por nombre, nunca su contenido) |
| Respaldos existentes | scripts `backup` o `respaldo`, cron, `pg_dump`, configuración del proveedor (snapshots, point-in-time recovery), documentación existente |
| Cómo se restaura | scripts `restore`, migraciones (si el esquema se recrea desde cero), seeds |

## Estructura

```markdown
# Plan de respaldos y recuperación — <Producto>

**Versión documentada:** `<versión>` · **Última prueba de restauración:** <fecha o "nunca">

<Resumen en tres líneas: qué se respalda, RPO y RTO acordados, y el riesgo principal si lo hay.>

## Índice

## 1. Objetivos de recuperación
<Tabla Activo | RPO | RTO | Quién lo definió y cuándo.>

## 2. Inventario de lo que hay que proteger
<Tabla Activo | Qué contiene | Dónde está | ¿Se puede reconstruir? (desde qué) | Criticidad. Base de datos, archivos subidos,
configuración y secretos, código e imágenes, datos en sistemas externos.>

## 3. Respaldos
<Tabla Activo | Método | Frecuencia | Retención | Dónde queda (fuera del servidor) | Cifrado | Responsable | Cómo se
comprueba que corrió.>

## 4. Restauración
### 4.1. Restaurar la base de datos
<Pasos numerados con comandos exactos, desde conseguir el respaldo hasta verificar que la app funciona.>
### 4.2. Restaurar los archivos
### 4.3. Reconstruir el servidor completo
<Enlace a la guía de despliegue más los pasos propios de la restauración.>

## 5. Escenarios de desastre
<Uno por escenario, con su procedimiento: borrado accidental de datos, base corrupta, servidor perdido, ransomware,
secreto filtrado, caída del sistema externo. Para cada uno: qué se pierde, qué procedimiento de §4 aplica y cuánto tarda.>

## 6. Pruebas de restauración
<Cada cuánto se prueban, cómo, y una tabla Fecha | Qué se restauró | Resultado | Tiempo | Quién.>

## 7. Riesgos y mejoras pendientes
```

## Reglas

- **Un respaldo en el mismo servidor no protege contra la pérdida del servidor.** Si es el único, dilo en §7.
- **Los secretos no se respaldan junto a los datos sin cifrar.** Documenta dónde están por nombre, nunca su valor.
- **Cada procedimiento de restauración tiene comandos exactos y su verificación final.** "Restaurar desde el respaldo" no es un procedimiento.
- **Los datos de un sistema externo no se prometen:** se dice quién los respalda y qué hace esta app si se restauran a una fecha anterior (por ejemplo, llaves de idempotencia que apuntan a registros que ya no existen).

## Verificación

- Cada tabla y bucket del modelo de datos está en el inventario del §2.
- Cada afirmación del §3 tiene su evidencia (archivo o respuesta del desarrollador).
- Corre `check_docs.py`.
