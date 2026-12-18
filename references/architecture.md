# Documento de arquitectura de software (SAD)

**Para quién:** quien desarrolla o mantiene el código, y quien evalúa el sistema (TI del cliente, una auditoría, el próximo proveedor).
**Objetivo:** que entienda cómo está armado el sistema, por qué es así, qué no debe romper y cómo encontrar la causa de un problema, sin leer todo el código.
**Archivo:** `docs/02-arquitectura/DOCUMENTO-DE-ARQUITECTURA.md`. Las decisiones van en `docs/02-arquitectura/decisiones/` (ver `decisions-changelog.md`).

La estructura combina arc42 (las secciones) y C4 (los niveles de los diagramas). Describe la arquitectura **que existe**, no la ideal. Si algo está a medio migrar, dilo.

## De dónde sale cada dato

| Necesitas | Búscalo en |
|---|---|
| Stack y versiones | manifiestos (`package.json`, `pyproject.toml`, …), `Dockerfile`, `.nvmrc`, `engines` |
| Contenedores (lo que se despliega por separado) | `compose.yml`, `Dockerfile`, workspaces del monorepo, servicios gestionados (base de datos, almacenamiento, correo) |
| Componentes y responsabilidades | estructura de carpetas, `index` y barrels, nombres de capas (`rutas/`, `servicios/`, `datos/`, `modulos/`) |
| Dependencias entre componentes | imports; reglas de arquitectura (`eslint-plugin-boundaries`, `dependency-cruiser`, tests de arquitectura) |
| Flujos clave | seguir una acción real desde el botón hasta la base de datos: handler → servicio → repositorio u ORM → base de datos |
| Integraciones externas | clientes HTTP, SDK, variables `*_URL` y `*_API_KEY`, colas, webhooks |
| Conceptos transversales | middlewares (sesión, CSRF, límites), manejo de errores, logger, i18n, caché, modo sin conexión, tiempo real |
| Atributos de calidad | límites y tiempos configurados, tests de carga, cobertura mínima; los objetivos se preguntan |
| Convenciones | `CLAUDE.md`, `AGENTS.md`, `CONTRIBUTING`, `docs/convenciones.md`, configuración de lint y formato |
| Decisiones | `docs/**/decisiones/` o `docs/adr/`, commits importantes, comentarios que explican "porque…" |
| Riesgos y deuda técnica | `TODO` y `FIXME` del código, ADR con consecuencias negativas, dependencias sin mantenimiento, lo que el desarrollador cuente |

## Estructura

```markdown
# Documento de arquitectura — <Producto>

**Versión documentada:** `<versión>`

<Qué hace el sistema y su estilo arquitectónico, en un párrafo. Para usarlo, ver el manual de usuario; para
instalarlo, la guía de despliegue; los requisitos, en la especificación de requisitos.>

## Índice

## 1. Introducción y objetivos
<Para qué existe el sistema (en tres líneas, con enlace al SRS) y los 3 a 5 atributos de calidad que más pesan en
las decisiones (por ejemplo: funcionar sin señal en terreno, no duplicar un registro en Odoo, auditar quién hizo qué).>

## 2. Restricciones
<Técnicas, organizacionales y normativas: stack impuesto, sistema externo obligatorio, convenciones. Cada una con su origen.>

## 3. Contexto (C4, nivel 1)
<Diagrama de contexto: personas y sistemas externos. Tabla Actor o sistema | Qué intercambia con el sistema | Protocolo.>

## 4. Contenedores (C4, nivel 2)
<Diagrama: aplicaciones, servicios y almacenes que se despliegan por separado. Tabla Contenedor (ruta) | Tecnología (versión) | Responsabilidad | Por qué esta tecnología.>

## 5. Componentes (C4, nivel 3)
<Por contenedor: tabla Componente (ruta real) | Qué hace | De qué depende. Las reglas de dependencia y cómo se hacen cumplir.>

## 6. Vista de ejecución
### 6.1. <Acción representativa>, de punta a punta
<Contada paso a paso con rutas de archivo reales, más un diagrama de secuencia. Uno a tres flujos: el más usado, el más crítico y el que más se rompe.>

## 7. Vista de despliegue
<Qué corre dónde (servidor, contenedores, servicios gestionados, red, dominios). Diagrama. El paso a paso está en la guía de despliegue.>

## 8. Conceptos transversales
### 8.1. Modelo de datos (resumen)
<Entidades principales y relaciones. El detalle va en el modelo y diccionario de datos.>
### 8.2. Seguridad: autenticación, sesión y permisos
<Dónde se decide quién puede qué. El detalle por rol va en la matriz de roles y permisos.>
### 8.3. Reglas que asegura el servidor
<Las invariantes de negocio y dónde se hacen cumplir.>
### 8.4. Manejo de errores y mensajes
### 8.5. Registro, auditoría y monitoreo
### 8.6. <Otros: tiempo real, modo sin conexión, i18n, caché…>

## 9. Decisiones de arquitectura
<Tabla Nº | Decisión | Estado, enlazando cada ADR de decisiones/. Si no hay ADR, las decisiones principales en una línea cada una.>

## 10. Atributos de calidad
<Tabla Atributo | Escenario concreto | Cómo lo resuelve la arquitectura | Cómo se verifica. Ejemplo: "Un reintento por mala señal
no duplica el avance → llave por operación en `registros` → `servicios/proyectos.test.ts`".>

## 11. Riesgos y deuda técnica
<Tabla Riesgo o deuda | Impacto | Dónde está | Mitigación o plan.>

## 12. Diagnóstico: cómo encontrar la causa de un problema
<Tabla Síntoma | Dónde mirar (log, archivo, tabla) | Causa típica.>

## 13. Piezas no obvias (y por qué son así)
<Lo que parece raro o sobrecomplicado y tiene una razón. Lo que alguien "arreglaría" y rompería algo.>

## 14. Glosario técnico
```

Omite las secciones que no apliquen y dilo en el resumen final. En un proyecto pequeño (un solo contenedor, pocos módulos), las secciones 3 a 5 caben en un solo diagrama y una tabla.

## Reglas

- **Cada componente nombra su ruta real.** El lector tiene que poder abrir la carpeta que lee en la tabla.
- **El "por qué" sale de una fuente:** una ADR, el README, un comentario o el desarrollador. Si lo infieres del código, pregúntalo antes de escribirlo.
- **Los atributos de calidad se describen como escenarios verificables,** no como adjetivos ("es escalable" no dice nada).
- **La deuda técnica se escribe sin juicio:** qué es, dónde está y qué costaría. El documento lo lee también quien la dejó.
- **Cada afirmación dice qué tan comprobada está** (`evidence.md`). En este documento:
  - **Observado:** lo que está en el código o la configuración del repositorio: los contenedores de `compose.yml`, un límite de tamaño de cuerpo, un `healthcheck`. Que el archivo exista no dice que producción lo use así.
  - **Verificado:** lo comprobado con una ejecución registrada: un test de arquitectura que pasa en el informe de pruebas, una medición de carga.
  - **Confirmado:** los objetivos acordados ("responder en menos de 2 s con 50 usuarios") y el porqué de las decisiones sin ADR.
  - **No verificable:** lo que depende de infraestructura sin acceso (la red real, el proveedor de nube). Se dice, con quién podría responderlo.
  - **Propuesto:** las mejoras y mitigaciones que sugieres. Van en §11, nunca en la descripción del sistema.
  
  En §10 (atributos de calidad) agrega la columna `Evidencia`: un escenario con solo configuración es Observado, no "cumplido".

## Diagramas

Usa Mermaid (GitHub, GitLab y Docsify con plugin lo dibujan), o diagramas de texto si el proyecto ya los usa así.

```mermaid
flowchart LR
  U[Supervisor en terreno] --> W[apps/web<br/>React + Vite PWA]
  W -->|REST /api| A[apps/api<br/>Fastify]
  A --> O[(Odoo 19<br/>API JSON-2)]
  A --> P[(PostgreSQL)]
```

```mermaid
sequenceDiagram
  participant W as apps/web
  participant A as apps/api
  participant O as Odoo
  W->>A: POST /api/proyectos/:id/avances
  A->>A: valida sesión y permiso (rol)
  A->>O: escribe avance con llave idempotente
  O-->>A: ok
  A-->>W: 201 + evento SSE
```

Usa los nombres reales: rutas, endpoints y servicios. Si se pide traducción, traduce las etiquetas descriptivas, nunca los nombres de archivos, endpoints o tecnologías.

## Verificación

- Cada ruta que aparece en las tablas de componentes existe.
- Cada contenedor del diagrama está en `compose.yml`, en el `Dockerfile` o en la configuración del servicio gestionado.
- Los nombres de módulos, roles y estados son los mismos que en el resto de los documentos.

## Qué preguntarle al desarrollador

- Los atributos de calidad que más pesan, y sus valores objetivo.
- El porqué de las decisiones que no tienen ADR.
- Los riesgos conocidos y la deuda técnica que ya tiene identificada.
