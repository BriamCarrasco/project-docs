# Solución de problemas

**Para quién:** el técnico o administrador que recibe un reporte ("no carga", "no sincroniza", "no deja entrar") y debe encontrar la causa.
**Objetivo:** ir del síntoma a la causa con diagnósticos seguros, en orden, y saber cuándo y a quién escalar.
**Archivo:** `docs/07-operacion/SOLUCION-DE-PROBLEMAS.md`. Solo se escribe si se pide o si los problemas transversales no caben en los documentos existentes.

## Qué va aquí y qué no

| Tema | Dónde va |
|---|---|
| Mensajes de error que ve el usuario y qué hacer | **Manual de usuario**, referencia de errores. Aquí se enlaza |
| Procedimientos de incidente del servidor (caída, disco lleno, certificado vencido) | **Manual de administración y operación**, procedimientos ante incidentes. Aquí se enlaza |
| Problemas al levantar el proyecto en local | **Guía de desarrollo**, problemas frecuentes |
| Problemas al desplegar | **Guía de despliegue** |
| Problemas transversales o técnicos que cruzan varios documentos (instalación en equipos de usuarios, sincronización, integraciones, rendimiento, datos inconsistentes) | **Aquí** |

Si todos los problemas caben en los documentos anteriores, esta guía no se escribe.

## De dónde sale cada dato

| Necesitas | Búscalo en |
|---|---|
| Síntomas | mensajes de error del código, textos de la interfaz, issues del repositorio, incidentes que cuenta el desarrollador |
| Causas | las condiciones que producen cada error en el código (validaciones, timeouts, excepciones capturadas) |
| Diagnóstico | endpoints de salud, logs y su formato, comandos de solo lectura (`docker ps`, `docker logs`, `systemctl status`, consultas `SELECT`), herramientas de la app (pantalla de estado, bitácora) |
| Soluciones | procedimientos existentes, scripts de mantenimiento del repositorio, respuestas del desarrollador |
| Escalamiento | responsables del manual de operación y de las integraciones |

## Estructura

```markdown
# Solución de problemas — <Producto>

**Versión documentada:** `<versión>`

<Cómo usar esta guía. Enlaces a la referencia de errores del manual de usuario y a los procedimientos de incidente.>

## Índice

## 1. Antes de empezar
<Información que hay que reunir (versión, hora, usuario afectado, mensaje exacto), accesos necesarios y la regla:
primero diagnósticos de solo lectura.>

## 2. Tabla rápida
<Tabla Síntoma | Causa probable | Sección. Una fila por problema.>

## 3. <Síntoma, con las palabras del usuario: "La app no sincroniza">
**Cómo se nota:** …
**Diagnóstico:** pasos numerados, de solo lectura, con comando o pantalla y lo que se espera ver.
**Causas posibles:** de la más probable a la menos, cada una con cómo confirmarla.
**Solución:** pasos numerados. Toda acción que cambie datos o reinicie servicios va precedida de `> **Importante:**`.
**Comprobación:** cómo saber que quedó resuelto.
**Si no se resuelve:** a quién escalar y qué información llevar.

## 4. Escalamiento
<Tabla Tema | Responsable (rol o área) | Cómo contactar | Qué información enviar.>
```

## Reglas

- **Diagnóstico de solo lectura primero.** Ver logs, el estado o una consulta `SELECT` antes de reiniciar, borrar o modificar algo.
- **Nada destructivo sin advertencia previa:** reiniciar, borrar caché, modificar datos o restaurar llevan `> **Importante:**` antes del paso, con lo que se pierde y cómo volver atrás.
- **Nada contra producción sin autorización.** Los comandos que tocan producción dicen quién debe autorizarlos.
- **No se copian** los procedimientos del manual de operación ni la referencia de errores del manual de usuario: se enlazan desde el síntoma.
- **Cada causa sale del código o de un incidente real** que contó el desarrollador. Una causa deducida pero no comprobada se pregunta. Si nadie la confirma, queda como *No verificable*, con quién puede confirmarla (ver [evidence.md](evidence.md)).

## Verificación

- Cada mensaje de error citado existe en el código.
- Cada comando de diagnóstico es de solo lectura, o está advertido.
- Ningún problema está documentado en dos lugares: si ya está en el manual de usuario o en operación, aquí solo hay un enlace.
- Corre `check_docs.py`.
- Conteo para el resumen: problemas documentados, cuántos salen del código y cuántos de incidentes contados por el desarrollador.

## Qué preguntarle al desarrollador

- Los problemas que más se reportan y cómo se resuelven hoy.
- Qué accesos tiene quien diagnostica (servidor, base de datos, equipos de los usuarios).
- A quién se escala cada tipo de problema.
