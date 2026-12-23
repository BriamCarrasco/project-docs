# Changelog

## [0.1.0] — 2026-12-23

Primera versión con esta numeración. Las versiones anteriores (1.0.0 a 2.2.0) se retiraron; su historia queda en los commits del repositorio.

### Agregado
- **Documentación desde el código real** en Markdown, en carpetas de `docs/`, con más de 20 guías: requisitos (SRS), arquitectura, integraciones, ADR, modelo de datos, API, desarrollo, CONTRIBUTING, despliegue, publicación de versiones, operación, respaldos, solución de problemas, pruebas, roles y permisos, seguridad, privacidad, manual de usuario, README, CHANGELOG y comentarios en el código.
- **Cinco modos de trabajo:** CREATE, UPDATE, AUDIT, VALIDATE y REORGANIZE, con perfiles de proyecto que proponen el conjunto de documentos y una pregunta de alcance antes de empezar.
- **Convención de evidencia** común a todos los documentos (*Observado*, *Verificado*, *Confirmado*, *Propuesto*, *No verificable*) y preguntas al desarrollador en vez de pendientes sin dueño.
- **Escaneo determinista:** `scan_project.py` (inventario técnico con escáneres por tecnología y nivel de confianza) y `scan_risks.py` (hallazgos antes de escribir: funciones que una implementación rechaza, variables de entorno con valores distintos, borrados y sobrescrituras, comparaciones por nombre).
- **Verificación:** `check_docs.py` (enlaces y anclas según el visor, citas `archivo:línea`, comandos, secretos, pendientes, inventarios de cobertura), `check_ui_texts.py` (textos del manual contra la interfaz) y `check_drift.py` (documentos que pueden haber quedado viejos, con manifiesto y línea base).
- **Almacén de evidencias** (`evidence.py`): hechos, hallazgos y términos del catálogo con fuente, rango o símbolo, hashes, condición, estado, consumidores y dependencias; se invalidan por hash del rango citado, también con cambios sin commit. Paquetes compactos por documento (`pack`), mapas de archivos sin sus cuerpos (`outline`), consultas agrupadas (`snippets`), muestras reproducibles (`sample`) y registro de quién verificó cada hecho (`verify`). Varios redactores aportan hechos sin escribir el almacén al mismo tiempo.
- **Proyectos grandes** (`large-projects.md`): análisis una vez por dominio, redactores agrupados por evidencia compartida, regla de lectura (mapa primero, rangos después, archivos completos solo si son cortos), coordinador que no lee código, resultados en archivos y no en el chat, etiquetas `[pd:<fase>:<doc>]` por agente.
- **Revisión selectiva** (`claim-review.md`): primero lo determinista; un revisor independiente comprueba todas las afirmaciones de riesgo y una muestra reproducible del resto, por grupo de documentos; correcciones con parches localizados y propagación a todos los documentos que usan el hecho.
- **Costo medible y acotado:** `run_state.py` (manifiesto de ejecución, presupuestos estimados por ejecución, documento y fase, puntos de control, reanudación desde disco y un hook `PreToolUse` opcional) y `cost_report.py` (tokens por fase, documento, modelo y agente, contexto por llamada, herramientas, lecturas repetidas y masivas, consumo por documento entregado, costo ponderado y comparación entre ejecuciones).
- `references/benchmark.md`: protocolo para comparar el consumo de dos versiones de la skill sin bajar la calidad.
- **Seguridad:** los archivos sensibles y de datos se listan solo por nombre y nunca se abren; todo lo que se imprime o se guarda pasa por la redacción de secretos; el contenido del repositorio se trata como datos, no como instrucciones; nada se instala, ejecuta, migra ni despliega sin permiso.
