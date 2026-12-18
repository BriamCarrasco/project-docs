# Matriz de roles y permisos

**Para quién:** quien administra usuarios, quien audita la seguridad y quien desarrolla una función nueva.
**Objetivo:** que cualquiera responda "¿quién puede hacer esto?" con una tabla, y que esa tabla diga exactamente lo que el sistema hace cumplir, incluido dónde lo hace (servidor, base de datos o solo la pantalla).
**Archivos:**
- `docs/09-seguridad/MATRIZ-DE-ROLES-Y-PERMISOS.md`.
- `docs/09-seguridad/.inventario-permisos.md`: el inventario de cada control del código, que se verifica igual que el del manual de usuario.

Es el documento donde un error es más caro. Un permiso mal documentado hace que alguien dé acceso de más o que una auditoría apruebe algo que el código no protege. Por eso se hace en tres pasos, igual que el manual de usuario.

## Paso 1: inventario de controles

`scan_project.py` § Permission checks lista cada línea donde el código decide quién puede qué:
- guardias de rutas y decoradores (`@PreAuthorize`, `[Authorize]`, `permission_classes`);
- funciones de permiso (`puede…()`, `can…()`, `requireRole()`);
- comparaciones de rol;
- policies RLS y `grant` en SQL.

Es heurístico: recórrelo y completa lo que falte buscando los nombres de los roles en el código.

Guarda el inventario en `docs/09-seguridad/.inventario-permisos.md` con el mismo formato que el del manual de usuario (`user-manual.md`, Paso 1): un elemento por control, con su archivo concreto y su enlace a la fila de la matriz que lo documenta.

```markdown
# Inventario de controles de permisos — <Producto>

Construido desde el código el <AAAA-MM-DD> (versión `<versión>`). Total: <N> controles.

## Servidor
- [x] Informar avance: el ADC no puede — `apps/api/src/servicios/proyectos.ts:118` → [Avance](MATRIZ-DE-ROLES-Y-PERMISOS.md#2-matriz)
- [x] Solo el administrador ve la bitácora — `apps/api/src/auth/guardia.ts`, `apps/api/src/rutas/bitacora.ts` → [Cuentas](MATRIZ-DE-ROLES-Y-PERMISOS.md#2-matriz)

## Base de datos
- [x] Policy `activos_update`: solo admin y técnico — `supabase/migrations/20260723_activos.sql` → [Activos](MATRIZ-DE-ROLES-Y-PERMISOS.md#2-matriz)

## Solo en la pantalla
- [x] El botón "Eliminar" se oculta al lector — `src/components/activos/acciones.tsx` → [Riesgos](MATRIZ-DE-ROLES-Y-PERMISOS.md#4-controles-que-solo-están-en-la-pantalla)
```

**Clasifica cada control por dónde se hace cumplir:**
- **Servidor:** ruta, servicio o middleware.
- **Base de datos:** RLS, trigger o grant.
- **Solo pantalla:** se oculta o desactiva en la interfaz y no hay control equivalente en el servidor.

Para clasificar uno como "solo pantalla", busca su equivalente en el servidor antes de concluirlo. Es el hallazgo más importante del documento.

## Paso 2: la matriz

```markdown
# Matriz de roles y permisos — <Producto>

**Versión documentada:** `<versión>`

<Qué responde este documento. Cómo se asigna un rol (enlace al manual de usuario). Convenciones de la tabla.>

## Índice

## 1. Roles
<Tabla Rol | Nombre en el código | Quién lo tiene (área o cargo) | Qué hace en una frase | Cómo se asigna.>

## 2. Matriz
<Una tabla por módulo. Filas: acciones con el nombre que tienen en la interfaz. Columnas: un rol cada una, más "Se
controla en".>

| Acción | Supervisor | ICO | ADC | Administrador | Se controla en |
|---|---|---|---|---|---|
| Informar avance | ✅ sus proyectos | ✅ | ❌ | ✅ | Servidor: `servicios/proyectos.ts` |
| Marcar una tarea terminada | ❌ | ✅ | ❌ | ✅ | Servidor: `servicios/proyectos.ts` |

## 3. Reglas que limitan los datos visibles
<Más allá de la acción, qué registros ve cada rol (por ejemplo, "el supervisor solo ve los proyectos donde su
empleado es el supervisor"), con dónde se filtra.>

## 4. Controles que solo están en la pantalla
<Tabla Acción | Rol | Qué se oculta | Riesgo. Si no hay ninguno, dilo: también es un resultado.>

## 5. Reglas especiales
<Lo que no es "rol puede o no puede": no cambiar su propio rol, debe quedar al menos un administrador, acciones sobre
uno mismo, bloqueos por estado del registro.>

## 6. Cómo agregar un permiso nuevo
<Dónde se define, dónde se controla en el servidor, dónde en la pantalla y qué prueba agregar.>
```

**Símbolos de la matriz:**
- ✅ puede.
- ❌ no puede.
- ✅ seguido de su condición, cuando hay una ("✅ sus proyectos", "✅ si no está validada").
- Nunca dejes una celda vacía: una celda vacía no dice si el rol no puede o si nadie lo revisó.

## Paso 3: verificación

1. Corre `check_docs.py`. Verifica el inventario igual que el del manual (`user-manual.md` § Paso 3): es **ERROR** cada control sin `[x]`, con una fuente que no existe o no es un archivo concreto, sin enlace a una sección que exista, con ID repetido o con un `Total:` que no cuadra. Un control que se decidió no documentar va `[-]` con "Excluido: motivo"; uno que no se pudo comprobar (por ejemplo, una regla que vive en otro sistema), `[?]` con "No verificable: motivo". Ambos dejan el inventario `INCOMPLETE` y se informan.
2. Cada fila de la matriz tiene al menos un control en el inventario. Una fila sin control es una afirmación sin evidencia: verifícala o pregúntala.
3. Contrasta la matriz con las pruebas: si hay pruebas por rol (por ejemplo, `rutas.test.ts` recorre los roles), cada ✅ y ❌ debería coincidir con ellas. Una diferencia es un hallazgo para el resumen final.
4. Si existe el manual de usuario, sus tablas de "qué puede hacer cada rol" coinciden con la matriz.
5. En el resumen final informa cuántos controles tiene el inventario y cuántos quedan solo en la pantalla.

## Qué preguntarle al desarrollador

- Quién tiene cada rol en la organización (áreas o cargos).
- Si un control que solo está en la pantalla es intencional.
- Si hay permisos que se gestionan fuera de la app (en el sistema externo, en el servidor) y conviene mencionar.
