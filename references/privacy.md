# Privacidad y datos personales

**Para quién:** el responsable de los datos en la organización, quien audita el cumplimiento y quien desarrolla una función que guarda o envía datos de personas.
**Objetivo:** dejar escrito qué datos personales trata el sistema, para qué, cuánto tiempo, cómo se borran y a quién se envían, separando lo que el código hace de lo que la organización decidió y de lo que la ley exige.
**Archivo:** `docs/09-seguridad/PRIVACIDAD-Y-DATOS-PERSONALES.md`. Solo se escribe si se pide o si el sistema guarda datos de personas y el perfil lo recomienda (`project-profiles.md`).

## Qué va aquí y qué no

| Tema | Dónde va |
|---|---|
| Tablas, columnas y tipos | **Modelo y diccionario de datos** (`03-datos/MODELO-Y-DICCIONARIO-DE-DATOS.md`). Aquí se enlaza cada entidad, no se repiten sus columnas |
| Quién puede ver o editar cada dato | **Matriz de roles y permisos** |
| Respaldos y cuánto se guardan | **Plan de respaldos y recuperación**: un dato "borrado" sigue en los respaldos hasta que estos vencen; aquí se dice y se enlaza |
| Protección técnica (cifrado, accesos) | **Seguridad** (`security.md`) |
| Datos personales, finalidades, retención, borrado, responsables, integraciones que reciben datos | **Aquí** |

## De dónde sale cada dato

| Necesitas | Búscalo en |
|---|---|
| Datos personales | modelo de datos (§ Datos personales de `data-dictionary.md`), esquemas de validación de formularios, columnas como `nombre`, `rut`, `correo`, `telefono`, `direccion`, `ip`, `ubicacion`, `foto` |
| Acceso al dispositivo (app móvil o de escritorio) | `scan_project.py`, categoría `device_permission`: permisos del `AndroidManifest.xml` y textos `NS…UsageDescription` de iOS. Cada uno se explica: qué pide, para qué y qué pasa si el usuario lo niega. No van en la matriz de roles |
| Datos en logs | configuración del logger, lo que se escribe en la bitácora (usuario, IP, acción) |
| Finalidad | la pantalla o el servicio que usa cada dato; la finalidad declarada se pregunta |
| Retención | tareas programadas que borran o anonimizan, `DELETE ... WHERE fecha <`, TTL de índices, rotación de logs |
| Borrado | endpoints o pantallas de eliminación, borrado lógico (`deleted_at`, `activo = false`) frente a borrado físico, cascadas |
| Integraciones | clientes HTTP, SDK de terceros (correo, analítica, almacenamiento), webhooks: qué campos se envían |
| Consentimiento y avisos | textos de la interfaz (casillas, avisos de privacidad), rutas `/privacidad` |
| Ubicación de los datos | región del proveedor de base de datos o de nube, si está en la configuración; si no, se pregunta |

## Estructura

```markdown
# Privacidad y datos personales — <Producto>

**Versión documentada:** `<versión>`

<Qué cubre y qué no (no es una política de privacidad para el público ni una opinión legal).>

## Índice

## 1. Responsables
<Responsable de los datos (área u organización), encargado del tratamiento si hay un proveedor, contacto para
solicitudes de las personas. Solo lo que el desarrollador confirme.>

## 2. Datos personales tratados
<Tabla Dato | Entidad (enlace al diccionario) | De quién (empleados, clientes…) | Sensible (sí/no) | Origen en el código.>

## 3. Finalidades
<Tabla Finalidad | Datos que usa | Pantalla o proceso | Nivel de evidencia.>

## 4. Retención y borrado
<Tabla Dato o entidad | Qué hace el código (Observado) | Política acordada (Confirmado) | Diferencia.
Borrado lógico frente a físico. Qué queda en respaldos y logs y hasta cuándo.>

## 5. Integraciones que reciben datos
<Tabla Sistema | Datos enviados | Para qué | Dónde está el proveedor (si se sabe) | Origen. Enlace a INTEGRACIONES.md.>

## 6. Derechos de las personas
<Cómo se atiende una solicitud de acceso, rectificación o eliminación con lo que el sistema permite hoy.
Lo que no se puede hacer desde la app, dicho como tal.>

## 7. Requisitos legales por confirmar
<Normas que podrían aplicar (por ejemplo, en Chile la Ley 19.628 y la Ley 21.719; en la UE el RGPD), marcadas como
pendientes de confirmación por un responsable. Ninguna se declara cumplida desde el código.>

## 8. Historial del documento
```

## Reglas

- **Tres cosas distintas, nunca mezcladas:** lo que el código hace (Observado), lo que la organización decidió (Confirmado por el responsable) y lo que la ley exige (por confirmar con quien corresponda). Ver [evidence.md](evidence.md).
- **No se afirma cumplimiento normativo.** "Cumple la Ley 21.719" solo se escribe si un responsable lo confirma, y se dice quién y cuándo. El código no prueba cumplimiento.
- **Retención sin código que la haga cumplir no es retención:** si se acordaron 2 años y nada borra los datos, se escribe la diferencia como hallazgo.
- **Nada de datos reales:** los ejemplos usan personas ficticias (`ana@example.com`, `11.111.111-1`).
- **Los datos de los logs cuentan:** una IP o un correo en un log también es un dato personal.

## Verificación

- Cada columna con datos personales del modelo de datos está en el §2.
- Cada integración que envía datos de personas está en el §5.
- Cada afirmación de retención o borrado tiene su origen en el código o su confirmación.
- Corre `check_docs.py`.
- Conteo para el resumen: datos personales, integraciones que los reciben, diferencias entre lo acordado y lo que hace el código.

## Qué preguntarle al desarrollador

- Quién es el responsable de los datos y quién atiende las solicitudes de las personas.
- La finalidad declarada de cada grupo de datos, si no es obvia por la pantalla.
- El plazo de retención acordado y si alguien lo aprobó.
- Dónde están alojados la base de datos y los proveedores que reciben datos.
- Si un área legal ya revisó qué normas aplican.
