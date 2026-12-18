# Guía de desarrollo

**Para quién:** quien llega a programar en el proyecto: un desarrollador nuevo, un proveedor que lo recibe o el propio autor dentro de un año.
**Objetivo:** que en el primer día levante el proyecto en su equipo, entienda cómo se trabaja y haga un cambio correcto que pase todas las revisiones, sin preguntarle a nadie.
**Archivo:** `docs/05-desarrollo/GUIA-DE-DESARROLLO.md`.

**`CONTRIBUTING.md` en la raíz** (GitHub lo muestra al abrir un PR o un issue):
- **Si el proyecto acepta contribuciones externas,** se escribe según `references/contributing.md`: requisitos y flujo para quien no es del equipo. Enlaza a esta guía para el entorno local, los comandos y las convenciones, sin copiarlos.
- **Si no las acepta** (un equipo cerrado), queda como un puntero corto a esta guía, o no se crea.

La arquitectura explica cómo está armado el sistema. Esta guía explica **cómo se trabaja en él**. No repitas la arquitectura: enlázala.

## De dónde sale cada dato

| Necesitas | Búscalo en |
|---|---|
| Requisitos del equipo | `engines`, `.nvmrc`, `.python-version`, `global.json`, `rust-toolchain`, imagen base del Dockerfile, servicios del `compose.yml` para desarrollo |
| Cómo se levanta en local | scripts `dev` y `start`, `compose.yml`, `Makefile`, README, `.env.example` (nunca el `.env` real) |
| Datos de ejemplo | seeds, fuentes de datos en memoria, fixtures, modo demostración |
| Estructura del repositorio | árbol de carpetas (`scan_project.py` § Directory tree), workspaces |
| Convenciones | `CLAUDE.md`, `AGENTS.md`, `docs/convenciones.md`, configuración de lint, formato y `tsconfig` |
| Ramas, commits y PR | historial de git (`git log --oneline -50`), plantillas de PR e issues, `commitlint`, hooks (`husky`, `lefthook`, `pre-commit`) |
| Pruebas y calidad | scripts `test`, `lint`, `typecheck` y de cobertura, configuración de Vitest, Jest o pytest, SonarQube, workflows de CI |
| Qué significa "terminado" | `docs/convenciones.md`, plantilla de PR, pasos obligatorios del CI |
| Depuración | `.vscode/launch.json`, scripts `debug`, variables `DEBUG` o `LOG_LEVEL` |

## Estructura

```markdown
# Guía de desarrollo — <Producto>

**Versión documentada:** `<versión>`

<Qué encontrará el lector y qué debe leer antes (el documento de arquitectura).>

## Índice

## 1. Requisitos del equipo de desarrollo
<Tabla Herramienta | Versión | Para qué | Cómo comprobarla (comando y salida esperada).>

## 2. Levantar el proyecto en local
<Pasos numerados con comandos exactos, desde clonar hasta ver la app funcionando: dependencias, variables de entorno
(qué copiar de .env.example y qué valor poner a cada una para desarrollo), base de datos y migraciones, datos de
ejemplo, primer usuario, levantar y verificar (URL y lo que se debe ver).>

## 3. Estructura del repositorio
<Árbol de carpetas comentado, hasta dos o tres niveles. Dónde va cada tipo de cosa (pantalla, regla, ruta, prueba).>

## 4. Comandos del día a día
<Tabla Comando | Qué hace | Cuándo se usa. Solo scripts que existen.>

## 5. Convenciones
<Nombres, idioma, formato, manejo de errores, mensajes al usuario, estructura de un módulo. Lo que compruebe una
herramienta se enlaza, no se repite.>

## 6. Cómo hacer un cambio
### 6.1. Ramas y commits
### 6.2. Agregar <la pieza más común: una pantalla, un endpoint, un campo>, paso a paso
<Un ejemplo real del proyecto: qué archivos se tocan, en qué orden y qué prueba se agrega. Uno por cada tipo de
cambio frecuente.>
### 6.3. Migraciones de base de datos
### 6.4. Variables de entorno nuevas
<Todos los lugares donde hay que agregarla (compose, .env.example, documentación).>

## 7. Pruebas y calidad
<Cómo correr cada tipo de prueba, la cobertura mínima, cómo ver el informe, qué revisa el CI. El detalle está en el
plan de pruebas.>

## 8. Definición de terminado
<Lista de verificación antes de abrir un PR o desplegar.>

## 9. Depuración
<Cómo ver los logs en local, depurar el servidor y el navegador, simular un sistema externo.>

## 10. Problemas frecuentes al desarrollar
<Tabla Síntoma | Causa | Solución: puerto ocupado, migración pendiente, versión de Node distinta, caché del service worker…>
```

## Reglas

- **Cada comando se prueba o se comprueba contra el manifiesto.** `check_docs.py` valida los `npm run …` y `make …`.
- **Los ejemplos del §6.2 salen de un cambio real del proyecto:** busca en el historial de git un commit que agregó esa pieza y cuenta lo que tocó.
- **Lo que se hace distinto en Windows, macOS y Linux se dice** (rutas, scripts `.ps1` o `.sh`, finales de línea).
- **Nada de credenciales reales:** las variables de desarrollo llevan placeholders o los valores de `.env.example`.
- **No confundas "el comando existe" con "el comando funciona"** (`evidence.md`):
  - **Observado:** el script está en el manifiesto, el target en el Makefile, el hook en `.husky/`. Es lo normal en esta guía.
  - **Verificado:** seguiste el §2 en una carpeta limpia, o corriste el comando, y anotaste el resultado. Dilo en el resumen final ("§2 seguido en Windows 11, Node 22: funciona").
  - **Confirmado:** la convención de ramas o la definición de terminado que el desarrollador dio y no está en ninguna herramienta.
  - **Propuesto:** mejoras al flujo (un hook que falta, una prueba en el CI). Van al resumen final o a una sección de mejoras, no como si existieran.
  
  "Las pruebas pasan" o "el proyecto levanta con `npm run dev`" se escriben como hecho solo si se ejecutó.

## Verificación

- Cada comando del documento existe.
- Si puedes, sigue el §2 en una carpeta temporal y anota lo que falle. Pide permiso antes, porque instala dependencias y puede levantar servicios.
- Corre `check_docs.py`.

## Qué preguntarle al desarrollador

- La convención de ramas y de PR, si el historial no la deja clara.
- Los accesos que necesita un desarrollador nuevo (repositorio, sistemas externos de prueba, SonarQube) y a quién se piden.
- Los problemas frecuentes que ya conoce.
