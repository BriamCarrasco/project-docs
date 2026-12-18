# Modelo y diccionario de datos

**Para quién:** quien mantiene el sistema, hace reportes, integra otro sistema o diagnostica un problema de datos.
**Objetivo:** explicar qué datos maneja el sistema y cómo se relacionan (el modelo), describir el esquema **actual** con la condición exacta de cada regla (el diccionario) y traducir los errores de la base de datos a su causa de negocio.
**Archivo:** `docs/03-datos/MODELO-Y-DICCIONARIO-DE-DATOS.md`.

## Fuente

- **Reconstruye el esquema desde las migraciones, en orden cronológico**, no solo desde los modelos del ORM o los tipos generados: las migraciones tienen los `check`, índices parciales, triggers, policies RLS y renombres que el modelo no muestra. Indica en la cabecera cuántas migraciones se leyeron y hasta cuál.
- Complementa con: esquemas del ORM (Prisma, Drizzle, SQLAlchemy, Entity Framework, Eloquent), `database.types.ts`, seeds (solo para entender catálogos; no copies datos personales).
- Si el proyecto no tiene base propia y lee de otro sistema (p. ej. Odoo por API), el "diccionario" es el **mapeo**: tabla Dato de la app | Modelo/campo externo | Lee/escribe | Notas.
- En proyectos grandes, delega la lectura de migraciones a un subagente (ver `large-projects.md`).

## Estructura

```markdown
# Modelo y diccionario de datos — <Producto>

**Versión documentada:** `<versión>`

Estado actual del esquema (<motor>), reconstruido desde las <N> migraciones de `<carpeta>` (última: `<archivo>`).
Si el esquema cambia, este documento se actualiza desde las migraciones nuevas.

## Índice

## 1. Modelo de datos
### 1.1. Entidades
<Tabla Entidad | Qué representa en el negocio | Tabla(s) | Dueño del dato (esta app o un sistema externo).>
### 1.2. Diagrama entidad-relación
<erDiagram de Mermaid con todas las entidades y sus cardinalidades (solo claves y relaciones). Con más de ~25 tablas,
un diagrama por dominio.>
### 1.3. Ciclo de vida
<Por cada entidad con estados: stateDiagram de Mermaid con los estados reales del enum o la columna, y qué acción
(y qué rol) provoca cada transición.>
### 1.4. Datos personales y sensibles
<Tabla Dato | Entidad.columna | Clasificación (personal, sensible, secreto) | Protección (cifrado, hash, RLS) | Retención.>

## 2. Cómo usar este documento para diagnosticar un problema
<Tabla Código / mensaje del motor | Qué significa | Dónde está la regla. Ej.: 23505 unique, 23503 FK, 23502 not null, 23514 check, P0001 raise exception, RLS. Explica dónde se ven los errores reales (logs) si la app los oculta.>

## 3. Convenciones generales
<Nombres, claves primarias (uuid/serial), timestamps, borrado lógico, multi-tenant, auditoría.>

## 4. Tablas
### 4.1. `<tabla>`
<Para qué sirve, en una frase.>

| Columna | Tipo | Nulo | Por defecto | Descripción / reglas |
|---|---|---|---|---|
| `id` | `uuid` | No | `gen_random_uuid()` | PK |
| `estado` | `estado_activo` | No | `'disponible'` | Ver enum `estado_activo` |

**Claves foráneas:** `columna` → `otra_tabla.id` (on delete …)
**Índices y restricciones:** únicos, parciales, `check` con su condición exacta.
**Triggers:** qué hacen y cuándo.
**RLS / permisos:** policy por operación con su condición `using` / `with check`.

## 5. Funciones, procedimientos y triggers
## 6. Enums y catálogos
## 7. Vistas
## 8. Almacenamiento de archivos (buckets, rutas)
## 9. Limitaciones conocidas y particularidades históricas
```

El diagrama entidad-relación (§1.2) es obligatorio: es lo primero que busca quien llega al proyecto. Lleva solo claves y relaciones, no todas las columnas.

Reglas:
- Las condiciones se copian exactas (`check (fecha_fin >= fecha_inicio)`), no se resumen.
- Columnas cifradas o sensibles se describen ("contraseña cifrada con pgcrypto, ver §5") sin incluir claves ni ejemplos reales.
- Si un nombre histórico difiere del actual (renombres en migraciones), documenta ambos: es una fuente típica de confusión.
- **Las cascadas se siguen hasta el final.** Por cada borrado que hace la aplicación, el ciclo de vida (§1.3) dice todo lo que se borra en cadena (`on delete cascade`, borrados explícitos en el código). Ese hecho lo repiten el manual y el plan de respaldos, y tiene que decir lo mismo en los tres.
- **Una cardinalidad sigue a la columna.** Una clave foránea que admite nulo es "cero o uno" (`|o--o{`), no "exactamente uno".
- **La ubicación de la base:** si la decide una biblioteca que no está en el repositorio, no deduzcas la ruta. Escríbela como *No verificable*, con quién puede confirmarla, y usa el mismo texto en todos los documentos que la mencionan.

## Verificación

- **Cobertura:** cada tabla, vista, enum y función del inventario técnico (`scan_project.py` § Data models / tables) y de las migraciones aparece en el documento. Informa en el resumen: "N tablas de N migraciones, todas documentadas".
- Cada estado de §1.3 existe en el enum o en la columna, y cada transición tiene su código.
- Cada mensaje de §2 existe en una migración o en el código.
- Cada afirmación sobre las pruebas de migraciones (desde qué versión, qué pasos) coincide con el valor mínimo y el máximo reales del archivo de pruebas.
- Corre `check_docs.py`.

## Qué preguntarle al desarrollador

- Quién es el dueño de cada dato que viene de otro sistema, y cuál manda si difieren.
- La retención de los datos personales y si hay una obligación legal detrás.
- Los nombres históricos o columnas en desuso que el código no explica.
