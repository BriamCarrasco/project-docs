# Referencia de API

**Para quién:** quien integra otro sistema, desarrolla el frontend o depura una llamada.
**Archivo:** `docs/04-api/REFERENCIA-DE-API.md`. Cabecera, versión e índice según `style.md`.
`scan_project.py` lista las rutas detectadas con archivo y línea: úsalo como punto de partida y **verifica cada una en el código** (la detección es heurística).

"API" depende del tipo de proyecto. Identifica cuál aplica:

- **API HTTP** (REST/GraphQL/RPC): documenta los endpoints.
- **Librería/paquete**: documenta las funciones, clases y tipos exportados públicamente.
- **CLI**: documenta comandos, subcomandos, flags y códigos de salida.

Si el proyecto ya tiene una especificación generada (OpenAPI/Swagger, GraphQL schema, TypeDoc, Sphinx), enlázala y no la dupliques; complementa solo lo que falte.

## API HTTP

Encuentra las rutas en los routers/controladores (Express `router.get`, FastAPI `@app.get`, Flask `@route`, Spring `@GetMapping`, ASP.NET `[HttpGet]`, Laravel `Route::`, etc.). Agrupa por recurso. Para cada endpoint (el bloque exterior usa cuatro acentos graves porque contiene otros bloques):

````markdown
### `POST /api/users`

Crea un usuario.

**Auth:** Bearer token (rol admin)

**Body**
| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| email | string | sí | Email único |

**Responses**
- `201` — usuario creado
  ```json
  { "id": 1, "email": "ana@example.com" }
  ```
- `400` — validación fallida
- `409` — email ya registrado

**Ejemplo**
```bash
curl -X POST http://localhost:3000/api/users \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"email":"ana@example.com"}'
```
````

Saca los tipos y validaciones de los schemas/DTOs (Zod, Joi, Pydantic, class-validator…), los códigos de estado del código del handler y el mecanismo de auth de los middlewares/decoradores aplicados.

## Librería

Documenta solo la superficie pública (lo exportado desde el entry point). Para cada elemento: firma, descripción, parámetros, retorno, errores que lanza y un ejemplo corto.

## CLI

Tabla de comandos y flags sacada de la definición real (argparse, click, commander, cobra, clap…), más ejemplos de uso.

## Notas

- Empieza el archivo con una tabla-resumen (método | ruta | permiso | descripción) que enlace a cada sección.
- Documenta también la autenticación (cómo se obtiene la sesión/token, cuánto dura) y el formato común de errores.
- Si el servidor emite eventos (SSE, WebSocket, webhooks), documéntalos en su propia sección: nombre del evento, cuándo se emite, carga útil.
- Usa datos de ejemplo ficticios, nunca datos reales encontrados en fixtures o seeds que parezcan personales.

## Verificación

- **Cobertura:** cada ruta del inventario técnico (`scan_project.py` § HTTP routes) está documentada, o aparece en una lista final "Rutas internas no documentadas" con el motivo (salud, eventos, uso exclusivo de la propia app si el usuario lo pidió así). Informa en el resumen: "N de N rutas documentadas".
- El rol o permiso de cada endpoint coincide con la matriz de roles y permisos.
- Cada código de error y mensaje del documento existe en el código.
- Corre `check_docs.py`.
