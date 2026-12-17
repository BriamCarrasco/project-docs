# Especificación de requisitos de software (SRS)

**Para quién:** el área usuaria o el cliente que valida qué hace el sistema, quien lo mantiene y quien lo prueba.
**Objetivo:** dejar escrito qué hace el sistema y con qué restricciones. Cada requisito tiene que ser verificable y llevar a su código, a su sección del manual y a sus pruebas.
**Archivo:** `docs/01-requisitos/ESPECIFICACION-DE-REQUISITOS.md`.

La estructura sigue ISO/IEC/IEEE 29148 (la sucesora de IEEE 830), adaptada a un sistema que ya existe.

## Un SRS escrito desde el código

Lo normal es escribir el SRS antes de programar. Aquí casi siempre se **reconstruye** desde un sistema que ya funciona. Eso cambia cuatro cosas:

- **Lo que el código hace es un requisito con estado "Implementado".** Lo que está en un plan, un issue, una ADR propuesta o un `TODO` del código es "Planificado", en su propia sección. Nunca se mezcla con lo implementado.
- **El código dice qué hace el sistema, no por qué ni con qué prioridad.** Los objetivos de negocio, los interesados y las prioridades se le preguntan al desarrollador (`SKILL.md`, paso 5).
- **Un requisito previo que no coincide con el código no se resuelve eligiendo uno.** Pregúntalo: puede ser un bug o un cambio de alcance que nadie anotó.
- **La cabecera dice que el documento está reconstruido** y desde qué fuentes.

## De dónde sale cada dato

| Necesitas | Búscalo en |
|---|---|
| Propósito, alcance y lo que queda fuera | README, `CLAUDE.md`, plan del proyecto, ADR. El objetivo de negocio se pregunta |
| Clases de usuario | roles del código (`scan_project.py` § Role names), la matriz de roles si existe. Los nombres de las áreas se preguntan; nunca pongas nombres de personas |
| Requisitos funcionales | **el inventario del manual de usuario** (`docs/10-usuario/.inventario-manual.md`), si existe; si no, las pantallas, rutas HTTP y servicios del inventario técnico |
| Reglas de negocio | servicios, esquemas de validación, constantes, `check` y triggers de la base de datos |
| Requisitos no funcionales | límites (tamaño de cuerpo, tope de intentos, tiempo de sesión), política de contraseñas, cabeceras de seguridad, cobertura mínima de pruebas, navegadores o PWA, funcionamiento sin conexión, mediciones de rendimiento registradas |
| Interfaces externas | clientes HTTP, SDK, variables `*_URL`, colas, webhooks, archivos que se importan o exportan |
| Restricciones | stack impuesto, reglas como "no se desarrolla dentro de Odoo", normativa (se pregunta) |
| Planificado | plan por fases, issues, ADR en estado "Propuesta", `TODO` del código |

## Identificadores y redacción

- **Prefijos:**
  - `RF` funcional, con el módulo: `RF-HOR-03`.
  - `RN` regla de negocio.
  - `RNF` no funcional.
  - `RI` interfaz externa.
  - `RES` restricción.
- **Los identificadores no se reutilizan.** Un requisito que deja de existir queda con estado "Retirado", nunca con su número asignado a otro: las pruebas y los documentos lo siguen citando.
- **Cada requisito dice una sola cosa** y empieza con "El sistema debe…" (o "El sistema no debe…"). Si tiene un "y", probablemente son dos.
- **Cada requisito es verificable.** El criterio de aceptación usa los valores reales del código (12 horas, 10 caracteres, 1 MB) y nombra el archivo de donde salen.
- **Sin palabras vagas:** rápido, fácil, intuitivo, amigable, robusto, seguro, adecuado, flexible. Si no hay una medida, no es un requisito todavía: pregúntala.
- **La prioridad** (MoSCoW: debe, debería, podría, no por ahora) va solo si el desarrollador la da. Si no, omite la columna.

## Estructura

```markdown
# Especificación de requisitos de software — <Producto>

**Versión documentada:** `<versión>` · **Fecha:** <AAAA-MM-DD>

Reconstruida desde el código de la versión `<versión>` y desde <documentos fuente>. Los requisitos marcados
"Implementado" describen lo que el sistema hace hoy; los "Planificados" están en §8.

## Índice

## 1. Introducción
### 1.1. Propósito
### 1.2. Alcance
<Qué cubre el sistema y, en una lista, qué queda fuera.>
### 1.3. Definiciones
<Enlace al glosario del manual de usuario, más los términos técnicos que solo usa este documento.>
### 1.4. Referencias
<Los otros documentos de docs/ y los documentos externos (contratos, actas) que el desarrollador indique.>

## 2. Descripción general
### 2.1. Perspectiva del producto
<Diagrama de contexto (Mermaid): usuarios y sistemas externos.>
### 2.2. Funciones principales
<Lista de 5 a 10 funciones, cada una enlazada a su grupo de §3.>
### 2.3. Clases de usuario
<Tabla Rol | Quién es (área o cargo, nunca nombres) | Qué hace | Frecuencia de uso. Enlace a la matriz de roles y permisos.>
### 2.4. Entorno de operación
<Dispositivos, navegadores, servidor, sistemas de los que depende.>
### 2.5. Restricciones de diseño (RES)
### 2.6. Supuestos y dependencias

## 3. Requisitos funcionales
### 3.1. <Módulo> (`RF-<MOD>`)

#### RF-HOR-03. Copiar la cuadrilla del día anterior
**Estado:** Implementado · **Roles:** Supervisor, ICO, Administrador
El sistema debe copiar al día elegido todas las líneas de horas del último día anterior con registros.
**Criterios de aceptación:**
- Copia todas las líneas o ninguna: si una falla, no queda ninguna.
- La fecha de las líneas copiadas es la elegida, no la de origen.
**Origen:** `apps/web/src/areas/horas/pantalla.tsx`, `apps/api/src/servicios/horas.ts`
**Manual:** [§4.3.4](../10-usuario/MANUAL-DE-USUARIO.md#434-copiar-la-cuadrilla)

## 4. Reglas de negocio (RN)
<Tabla ID | Regla (condición exacta) | Dónde se hace cumplir (servidor, base de datos, pantalla) | Origen.>

## 5. Requisitos de datos
<Entidades principales (enlace al modelo de datos), datos personales que se guardan, retención y borrado.>

## 6. Interfaces externas (RI)
### 6.1. Interfaz de usuario
<Dispositivos y tamaños soportados, idioma, accesibilidad. El detalle está en el manual de usuario.>
### 6.2. Interfaces con otros sistemas
<Tabla ID | Sistema | Qué se lee | Qué se escribe | Protocolo | Origen.>

## 7. Requisitos no funcionales (RNF)
<Por categoría de ISO/IEC 25010: rendimiento, seguridad, disponibilidad, usabilidad y accesibilidad, compatibilidad,
mantenibilidad, portabilidad. Tabla ID | Requisito con su medida | Cómo se verifica | Origen.>

## 8. Requisitos planificados
<Tabla ID | Descripción | Fase o fecha | Origen (plan, issue, ADR). No tienen criterios de aceptación hasta que se implementen.>

## 9. Matriz de trazabilidad
<Tabla ID | Código | Manual | Pruebas | Estado. Una fila por requisito implementado.>

## 10. Historial del documento
```

En un sistema con muchos requisitos parecidos, un módulo puede ir en tabla (`ID | Requisito | Criterio de aceptación | Roles | Origen`) en vez de un bloque por requisito. Usa un solo formato por módulo.

## La matriz de trazabilidad

Es lo que convierte el SRS en una herramienta: muestra qué requisitos no tienen pruebas o no están en el manual.

- **Código:** el archivo donde se hace cumplir, con preferencia por el servidor.
- **Manual:** el enlace a la sección del manual de usuario, si el requisito lo ve una persona.
- **Pruebas:** el archivo de prueba que lo verifica. Búscalo por el nombre del servicio, la ruta o el mensaje de error en los tests. Si no hay ninguna, escribe **"Sin prueba"**: es un hallazgo que va al resumen final, no un hueco que se esconde.

## Verificación

1. **Cobertura:** recorre el inventario del manual (o las pantallas y rutas del inventario técnico) y confirma que cada funcionalidad cae en algún `RF`. Informa en el resumen: "N requisitos; cubren X de Y funcionalidades del inventario".
2. **Valores:** cada número de un criterio de aceptación se comprueba contra su constante en el código.
3. **Planificado separado:** ningún requisito de §3 a §7 describe algo que el código no hace.
4. Corre `check_docs.py`.

## Qué preguntarle al desarrollador

- El objetivo de negocio del sistema y los indicadores con que se mide.
- Las áreas interesadas y quién aprueba los requisitos.
- Las prioridades, si se quieren en el documento.
- Los requisitos no funcionales sin fuente en el código: disponibilidad esperada, usuarios simultáneos, tiempo de respuesta aceptable, horario de uso.
- La normativa aplicable, por ejemplo la ley de protección de datos personales.
- Qué del plan entra en el alcance de esta versión.
