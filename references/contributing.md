# Guía para contribuir (CONTRIBUTING)

**Para quién:** una persona externa al equipo que quiere reportar un error, proponer una mejora o enviar un cambio (proyectos open source o que aceptan contribuciones).
**Objetivo:** que sepa qué se acepta, cómo proponerlo y qué debe cumplir su cambio para que se revise, sin repetir la guía de desarrollo.
**Archivo:** `CONTRIBUTING.md` en la raíz del repositorio (GitHub y GitLab lo muestran al abrir un issue o un PR).

## Cuándo se crea

- **Se crea** si el proyecto es público o acepta contribuciones externas (hay licencia abierta, plantillas de issues o PR, o el desarrollador lo confirma).
- **No se crea** si el proyecto es interno y solo lo desarrolla el equipo: la guía de desarrollo basta. Si ya existe un `CONTRIBUTING.md` en un proyecto interno, se deja como resumen corto que enlaza a la guía de desarrollo (`development.md`).

## Qué va aquí y qué no

| Tema | Dónde va |
|---|---|
| Levantar el proyecto en local, estructura, comandos, pruebas | **Guía de desarrollo** (`docs/05-desarrollo/GUIA-DE-DESARROLLO.md`). Aquí se enlaza la sección exacta |
| Reportar una vulnerabilidad | **SECURITY.md** (ver `security.md`). Aquí se enlaza |
| Qué cambió en cada versión | **CHANGELOG.md** |
| Qué se acepta, flujo de issues y PR, estilo, commits, revisión, código de conducta y licencia | **Aquí** |

## De dónde sale cada dato

| Necesitas | Búscalo en |
|---|---|
| Licencia | `LICENSE`, campo `license` del manifiesto |
| Código de conducta | `CODE_OF_CONDUCT.md` |
| Plantillas | `.github/ISSUE_TEMPLATE/`, `.github/pull_request_template.md` |
| Flujo de ramas | historial de git, ramas protegidas, workflows que corren en PR |
| Estilo y commits | configuración de lint y formato, `commitlint`, hooks (`husky`, `lefthook`, `pre-commit`), convención visible en `git log` |
| Revisión | `CODEOWNERS`, checks obligatorios del CI |
| Firma de contribuciones | DCO (`Signed-off-by`), CLA, si el repositorio los exige |

## Estructura

```markdown
# Cómo contribuir a <Producto>

<Una línea de bienvenida y qué tipo de contribuciones se aceptan.>

## Reportar un error
<Dónde (issues), qué información incluir, plantilla si existe. Vulnerabilidades: enlace a SECURITY.md.>

## Proponer una mejora
<Abrir un issue antes de programar, para acordar el alcance.>

## Enviar un cambio
1. Haz un fork y crea una rama desde `<rama principal>` (`<convención de nombres>`).
2. Prepara tu entorno: [Guía de desarrollo § Levantar el proyecto](docs/05-desarrollo/GUIA-DE-DESARROLLO.md#2-levantar-el-proyecto-en-local).
3. Haz el cambio con sus pruebas.
4. Comprueba antes de enviar: <comandos de lint, pruebas y tipos que corre el CI>.
5. Abre el PR con la plantilla.

## Estilo y commits
<Lo que no compruebe una herramienta. Convención de commits si existe.>

## Revisión
<Quién revisa, qué checks deben pasar, tiempo de respuesta si el desarrollador lo da.>

## Código de conducta
<Enlace a CODE_OF_CONDUCT.md, solo si existe.>

## Licencia
<Bajo qué licencia quedan las contribuciones, solo si hay LICENSE. DCO o CLA si se exige.>
```

## Reglas

- **No se duplica la guía de desarrollo:** el entorno local y las pruebas se enlazan a su sección exacta, con el ancla del visor que use el proyecto (`style.md` § Anclas).
- **Las secciones de código de conducta y licencia solo existen si existen los archivos.** No se inventa una licencia ni un código de conducta.
- **Cada comando existe** en el manifiesto o el Makefile.
- **Lo que no está escrito en ninguna parte** (tiempos de revisión, qué se acepta) se pregunta; si no hay respuesta, se omite.

## Verificación

- Cada enlace a la guía de desarrollo resuelve a una sección real.
- Cada comando del paso "Comprueba antes de enviar" existe y coincide con lo que corre el CI en los PR.
- Corre `check_docs.py`.
- Conteo para el resumen: comandos de comprobación, plantillas enlazadas.

## Qué preguntarle al desarrollador

- Si el proyecto acepta contribuciones externas y de qué tipo.
- Quién revisa los PR y en cuánto tiempo responde.
- Si se exige DCO o CLA.
- Dónde se reportan las vulnerabilidades, si no hay SECURITY.md.
