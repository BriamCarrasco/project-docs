# Documento de seguridad

**Para quién:** quien audita el sistema, el equipo de TI que lo expone a una red y quien desarrolla una función que toca datos o accesos.
**Objetivo:** que se sepa cómo se protege el sistema hoy: quién entra y cómo, qué queda expuesto, dónde están los secretos (por nombre) y qué riesgos se conocen, cada afirmación con su nivel de evidencia.
**Archivo:** `docs/09-seguridad/SEGURIDAD.md`. Solo se escribe si se pide o si el perfil del proyecto lo recomienda (`project-profiles.md`).

## Qué va aquí y qué no

| Tema | Dónde va |
|---|---|
| Quién puede hacer qué, rol por rol | **Matriz de roles y permisos** (`09-seguridad/MATRIZ-DE-ROLES-Y-PERMISOS.md`). Aquí solo se enlaza y se resume el modelo (roles, dónde se hace cumplir) |
| Variables de entorno, su propósito y cómo se configuran | **Guía de despliegue**. Aquí se listan solo las que son secretos, por nombre, con quién las custodia y cómo se rotan |
| Datos personales, retención y borrado | **Privacidad y datos personales** (`privacy.md`) |
| Procedimiento ante un incidente operativo | **Manual de administración y operación** |
| Autenticación, superficie de exposición, secretos, controles, hallazgos, reporte de vulnerabilidades | **Aquí** |

## De dónde sale cada dato

| Necesitas | Búscalo en |
|---|---|
| Autenticación | rutas de login/logout, middleware de sesión, `passport`, `next-auth`, Spring Security (`SecurityFilterChain`, `@EnableWebSecurity`), `[Authorize]`, JWT (`jsonwebtoken`, `jose`), cookies (`httpOnly`, `secure`, `sameSite`), hash de contraseñas (`bcrypt`, `argon2`, `scrypt`) |
| Límites y bloqueos | topes de intentos, `rate-limit`, tiempo de sesión, expiración de tokens, política de contraseñas en los esquemas de validación |
| Autorización | `scan_project.py` § Permission checks y la matriz de roles existente |
| Rutas públicas | rutas HTTP del inventario técnico que no pasan por el guardia de sesión; `permitAll()`, `@PermitAll`, `AllowAnonymous` |
| Superficie de red | `ports` del `compose.yml`, `EXPOSE` del Dockerfile, proxy inverso (nginx, Caddy, Traefik), túneles (Cloudflare Tunnel) |
| CORS y cabeceras | `cors`, `helmet`, `@CrossOrigin`, `CorsConfiguration`, CSP, HSTS, `X-Frame-Options` en el servidor o el proxy |
| Validación de entradas | esquemas (`zod`, `joi`, `pydantic`, Bean Validation `@Valid`), límites de tamaño de cuerpo y de archivos subidos |
| Secretos | nombres de variables en `.env.example`, `compose.yml`, `application.properties` (`${NOMBRE}`), gestores de secretos del CI (`secrets.NOMBRE` en workflows). **Nunca** el `.env` real ni los valores |
| Dependencias | lockfiles, Dependabot/Renovate, `npm audit` o equivalente en el CI |
| Auditoría | bitácora o tabla de auditoría, qué registra |
| Reporte de vulnerabilidades | `SECURITY.md` en la raíz, si existe |

## Estructura

````markdown
# Seguridad — <Producto>

**Versión documentada:** `<versión>`

<Qué cubre este documento. Enlaces a la matriz de roles y permisos, a la guía de despliegue y a privacidad.>

## Índice

## 1. Resumen
<Cinco a diez líneas: cómo se entra, dónde se hace cumplir la autorización, qué queda expuesto a internet y los
hallazgos abiertos más importantes.>

## 2. Autenticación
<Método (contraseña, SSO, token), dónde se guarda la sesión, duración, cierre, bloqueo por intentos, política de
contraseñas, recuperación de cuenta. Cada valor con su archivo de origen.>

## 3. Autorización
<Modelo de roles en una tabla corta y dónde se hace cumplir (servidor, base de datos, pantalla).
El detalle rol por rol: enlace a la matriz de roles y permisos.>

## 4. Superficie de exposición
<Tabla Componente | Puerto o ruta | Público / con sesión / interno | Protección (proxy, túnel, firewall) | Origen.
Rutas públicas listadas una por una. CORS y cabeceras de seguridad configuradas.>

## 5. Gestión de secretos
<Tabla Secreto (nombre de la variable o archivo) | Para qué | Dónde se configura | Quién lo custodia | Cómo se rota.
Sin valores. Sin rutas a archivos de claves reales.>

## 6. Controles existentes
<Validación de entradas, protección CSRF, límites de tamaño, auditoría, dependencias actualizadas, análisis en el CI.
Cada uno con su nivel de evidencia (Observado, Verificado…).>

## 7. Modelo de amenazas
<Solo si el proyecto lo justifica (expuesto a internet, datos sensibles, varios roles). STRIDE breve: una tabla
Amenaza | Componente | Control existente | Riesgo residual. Sin detalle de explotación.>

## 8. Hallazgos
<Tabla ID | Hallazgo | Nivel de evidencia | Severidad (si el desarrollador la da) | Recomendación (Propuesto) | Estado.>

## 9. Reporte de vulnerabilidades
<A quién se reporta y cómo. Si el repositorio es público, enlace a SECURITY.md en la raíz.>

## 10. Historial del documento
````

## Reglas

- **Cada afirmación lleva su nivel de evidencia** cuando no es obvio: Verificado, Observado, Confirmado, Inferido, Propuesto o No verificable (ver [evidence.md](evidence.md)). "El servidor exige sesión en `/api/*`" leído en el middleware es Observado; "las cabeceras HSTS llegan al navegador" solo es Verificado si se comprobó con una respuesta real.
- **Una protección que solo está en la pantalla no es protección.** Se dice así, como hallazgo, y se enlaza la sección de la matriz que la lista.
- **Nada de secretos:** ni valores, ni fragmentos, ni huellas de claves. Los secretos van por nombre.
- **Los hallazgos describen el riesgo, no cómo explotarlo.** Nada de payloads, pasos de ataque ni pruebas de concepto.
- **Lo que depende de la infraestructura** (firewall, WAF, VPN) y no está en el repositorio se pregunta; si nadie lo confirma, es No verificable.
- **No se afirma cumplimiento** de una norma (OWASP ASVS, ISO 27001) sin una revisión formal que el responsable confirme.

## Verificación

- Cada ruta pública del §4 sale del inventario técnico y se comprueba que no pasa por el guardia de sesión.
- Cada secreto del §5 existe por nombre en `.env.example`, `compose.yml`, la configuración o el CI; y cada variable con pinta de secreto del inventario técnico está en el §5.
- El §3 coincide con la matriz de roles (mismos roles, mismos lugares de cumplimiento).
- Corre `check_docs.py`: detecta textos con pinta de secreto.
- Conteo para el resumen: rutas públicas, secretos listados, controles documentados, hallazgos por nivel de evidencia.

## Qué preguntarle al desarrollador

- Qué protege el servidor fuera del repositorio: firewall, proxy, túnel, VPN, WAF.
- Quién custodia cada secreto y cada cuánto se rota.
- Si hubo auditorías, pentests o incidentes de seguridad, y qué quedó pendiente.
- Si el repositorio es o será público, para decidir si va `SECURITY.md` en la raíz y a quién se reporta.
- Si existe una norma o política interna que el sistema debe cumplir.
