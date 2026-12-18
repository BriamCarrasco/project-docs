# Integraciones con sistemas externos

**Para quién:** quien mantiene el sistema, quien opera el otro sistema y quien diagnostica una falla en el intercambio de datos.
**Objetivo:** que por cada sistema externo se sepa qué se lee, qué se escribe, cómo se autentica, qué pasa cuando falla y a quién llamar del otro lado.
**Archivo:** `docs/02-arquitectura/INTEGRACIONES.md`. Si una integración es grande (más de ~150 líneas) o ya tiene su propio archivo (por ejemplo `02-arquitectura/odoo.md`), va en `02-arquitectura/integraciones/<sistema>.md` o se mantiene donde está, y `INTEGRACIONES.md` queda como índice que la enlaza.

## Qué va aquí y qué no

| Tema | Dónde va |
|---|---|
| Que la integración existe y su lugar en el sistema | **Documento de arquitectura** (contexto y contenedores). Aquí se enlaza |
| Variables de entorno de la integración: cómo se configuran | **Guía de despliegue**. Aquí van por nombre, con su propósito |
| Qué hacer cuando la integración cae en producción | **Manual de operación** (procedimiento de incidente). Aquí se enlaza |
| Datos personales que se envían | **Privacidad y datos personales** |
| Contrato, datos intercambiados, autenticación, errores, reintentos, límites, responsables, pruebas | **Aquí** |

## De dónde sale cada dato

| Necesitas | Búscalo en |
|---|---|
| Sistemas externos | clientes HTTP (`fetch`, `axios`, `RestTemplate`, `WebClient`, `HttpClient`, `requests`, `dio`), SDK de terceros en el manifiesto, variables `*_URL`, `*_HOST`, colas (`amqplib`, `kafkajs`, `@aws-sdk/client-sqs`), webhooks recibidos (rutas `/webhook`), archivos que se importan o exportan |
| Contrato | las llamadas en el código (método, ruta, cuerpo), modelos o DTO del otro sistema, especificaciones OpenAPI o WSDL en el repositorio |
| Autenticación | nombres de variables (`ODOO_APIKEY`, `GRAPH_CLIENT_ID`), cabeceras que se envían, flujo OAuth. **Nunca** los valores |
| Errores | manejo de códigos HTTP, excepciones capturadas, mensajes que ve el usuario cuando falla |
| Reintentos e idempotencia | `retry`, `backoff`, llaves de idempotencia, colas de reintento, transacciones alrededor de la llamada |
| Límites | timeouts, tamaño de lote, paginación, cuotas o rate limits que el código respeta |
| Caché | cachés en memoria o en base de datos de los datos externos, y su vigencia |
| Pruebas | mocks, fixtures, servidores falsos (`msw`, `nock`, `WireMock`), modo de fuente de datos simulada |

## Estructura

```markdown
# Integraciones — <Producto>

**Versión documentada:** `<versión>`

<Lista de sistemas externos, con un enlace a cada sección o archivo propio.>

## Índice

## 1. Resumen
<Tabla Sistema | Sentido (lee / escribe / ambos) | Protocolo | Crítico (si falla, ¿qué deja de funcionar?) | Sección.>

## 2. <Sistema>
### 2.1. Para qué se usa
### 2.2. Contrato
<Tabla Operación | Método y ruta, cola o archivo | Cuándo se llama | Origen en el código.>
### 2.3. Datos intercambiados
<Lo que se lee y lo que se escribe, campo por campo o por entidad, con el mapeo a los datos propios.>
### 2.4. Autenticación
<Método y variables por nombre. Quién emite y renueva las credenciales.>
### 2.5. Errores, reintentos e idempotencia
<Tabla Falla | Qué hace el sistema | Qué ve el usuario | Origen. Qué pasa si una escritura se repite.>
### 2.6. Límites y rendimiento
<Timeouts, paginación, cuotas, caché.>
### 2.7. Dependencias y responsables
<Versión del otro sistema con que se probó, responsable del otro lado (área o rol), cómo contactarlo.>
### 2.8. Cómo se prueba
<Mocks y fixtures que existen, cómo levantar un entorno de prueba del otro sistema.>
```

## Reglas

- **Una sección por sistema, aunque sea corta.** El lector busca por nombre del sistema.
- **El contrato sale del código,** no de la documentación del proveedor: se documenta lo que este sistema usa, no todo lo que el otro ofrece.
- **Credenciales por nombre de variable.** Nada de valores, tokens ni URLs con credenciales embebidas.
- **Lo que pasa cuando falla se escribe siempre,** aunque la respuesta sea "la pantalla muestra un error y no reintenta". Es lo primero que necesita quien diagnostica.
- **El comportamiento del otro sistema que no se ve en el código** (límites del proveedor, horarios de mantenimiento) se pregunta; sin confirmación es No verificable (ver [evidence.md](evidence.md)).

## Verificación

- Cada cliente HTTP, SDK o cola del inventario técnico pertenece a una integración documentada.
- Cada variable de la integración existe por nombre en la configuración.
- Cada operación del §2.2 tiene su origen en el código.
- Corre `check_docs.py`.
- Conteo para el resumen: sistemas externos, operaciones documentadas, integraciones sin manejo de errores o sin pruebas.

## Qué preguntarle al desarrollador

- El responsable de cada sistema externo y cómo se le contacta.
- Los límites o cuotas del proveedor que el código no muestra.
- Si hay un entorno de prueba del otro sistema y cómo se accede.
- Las fallas que ya ocurrieron en la integración y cómo se resolvieron.
