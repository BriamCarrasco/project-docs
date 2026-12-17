# Manual de administración y operación

**Para quién:** quien mantiene el sistema funcionando día a día: el administrador de la aplicación y TI.
**Objetivo:** que sepa qué revisar, qué tareas hacer y cada cuánto, y qué hacer paso a paso cuando algo falla, a cualquier hora y sin el desarrollador.
**Archivo:** `docs/07-operacion/MANUAL-DE-ADMINISTRACION-Y-OPERACION.md`.

## Qué va aquí y qué no

| Tema | Dónde va |
|---|---|
| Las pantallas de administración que se usan desde la app (crear usuarios, ver la bitácora, ajustes) | **Manual de usuario**, en la sección del rol administrador. Aquí solo se enlazan, desde la tarea que las usa |
| Instalar y publicar versiones | Guía de despliegue |
| Respaldar y restaurar | Plan de respaldos y recuperación |
| Configuración, monitoreo, logs, tareas periódicas, mantenimiento, incidentes, accesos | **Aquí** |

## De dónde sale cada dato

| Necesitas | Búscalo en |
|---|---|
| Configuración que cambia el comportamiento | variables de entorno, tablas de ajustes, archivos de configuración, constantes que se ajustan |
| Salud y monitoreo | endpoints `/salud` o `/health`, `healthcheck` del compose, métricas, alertas configuradas |
| Logs | configuración del logger (nivel, formato, destino), `docker logs`, rotación |
| Auditoría | bitácora o tabla de auditoría, quién la ve y cuánto tiempo se guarda |
| Tareas programadas | cron, `node-cron`, `@Scheduled`, Celery beat, `BackgroundService` (`scan_project.py` § Scheduled jobs) |
| Integraciones | clientes de sistemas externos, su prueba de conexión, sus mensajes de error |
| Límites y protecciones | topes de intentos, tamaños, tiempos de sesión: lo que un usuario puede reportar como "no me deja" |
| Fallas conocidas | mensajes de error del servidor, documentación existente, historial de incidentes que cuente el desarrollador |

## Estructura

```markdown
# Manual de administración y operación — <Producto>

**Versión documentada:** `<versión>`

<Qué cubre y a quién va dirigido. Enlaces a la guía de despliegue, al plan de respaldos y al manual de usuario.>

## Índice

## 1. Visión de la operación
<Qué componentes hay que mantener vivos (diagrama de despliegue simplificado), de qué sistemas externos depende y qué
pasa si cada uno cae.>

## 2. Responsables y contactos
<Tabla Tema | Responsable (rol o área, no nombres de personas, salvo que el desarrollador lo pida) | Cómo contactar | Horario.>

## 3. Configuración
<Tabla Parámetro | Dónde se cambia (variable, pantalla, tabla) | Valor actual o por defecto | Efecto | ¿Requiere reiniciar?>

## 4. Administración de usuarios y accesos
<Alta, cambio de rol, baja, desbloqueo y cambio de contraseña: cada tarea en una línea con su enlace al manual de usuario.
Accesos al servidor y a los sistemas externos: quién los tiene y cómo se revocan.>

## 5. Monitoreo
<Qué revisar, cómo y cada cuánto: salud, logs, espacio en disco, certificados, integraciones. Tabla Indicador | Cómo
verlo | Valor normal | Qué hacer si no lo es.>

## 6. Logs y auditoría
<Dónde están los logs, cómo leerlos (formato, nivel), cuánto se guardan. La bitácora de la app: qué registra y qué no.>

## 7. Tareas periódicas
<Tabla Tarea | Frecuencia | Cómo se hace | Responsable: renovar certificados, rotar secretos, actualizar dependencias,
revisar la bitácora, probar una restauración, limpiar datos viejos. Las tareas automáticas también, con dónde ver que corrieron.>

## 8. Procedimientos ante incidentes
### 8.1. <Síntoma: "La app no carga">
**Cómo se nota:** …
**Diagnóstico:** pasos numerados con comandos y lo que se espera ver.
**Solución:** pasos numerados.
**Si no se resuelve:** a quién escalar y qué información llevar.
<Uno por cada falla probable: servidor caído, base de datos caída, sistema externo caído o con credenciales vencidas,
disco lleno, certificado vencido, usuarios bloqueados por el tope de intentos, lentitud.>

## 9. Mantenimiento
<Actualizar dependencias y el sistema operativo, reiniciar con el menor impacto posible, limpiar datos.>

## 10. Registro de cambios de operación
<Tabla Fecha | Cambio | Quién (rol): cambios de configuración, de servidor o de accesos que no pasan por el código.>
```

## Reglas

- **Cada procedimiento de incidente se sigue sin pensar:** pasos numerados, comandos copiables y el resultado esperado de cada uno. Quien lo lee puede estar despertado a las 2 a. m.
- **Los incidentes salen de fallas posibles en este sistema,** no de una lista genérica. Por cada sistema externo y cada límite del código hay un procedimiento.
- **Un límite que bloquea a un usuario** (tope de intentos, sesión vencida) se documenta con cuánto dura y cómo se levanta, si se puede.
- **Nada de credenciales reales;** las variables por nombre.

## Verificación

- Cada parámetro de §3 existe en el código, y cada variable de entorno que cambia el comportamiento está en §3.
- Cada tarea programada del inventario técnico está en §7.
- Cada sistema externo tiene al menos un procedimiento en §8.
- Corre `check_docs.py`.

## Qué preguntarle al desarrollador

- Quién opera el sistema (área y horario) y a quién se escala.
- Qué monitoreo existe hoy fuera del código (alertas, uptime).
- Los incidentes que ya ocurrieron y cómo se resolvieron.
- Cuánto se guardan los logs y la bitácora.
