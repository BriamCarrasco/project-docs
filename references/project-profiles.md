# Perfiles de proyecto

**Para quién:** quien decide el alcance antes de escribir ("documenta el proyecto" sin más detalle).
**Objetivo:** proponer el conjunto de documentos que le sirve a ese tipo de proyecto, sin dejar fuera nada necesario ni inventar documentos que no corresponden.
**Cuándo se aplica:** en la pregunta de alcance (`SKILL.md`). El perfil **sugiere**; el usuario **decide**.

## Reglas

- **Un documento pedido explícitamente se hace**, aunque el perfil no lo recomiende. El perfil sirve para proponer, no para rechazar.
- **Un proyecto puede calzar en dos perfiles.** Un backend con su propia web de administración es "Backend/API" y "Aplicación web empresarial". Une los documentos de ambos y dilo en la pregunta de alcance.
- **El perfil se deduce de señales del código,** no del nombre del repositorio. En la pregunta de alcance di el perfil y la señal en que te basaste ("Parece una app local-first: `pubspec.yaml` con `drift`, sin servidor ni `Dockerfile`").
- **Lo que no existe no se documenta.** Si el código no tiene roles, servidores ni respaldos, no se inventan para completar la tabla. Un documento que no aplica se omite y se dice en el resumen final.
- **Instalar o publicar no es desplegar.** Distribuir un instalador, publicar en una tienda o subir un paquete a npm va en la guía de publicación (`06-despliegue/GUIA-DE-PUBLICACION.md`), no en la guía de despliegue de servidores.

## Tabla de documentos por perfil

**R** requerido · **Rec** recomendado · **C** condicional (si se cumple la condición de la última columna) · **—** normalmente no aplica.

| Documento (en `docs/`) | Local-first / open source | Web empresarial | Backend / API | Librería / SDK / CLI | Pequeño / script | Condición |
|---|---|---|---|---|---|---|
| `README.md` (raíz) | R | R | R | R | R | siempre |
| `01-requisitos/ESPECIFICACION-DE-REQUISITOS.md` | C | Rec | Rec | C | — | si alguien valida el alcance (cliente, área usuaria, auditoría) |
| `02-arquitectura/DOCUMENTO-DE-ARQUITECTURA.md` | C | R | R | C | — | más de un componente o módulo con reglas propias; en un proyecto pequeño va como sección del README |
| `02-arquitectura/INTEGRACIONES.md` | C | C | C | — | — | si se conecta con sistemas externos |
| `03-datos/MODELO-Y-DICCIONARIO-DE-DATOS.md` | C | R | C | — | — | si tiene base de datos propia (incluida SQLite local) o mapea datos de otro sistema |
| `04-api/REFERENCIA-DE-API.md` | C | C | R | R | C | si expone endpoints, una librería pública o una CLI |
| `05-desarrollo/GUIA-DE-DESARROLLO.md` | Rec | Rec | Rec | Rec | C | si alguien más que el autor va a programar en él |
| `06-despliegue/GUIA-DE-DESPLIEGUE.md` | — | R | R | — | C | si corre en un servidor |
| `06-despliegue/GUIA-DE-PUBLICACION.md` | Rec | C | C | Rec | C | si genera instaladores, paquetes, binarios o versiones en tiendas |
| `07-operacion/MANUAL-DE-ADMINISTRACION-Y-OPERACION.md` | — | R | R | — | — | si alguien lo administra en producción |
| `07-operacion/PLAN-DE-RESPALDOS-Y-RECUPERACION.md` | C | R | C | — | — | si guarda datos propios; en local-first, solo si la app exporta o respalda datos del usuario |
| `07-operacion/SOLUCION-DE-PROBLEMAS.md` | C | C | C | C | — | si hay problemas recurrentes que no caben en el manual o la operación |
| `08-pruebas/PLAN-DE-PRUEBAS.md` | Rec | R | R | Rec | C | si hay pruebas o alguien recibe el sistema |
| `09-seguridad/MATRIZ-DE-ROLES-Y-PERMISOS.md` | C | C | C | — | — | si el código controla permisos (más de un rol) |
| `09-seguridad/SEGURIDAD.md` | C | C | C | C | — | si se pide, o si maneja autenticación, datos sensibles o superficie expuesta |
| `09-seguridad/PRIVACIDAD-Y-DATOS-PERSONALES.md` | C | C | C | — | — | si trata datos personales |
| `10-usuario/MANUAL-DE-USUARIO.md` | C | C | — | C | — | si tiene interfaz para personas; en librería/CLI, según la audiencia |
| `CHANGELOG.md` (raíz) | C | C | C | C | C | si usa versiones o tags |
| `CONTRIBUTING.md` (raíz) | C | C | C | C | — | si acepta contribuciones externas; en un equipo cerrado, según su política |

## Los perfiles

### App de escritorio o móvil local-first, u open source

**Señales:** `pubspec.yaml` con `flutter` (y `drift`, `sqflite` o `isar`), carpetas `android/`, `ios/`, `windows/`, `linux/`, `macos/`; Electron o Tauri (`tauri.conf.json`); base SQLite local; sin `Dockerfile` ni servidor propio; licencia libre (`LICENSE`), plantillas de issues.

- **Mínimos:** README, manual de usuario si tiene interfaz, guía de publicación.
- **Recomendados:** guía de desarrollo, plan de pruebas, CONTRIBUTING si acepta contribuciones.
- **Condicionales:** modelo de datos si hay base local; arquitectura si hay varias capas (estado, persistencia, sincronización); respaldos solo si la app ofrece exportar o respaldar; privacidad si guarda datos personales.
- **No inventes:** roles ni matriz de permisos si la app no tiene usuarios; servidores, entornos de producción ni monitoreo; políticas de respaldo de la organización (en una app local, los datos están en el equipo del usuario: el manual dice dónde quedan y cómo copiarlos, si la app lo permite).

### Aplicación web empresarial

**Señales:** front (React, Angular, Vue) y back en el mismo repositorio o en repositorios hermanos; inicio de sesión y roles; `Dockerfile` o `compose.yml`; base de datos con migraciones; integraciones con sistemas de la empresa (ERP, correo, directorio).

- **Mínimos:** README, arquitectura, modelo de datos, despliegue, operación, respaldos, plan de pruebas, manual de usuario.
- **Recomendados:** requisitos, guía de desarrollo.
- **Condicionales:** matriz de permisos con más de un rol; API si otros sistemas la consumen; integraciones; seguridad y privacidad.

### Backend, API o microservicios

**Señales:** sin interfaz propia; rutas HTTP, gRPC o colas; OpenAPI; varios servicios en `compose.yml` o en carpetas `services/`.

- **Mínimos:** README, arquitectura, referencia de API, despliegue, operación, plan de pruebas.
- **Recomendados:** requisitos, guía de desarrollo.
- **Condicionales:** modelo de datos si cada servicio tiene base propia (uno por servicio o uno con una sección por servicio); integraciones; matriz de permisos si la API controla roles o alcances (scopes); respaldos si guarda datos propios.
- **No mezcles servicios:** dos servicios con la misma ruta (`GET /salud`) son dos entradas, cada una con su servicio.

### Librería, SDK o CLI

**Señales:** `main`, `exports` o `bin` en `package.json`; `[lib]` o `[[bin]]` en `Cargo.toml`; `console_scripts` en `pyproject.toml`; publicación en npm, PyPI o crates.io en el CI.

- **Mínimos:** README (instalación y ejemplo mínimo), referencia de API (funciones, tipos, comandos y opciones).
- **Recomendados:** guía de desarrollo, guía de publicación (versionado y cómo se publica un paquete), plan de pruebas, CHANGELOG.
- **Condicionales:** manual de usuario solo si la CLI tiene usuarios que no programan; arquitectura si hay varias capas o plugins; CONTRIBUTING.
- **No inventes:** despliegue, operación ni respaldos. La librería no corre en un servidor propio.

### Proyecto pequeño o script

**Señales:** menos de ~20 archivos de código, un solo punto de entrada, sin base de datos propia ni interfaz compleja.

- **Mínimo:** README con propósito, requisitos, instalación, uso, configuración y una sección corta de cómo está armado.
- **Condicionales:** referencia de la CLI dentro del README si tiene opciones; CHANGELOG si tiene versiones.
- **No infles:** un script de 5 archivos no lleva carpetas `docs/NN-tema/` vacías. Si el usuario pide más, se hacen, pero propón primero el README completo.

## Verificación

- La pregunta de alcance dice el perfil, la señal del código en que se basa y los documentos propuestos según esta tabla.
- Cada documento omitido aparece en el resumen final con su motivo ("sin roles en el código", "no corre en un servidor").
- Ningún documento afirma roles, servidores, entornos o políticas que no tengan evidencia (`evidence.md`).

## Qué preguntarle al desarrollador

- Si el perfil deducido es correcto, cuando hay señales de dos perfiles.
- Quién va a leer la documentación (cliente, TI, contribuyentes externos, solo el equipo). Cambia qué documentos se recomiendan.
- Si el proyecto acepta contribuciones externas (CONTRIBUTING).
- En una app local-first, si los datos del usuario se pueden exportar o respaldar desde la app.
