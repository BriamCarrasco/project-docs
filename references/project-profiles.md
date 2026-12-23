# Perfiles de proyecto

**Para quién:** quien decide el alcance antes de escribir ("documenta el proyecto" sin más detalle).
**Objetivo:** proponer el conjunto de documentos que le sirve a ese tipo de proyecto, sin dejar fuera nada necesario ni inventar documentos que no corresponden.
**Cuándo se aplica:** en la pregunta de alcance (`SKILL.md`). El perfil **sugiere**; el usuario **decide**. La tabla dice qué documentos *pueden* corresponder; § Priorizar dice cuáles conviene hacer **ahora**.

## Reglas

- **Un documento pedido explícitamente se hace**, aunque el perfil no lo recomiende. El perfil sirve para proponer, no para rechazar.
- **Un proyecto puede calzar en dos perfiles.** Un backend con su propia web de administración es "Backend/API" y "Aplicación web empresarial". Une los documentos de ambos y dilo en la pregunta de alcance.
- **El perfil se deduce de señales del código,** no del nombre del repositorio. En la pregunta de alcance di el perfil y la señal en que te basaste ("Parece una app local-first: `pubspec.yaml` con `drift`, sin servidor ni `Dockerfile`").
- **Lo que no existe no se documenta.** Si el código no tiene roles, servidores ni respaldos, no se inventan para completar la tabla. Un documento que no aplica se omite y se dice en el resumen final.
- **Instalar o publicar no es desplegar.** Distribuir un instalador, publicar en una tienda o subir un paquete a npm va en la guía de publicación (`06-despliegue/GUIA-DE-PUBLICACION.md`), no en la guía de despliegue de servidores.

## Tabla de documentos por perfil

**N** núcleo: lo que se recomienda primero · **Rec** recomendado si tiene prioridad (§ Priorizar) · **C** condicional (si se cumple la condición de la última columna) · **—** normalmente no aplica.

| Documento (en `docs/`) | Local-first / open source | Web empresarial | Backend / API | Librería / SDK / CLI | Pequeño / script | Condición |
|---|---|---|---|---|---|---|
| `README.md` (raíz) | N | Rec | Rec | N | N | si no existe o dice algo falso; si está al día, no se toca |
| `01-requisitos/ESPECIFICACION-DE-REQUISITOS.md` | C | C | C | C | — | si alguien valida el alcance (cliente, área usuaria, auditoría) |
| `02-arquitectura/DOCUMENTO-DE-ARQUITECTURA.md` | C | N | N | C | — | más de un componente o módulo con reglas propias; en un proyecto pequeño va como sección del README |
| `02-arquitectura/INTEGRACIONES.md` | C | C | C | — | — | si se conecta con sistemas externos; con uno simple, sección de arquitectura |
| `03-datos/MODELO-Y-DICCIONARIO-DE-DATOS.md` | C | Rec | C | — | — | si tiene base de datos propia (incluida SQLite local) o mapea datos de otro sistema |
| `04-api/REFERENCIA-DE-API.md` | C | C | N | N | C | si expone endpoints, una librería pública o una CLI |
| `05-desarrollo/GUIA-DE-DESARROLLO.md` | Rec | Rec | Rec | Rec | C | si alguien más que el autor va a programar en él |
| `06-despliegue/GUIA-DE-DESPLIEGUE.md` | — | Rec | Rec | — | C | si corre en un servidor |
| `06-despliegue/GUIA-DE-PUBLICACION.md` | Rec | C | C | Rec | C | si genera instaladores, paquetes, binarios o versiones en tiendas |
| `07-operacion/MANUAL-DE-ADMINISTRACION-Y-OPERACION.md` | — | Rec | Rec | — | — | si alguien lo administra en producción |
| `07-operacion/PLAN-DE-RESPALDOS-Y-RECUPERACION.md` | C | Rec | C | — | — | si guarda datos propios; en local-first, solo si la app exporta o respalda datos del usuario |
| `07-operacion/SOLUCION-DE-PROBLEMAS.md` | C | C | C | C | — | si hay problemas recurrentes que no caben en el manual o la operación |
| `08-pruebas/PLAN-DE-PRUEBAS.md` | C | Rec | Rec | C | — | si hay pruebas o alguien recibe el sistema |
| `09-seguridad/MATRIZ-DE-ROLES-Y-PERMISOS.md` | C | C | C | — | — | si el código controla permisos (más de un rol) |
| `09-seguridad/SEGURIDAD.md` | C | C | C | C | — | si se pide, o si maneja autenticación, datos sensibles o superficie expuesta |
| `09-seguridad/PRIVACIDAD-Y-DATOS-PERSONALES.md` | C | C | C | — | — | si trata datos personales |
| `10-usuario/MANUAL-DE-USUARIO.md` | N | N | — | C | — | si tiene interfaz para personas; en librería/CLI, según la audiencia |
| `CHANGELOG.md` (raíz) | C | C | C | C | C | si usa versiones o tags |
| `CONTRIBUTING.md` (raíz) | C | C | C | C | — | si acepta contribuciones externas; en un equipo cerrado, según su política |

## Priorizar antes de proponer

No todos los documentos que el perfil admite valen lo mismo, y cada uno cuesta tokens al escribirlo y trabajo al mantenerlo. Antes de la pregunta de alcance, da a cada documento candidato una **prioridad**, con un motivo sacado del proyecto:

| Prioridad | Cuándo | En la propuesta |
|---|---|---|
| **Alta** | Alguien lo necesita ya y no tiene otra fuente: lo usan personas a diario (manual de una app con usuarios), evita un daño serio (respaldos de datos propios sin procedimiento, permisos con varios roles, despliegue que hoy solo sabe una persona), o **un documento existente dice algo falso** sobre el código actual (es peor que no tenerlo). | En la opción recomendada. |
| **Media** | Sirve, pero hoy no frena a nadie: guía de desarrollo con un equipo de una o dos personas, arquitectura de un sistema que nadie más va a tocar pronto, plan de pruebas con pocas pruebas, un documento existente desfasado en detalles menores. | Ofrecida aparte, con su costo. |
| **Baja** | Casi nadie lo va a leer, lo cubre algo más barato o se desactualiza más rápido de lo que se usa: requisitos retroactivos que nadie valida, CONTRIBUTING de un equipo cerrado, solución de problemas sin problemas recurrentes, integraciones con un solo servicio simple (cabe en arquitectura), privacidad cuando solo hay inicio de sesión, ADR retroactivos, un diccionario de datos completo para un esquema que cambia cada semana. | «No recomendado ahora», con el motivo. Solo se hace si el usuario lo elige. |

Señales que suben o bajan la prioridad:

- **Quién lo lee y con qué frecuencia** (la pregunta de § Qué preguntarle al desarrollador): usuarios finales, TI que opera, otro equipo que integra, un auditor, solo el autor.
- **Qué pasa si no existe:** se pierde un dato, alguien no puede trabajar, alguien pregunta lo mismo cada semana, o nada.
- **Si algo más barato lo cubre:** una sección del README, `--help`, comentarios en el código, la documentación del framework.
- **Estado actual:** no existe, existe y está al día, existe y está desfasado, o existe y dice algo falso. En un pedido de «poner al día», los documentos falsos van primero.
- **Costo:** el de `run_state.py estimate` por documento. Un documento grande de prioridad media puede quedar fuera, y uno chico de prioridad media puede entrar.

**Reemplazar por una sección.** Un documento de prioridad baja a veces vale como sección corta de otro: integraciones simples en arquitectura, solución de problemas en operación, desarrollo mínimo en el README. Propónlo así en vez de crear el archivo.

**La opción recomendada** de la pregunta de alcance es **el núcleo del perfil** (columna **N**: uno a tres documentos, por ejemplo arquitectura y manual de usuario en una web empresarial), más un documento fuera del núcleo **solo** si tiene prioridad alta por una señal concreta que puedas nombrar (un documento existente que dice algo falso, datos propios sin ningún procedimiento de respaldo, varios roles sin control documentado). Todo lo demás se ofrece como opción, con su prioridad y su costo. Nunca recomiendes «todo» por defecto: si más de tres o cuatro documentos salen de prioridad alta, revisa los motivos, porque probablemente no lo son.

## Los perfiles

### App de escritorio o móvil local-first, u open source

**Señales:** `pubspec.yaml` con `flutter` (y `drift`, `sqflite` o `isar`), carpetas `android/`, `ios/`, `windows/`, `linux/`, `macos/`; Electron o Tauri (`tauri.conf.json`); base SQLite local; sin `Dockerfile` ni servidor propio; licencia libre (`LICENSE`), plantillas de issues.

- **Núcleo:** README y manual de usuario si tiene interfaz.
- **Según prioridad:** guía de publicación si se distribuye, guía de desarrollo, CONTRIBUTING si acepta contribuciones.
- **Condicionales:** modelo de datos si hay base local; arquitectura si hay varias capas (estado, persistencia, sincronización); respaldos solo si la app ofrece exportar o respaldar; privacidad si guarda datos personales.
- **No inventes:** roles ni matriz de permisos si la app no tiene usuarios; servidores, entornos de producción ni monitoreo; políticas de respaldo de la organización (en una app local, los datos están en el equipo del usuario: el manual dice dónde quedan y cómo copiarlos, si la app lo permite).

### Aplicación web empresarial

**Señales:** front (React, Angular, Vue) y back en el mismo repositorio o en repositorios hermanos; inicio de sesión y roles; `Dockerfile` o `compose.yml`; base de datos con migraciones; integraciones con sistemas de la empresa (ERP, correo, directorio).

- **Núcleo:** arquitectura y manual de usuario.
- **Según prioridad:** respaldos si guarda datos propios sin procedimiento; despliegue y operación si solo una persona sabe hacerlo; modelo de datos, plan de pruebas, guía de desarrollo, README; requisitos si alguien valida el alcance.
- **Condicionales:** matriz de permisos con más de un rol; API si otros sistemas la consumen; integraciones; seguridad y privacidad.

### Backend, API o microservicios

**Señales:** sin interfaz propia; rutas HTTP, gRPC o colas; OpenAPI; varios servicios en `compose.yml` o en carpetas `services/`.

- **Núcleo:** arquitectura y referencia de API.
- **Según prioridad:** despliegue y operación, plan de pruebas, guía de desarrollo, README; requisitos si alguien valida el alcance.
- **Condicionales:** modelo de datos si cada servicio tiene base propia (uno por servicio o uno con una sección por servicio); integraciones; matriz de permisos si la API controla roles o alcances (scopes); respaldos si guarda datos propios.
- **No mezcles servicios:** dos servicios con la misma ruta (`GET /salud`) son dos entradas, cada una con su servicio.

### Librería, SDK o CLI

**Señales:** `main`, `exports` o `bin` en `package.json`; `[lib]` o `[[bin]]` en `Cargo.toml`; `console_scripts` en `pyproject.toml`; publicación en npm, PyPI o crates.io en el CI.

- **Núcleo:** README (instalación y ejemplo mínimo) y referencia de API (funciones, tipos, comandos y opciones).
- **Según prioridad:** guía de desarrollo, guía de publicación (versionado y cómo se publica un paquete), plan de pruebas, CHANGELOG.
- **Condicionales:** manual de usuario solo si la CLI tiene usuarios que no programan; arquitectura si hay varias capas o plugins; CONTRIBUTING.
- **No inventes:** despliegue, operación ni respaldos. La librería no corre en un servidor propio.

### Proyecto pequeño o script

**Señales:** menos de ~20 archivos de código, un solo punto de entrada, sin base de datos propia ni interfaz compleja.

- **Núcleo:** README con propósito, requisitos, instalación, uso, configuración y una sección corta de cómo está armado.
- **Condicionales:** referencia de la CLI dentro del README si tiene opciones; CHANGELOG si tiene versiones.
- **No infles:** un script de 5 archivos no lleva carpetas `docs/NN-tema/` vacías. Si el usuario pide más, se hacen, pero propón primero el README completo.

## Verificación

- La pregunta de alcance dice el perfil, la señal del código en que se basa y, por documento candidato, su prioridad con el motivo y su costo estimado (§ Priorizar). La opción recomendada no es «todo».
- Cada documento omitido aparece en el resumen final con su motivo ("sin roles en el código", "no corre en un servidor").
- Ningún documento afirma roles, servidores, entornos o políticas que no tengan evidencia (`evidence.md`).

## Qué preguntarle al desarrollador

- Si el perfil deducido es correcto, cuando hay señales de dos perfiles.
- Quién va a leer la documentación (cliente, TI, contribuyentes externos, solo el equipo). Cambia qué documentos se recomiendan.
- Si el proyecto acepta contribuciones externas (CONTRIBUTING).
- En una app local-first, si los datos del usuario se pueden exportar o respaldar desde la app.
