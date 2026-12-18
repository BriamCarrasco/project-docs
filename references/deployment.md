# Guía de despliegue

**Para quién:** quien instala el sistema en un servidor o publica una versión nueva (TI, DevOps, el propio desarrollador dentro de un año).
**Objetivo:** llevar el sistema de cero a producción, publicar cada versión nueva y volver atrás si sale mal, sin improvisar.
**Archivo:** `docs/06-despliegue/GUIA-DE-DESPLIEGUE.md`.

Lo que viene después del despliegue tiene su propio documento: la operación diaria en el manual de administración y operación (`operations.md`) y los respaldos en el plan de respaldos y recuperación (`backup-recovery.md`). Esta guía los enlaza, no los repite.

## De dónde sale cada dato

Lo que este documento necesita y casi nunca está en el código: el servidor y el dominio de producción, los entornos que existen (pruebas, producción) y quién tiene los accesos. Pregúntalo al inicio (`SKILL.md` § 3.5).

| Necesitas | Búscalo en |
|---|---|
| Cómo corre en producción | `Dockerfile`, `compose.yml`, `Procfile`, `vercel.json`, `serverless.yml`, scripts `start`, servicios systemd, proxy (`nginx`, `Caddyfile`, `deploy/`) |
| Variables y secretos | `.env.example` o `.env.ejemplo` y sus usos reales (`scan_project.py` los lista). **Nunca** los `.env` reales |
| Requisitos | `engines`, `.nvmrc`, `python_requires`, imagen base del Dockerfile, servicios del compose |
| Base de datos | migraciones, seeds, comandos `db:*` o `bd:*`, `drizzle.config`, `alembic.ini`, `prisma/` |
| CI/CD | `.github/workflows/`, `.gitlab-ci.yml`, `azure-pipelines.yml`, `Jenkinsfile` |
| Versionado | `version` del manifiesto, tags de git, etiquetas de la imagen Docker |
| Salud | endpoints `/salud` o `/health`, `healthcheck` del compose |

## Estructura

```markdown
# Guía de despliegue — <Producto>

**Versión documentada:** `<versión>`

<Qué cubre. Qué accesos asume que tiene el lector (sin explicar cómo obtenerlos). Enlaces al documento de
arquitectura, al manual de administración y operación y al plan de respaldos.>

## Índice

## 1. Arquitectura del despliegue
<Qué corre dónde: contenedores, servicios gestionados, dominios, proxy. Diagrama.>

## 2. Entornos
<Tabla Entorno | Para qué | Dónde corre | URL | Datos (de prueba o reales) | Quién despliega.>

## 3. Requisitos previos
<Servidor (sistema operativo, CPU y RAM si se saben), software y versiones, puertos, accesos, dominios y certificados.>

## 4. Variables de entorno y secretos
<Tabla Variable | Para qué | Obligatoria | Ejemplo o valor por defecto | Dónde se usa, agrupada por tema (base de datos,
correo, integraciones). Cuáles son secretas y dónde se guardan (secretos del CI, bóveda, archivo en el servidor).>

## 5. Instalación de cero
<Pasos numerados con comandos exactos y copiables, en orden: preparar el servidor → obtener el código o la imagen →
configurar las variables → base de datos (migraciones, datos iniciales, primer administrador) → levantar → verificar.>

## 6. Publicar una versión nueva
<Pasos numerados: qué versión publicar, aviso a los usuarios si hay corte, respaldo previo (enlace al plan de
respaldos), migraciones, actualizar, verificar. Cuánto dura el corte, si lo hay.>

## 7. Verificación después de desplegar
<Lista de comprobaciones con su resultado esperado: salud, inicio de sesión, una acción de lectura y una de escritura,
conexión con cada sistema externo, logs sin errores.>

## 8. Volver a la versión anterior
<Cuándo hacerlo y cómo, paso a paso. Qué pasa con las migraciones ya aplicadas: si no se pueden revertir, dilo y
enlaza la restauración del plan de respaldos.>

## 9. Integración y despliegue continuos (CI/CD)
<Qué hace cada workflow, cuándo corre, qué secretos necesita y qué publica.>

## 10. Problemas al desplegar
<Tabla Síntoma | Causa probable | Cómo verificar | Solución: variable faltante, migración pendiente o fallida, puerto
ocupado, certificado, imagen que no arranca, healthcheck que falla.>
```

## Reglas

- **Cada comando existe** (script del manifiesto, target del Makefile, servicio del compose). `check_docs.py` valida los `npm run …` y `make …`.
- **Indica en qué máquina y directorio se ejecuta cada comando** cuando no es obvio: el servidor o tu equipo, la raíz o `apps/api`.
- **Los ejemplos de variables usan placeholders,** nunca valores reales.
- **Una migración que no se puede revertir se advierte antes del paso,** no después.
- **Separa lo configurado de lo comprobado** (`evidence.md`):
  - **Observado:** lo que está en el repositorio: el `Dockerfile`, el `compose.yml`, el workflow de CI, el `healthcheck`. No prueba que el servidor de producción use esa versión de los archivos.
  - **Verificado:** un despliegue o una vuelta atrás que se ejecutó y quedó registrado (el log del CI, la fecha y el resultado).
  - **Confirmado:** el servidor, el dominio, los entornos, quién despliega y la ventana de mantenimiento, según el desarrollador o TI.
  - **No verificable:** lo que depende de accesos que no tienes (el firewall, el proxy del servidor, el gestor de secretos). Dilo, con quién lo sabe.
  - **Propuesto:** lo que recomiendas y no existe (un entorno de pruebas, un rollback automático).
  
  Un procedimiento de "Volver a la versión anterior" que nunca se probó se escribe igual, pero lo dice: "Procedimiento no probado todavía".

## Verificación

- Cada variable que usa el código está en la tabla del §4, y cada variable de la tabla se usa en el código.
- Cada comando del documento existe.
- Corre `check_docs.py`.

## Qué preguntarle al desarrollador

- Los entornos que existen, sus URL y quién despliega en cada uno.
- Dónde se guardan los secretos de producción.
- Si hay una ventana de mantenimiento acordada con los usuarios.
- Si alguna vez se volvió atrás una versión, y cómo se hizo.

## Manual técnico consolidado

Cuando se pide un único "manual técnico" (por ejemplo, como entregable para un cliente o para TI), arma `docs/00-manual-tecnico/MANUAL-TECNICO.md` con:

1. Introducción (propósito, alcance, a quién va dirigido)
2. Descripción general del sistema y arquitectura (resumen del documento de arquitectura, con diagramas)
3. Stack tecnológico y requisitos
4. Instalación y configuración (de esta guía)
5. Modelo de datos (resumen, con enlace al modelo y diccionario)
6. Integraciones y API (resumen, con enlace a la referencia de API)
7. Seguridad y matriz de roles (resumen, con enlace)
8. Despliegue, CI/CD y operación
9. Respaldos y recuperación (resumen del plan)
10. Mantenimiento (dependencias, tareas programadas, monitoreo)
11. Solución de problemas
12. Anexos (variables de entorno completas, comandos, glosario técnico)

Si ya existen los documentos separados, el consolidado resume y enlaza en vez de copiar todo, salvo que el usuario pida un archivo autocontenido.
