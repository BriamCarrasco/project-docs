# Changelog

## [Sin publicar]

El consumo se ataca donde está, no en las correcciones. En una sesión medida, más de 1 000 de las 1 196 llamadas al modelo eran consultas de una sola búsqueda o lectura, cada una releyendo un contexto con mediana de 135 k tokens; la lectura de caché (177 M) era casi todo el volumen y la corrección, cerca del 3 %. Este flujo analiza una vez, reutiliza la evidencia, agrupa las consultas y revisa solo lo que tiene riesgo. Las reducciones son metas de diseño, todavía no medidas (`references/benchmark.md`).

### Agregado
- `evidence.py`: almacén de evidencias en JSONL (hechos, hallazgos y términos del catálogo, con dominio, fuente, rango o símbolo, hashes, condición, estado, consumidores, dependencias y riesgo). `check` invalida por hash del rango citado, también con cambios sin commit, y propaga a lo que depende; `pack` arma el paquete de un documento; `snippets` trae varios rangos, símbolos y patrones en una sola llamada; `sample` da una muestra reproducible de afirmaciones; `verify` registra quién comprobó un hecho. Rechaza archivos sensibles y redacta secretos.
- `run_state.py`: manifiesto de ejecución (versión de la skill, snapshot, documentos, tareas, dependencias, salidas con hash, pendientes), presupuestos estimados por ejecución, documento y fase, puntos de control con las transcripciones, reanudación desde disco y un hook `PreToolUse` opcional que bloquea lanzar agentes con el presupuesto agotado. No deja marcar como verificado un documento incompleto.
- `cost_report.py`: entrada no cacheada, creación y lectura de caché y salida por separado; totales por fase (exploración, redacción, coordinación, revisión, corrección, integración y desconocida), documento, modelo y agente; llamadas al modelo y a herramientas, agentes y reanudaciones; tamaño de contexto por llamada (mediana, p95, máximo); herramientas y volumen de resultados; lecturas repetidas y archivos leídos por varios agentes; consumo por documento entregado; costo ponderado con `--rates`; `--compare` entre dos ejecuciones; etiquetas explícitas `[pd:<fase>:<doc>]` y cobertura de la atribución.
- `references/benchmark.md`: línea base histórica, metas, protocolo y comandos para comparar versiones.
- `evidence.py outline`: el mapa de uno o más archivos sin sus cuerpos (definiciones, rutas, tablas y políticas SQL, y los textos que ve el usuario), con su línea, para elegir qué rangos abrir con `snippets`. En una ejecución medida con este flujo, 138 de 376 resultados de herramientas eran archivos enteros volcados con `cat` (el 69 % de lo leído) y un redactor escribió su propio script para resumir componentes; con `outline`, un componente de 16 k caracteres queda en 2 k.
- `cost_report.py`: lecturas masivas («Bulk results»), los resultados de herramientas de más de 15 000 caracteres, por agente y en proporción del volumen leído.

### Cambiado
- Flujo de proyectos grandes (`large-projects.md`): presupuesto en la pregunta de alcance, análisis una vez por dominio, redactores agrupados por evidencia compartida con un paquete por documento, resultados en archivos y no en el chat del coordinador, puntos de control y reanudación. El coordinador gestiona el flujo y no investiga.
- Revisión (`claim-review.md`): primero lo determinista; el revisor independiente comprueba todas las afirmaciones de riesgo y una muestra reproducible del resto, por grupo de documentos; un hecho repetido se comprueba una vez; correcciones con parches localizados y propagación a los consumidores del hecho. Reemplaza el mínimo fijo de 10 o 15 afirmaciones por documento.
- Hechos y hallazgos (`hallazgos.md`): van al almacén en lugar de las secciones del inventario; antes de repartir se revisan solo los marcados de riesgo; la muestra temprana solo con motivo.
- `SKILL.md`: tamaño del flujo según el pedido, consultas agrupadas, paquetes por documento y el costo por documento en el resumen final.
- Encargos a redactores y revisores (`large-projects.md`, `claim-review.md`): regla de lectura explícita. Primero `outline`, después `snippets` de los rangos; un archivo completo solo si tiene menos de ~150 líneas; nunca varios archivos enteros por llamada ni salidas cortadas con `head -c`. Los revisores abren solo los rangos que citan las afirmaciones. Nombrar `snippets` en el encargo no bastó: no se usó ni una vez.
- El coordinador no lee código fuente ni resultados guardados de herramientas (`large-projects.md`, `SKILL.md`): en la ejecución medida hizo el 38 % de la lectura de caché.
- Los redactores escriben los hechos que comprobaron en `<run>/tasks/<id>.facts.json` en vez de escribir en el almacén (evita escrituras simultáneas), y el coordinador los agrega al cerrar la etapa. `evidence.py add` acepta varios `--file`, ignora registros idénticos a los guardados, salta los inválidos con `--skip-invalid` e imprime los IDs agregados.
- `cost_report.py`: la métrica principal es el consumo por documento entregado; la proporción de corrección pasa a secundaria. La descripción sin coincidencias ya no se cuenta como redacción, sino como desconocida. El JSON cambió (`schema: 2`).

### Corregido
- `cost_report.py`: los documentos escritos por consola (redirección, `tee`, `sed -i`, `Set-Content`, un script que abre el archivo) no se contaban como entregables, así que el consumo por documento no salía cuando los agentes editaban así. Los archivos de trabajo ocultos (`.inventario-*.md`) y la documentación de terceros (`node_modules/…/docs`) no cuentan.
- `cost_report.py`: los mensajes que una sesión ramificada copia de su origen se contaban como gasto propio, y un subagente compartido entre dos sesiones se podía contar dos veces. En la sesión medida eran 0,2 M de entrada nueva, 8,8 M de lectura de caché y 80 k de salida.
- `cost_report.py`: un subagente cuya descripción nombra una revisión en cualquier parte (no solo al inicio) cuenta como revisión, y las ediciones de la sesión principal a documentos de `docs/` después de lanzar un revisor cuentan como corrección. Antes, las correcciones que hacía la sesión principal quedaban como coordinación.

## [2.2.0] — 2026-12-22

Los errores se buscan antes de escribir, no en la revisión final. En una documentación de 12 documentos, la revisión final encontró un 22 % de afirmaciones falsas y corregirlas costó cerca del 15 % de los tokens; casi todas se podían ver antes de redactar.

### Agregado
- `scripts/scan_risks.py`: pasada de hallazgos antes de escribir. Funciones que una implementación rechaza (501, `NotImplemented`, también a través de un helper) junto a las otras implementaciones del mismo nombre; variables de entorno con su valor en el código, en `compose`, en el `.env` de ejemplo y en la documentación (`DIFFERS`); ids aleatorios junto a una llave de idempotencia; comparaciones por nombre; borrados y sobrescrituras (*upserts*) al restaurar, importar o purgar. Reconoce funciones de JS/TS, Python, Rust, Go, Kotlin y métodos con tipo (Java, C#, Dart), y salta el código generado.
- `scripts/cost_report.py`: tokens por etapa (redactar, revisar, corregir, integrar, coordinar) desde el registro de la sesión y sus subagentes, con la proporción de corrección.
- `references/hallazgos.md`: la pasada de hallazgos, la lista `## Hallazgos` con IDs, los hechos compartidos con ID y condición revisados antes de repartirlos, comprobar al escribir, la muestra temprana y la medición.
- `scan_project.py --sections findings`: la sección "## Hallazgos" del inventario.
- `claim-review.md` § Meta: más de ~5 % de afirmaciones falsas indica qué etapa anterior falló.

### Cambiado
- `check_docs.py` comprueba las citas de código en la prosa: resuelve rutas parciales (`servicios/escanear.ts:38`) por sufijo, acepta listas (`:8,25-28`) y da **ERROR** `source-line-out-of-range` si la línea pasa del largo del archivo. Antes solo se revisaba en los inventarios y en rutas desde la raíz. Una ruta parcial que no corresponde a ningún archivo da el aviso `source-ref-unresolved`.
- Los redactores comprueban en el código cada absoluta, conteo, límite y permiso mientras escriben, preguntándose si vale con todas las configuraciones; corren `check_docs.py --files` antes de entregar y devuelven su lista de afirmaciones de riesgo, de la que parte el revisor.
- Un documento empieza cuando lo que lo alimenta está revisado y corregido, no solo escrito (el plan de pruebas después de la revisión del SRS).
- Las correcciones las aplica el redactor del documento, reanudado; los documentos grandes se escriben por secciones guardadas, para reanudar sin volver a leer.
- El resumen final incluye el costo por etapa.

## [2.1.1] — 2026-12-21

### Cambiado
- La revisión de afirmaciones la hace siempre un revisor independiente cuando se pueden lanzar subagentes, también en un encargo de un solo documento o si quien redacta ya es un subagente. La autorrevisión queda solo para cuando no hay esa herramienta, y el resumen final dice quién revisó.
- El manual de usuario no menciona rutas de navegación internas (`/library`) en apps móviles o de escritorio; la URL va solo en apps web, donde la persona la ve en el navegador.

## [2.1.0] — 2026-12-20

### Agregado
- `scan_project.py --summary`: índice del inventario, una línea por sección con su clave y su conteo, y las categorías de la evidencia por escáner.
- `scan_project.py --sections`: solo las secciones pedidas (`tests,ci`, `evidence.<categoría>`, y `catalog` y `facts` para las secciones que agrega el coordinador). La cabecera y los archivos sensibles se conservan siempre.
- `scan_project.py --from`: filtra un inventario guardado sin volver a recorrer el proyecto.
- La cabecera del inventario dice con qué commit y cuántos cambios sin commit se tomó (`Snapshot:`), para saber si lo reutilizado sigue vigente.
- `check_docs.py --summary`: cada error completo y los avisos agrupados por código (cantidad y los 3 primeros). Mismas comprobaciones y mismo código de salida.
- `references/scripts.md`: fuente única de comandos, opciones y salidas de los scripts, qué secciones del inventario usa cada documento y cómo reutilizar resultados dentro de una ejecución.
- `SKILL.md` § Qué leer en cada etapa: cada guía se carga cuando la etapa la necesita.
- Licencia `GPL-3.0-or-later` (`LICENSE`).

### Cambiado
- Los redactores de proyectos grandes leen su extracto del inventario (`--from … --sections …`) en vez del inventario completo; el encargo lleva rutas y comandos, no copias. Los hechos compartidos llevan `archivo:línea` y se vuelven a comprobar si su fuente cambió. No se lanzan subagentes para lo que resuelve un script.
- El revisor de afirmaciones recibe los hechos compartidos solo para comparar: cada afirmación la comprueba en el código.
- UPDATE ubica las secciones afectadas antes de leer y no regenera documentos enteros cuando basta una sección.
- El formato de los pendientes tiene una sola fuente (`evidence.md` § Pendientes); se corrigieron dos copias que no incluían la respuesta sugerida.
- `SKILL.md` remite a `scripts.md` en vez de repetir qué comprueba cada script; `workflows.md` ya no repite la tabla de modos, y `style.md` remite a REORGANIZE en vez de repetir sus pasos.
- README reescrito: qué problema resuelve, características, instalación global y por proyecto, uso por modo, tecnologías compatibles, arquitectura, calidad, limitaciones y licencia.

## [2.0.0] — 2026-12-18

### Agregado
- Modos CREATE, UPDATE, AUDIT, VALIDATE y REORGANIZE (`references/workflows.md`).
- `check_drift.py` y manifiesto de documentación (`references/maintenance.md`).
- Escáneres para Flutter, Spring Boot, Angular, React Native/Expo, Rust y SQLite.
- Niveles de evidencia (`references/evidence.md`) y perfiles de proyecto (`references/project-profiles.md`).
- Guías de seguridad, privacidad, publicación, integraciones, solución de problemas y CONTRIBUTING.
- Suite de pruebas `tests/` y CI.
- Revisión de afirmaciones contra el código (`references/claim-review.md`), obligatoria antes de entregar en CREATE y parte de UPDATE y AUDIT. Prioriza las afirmaciones absolutas, los conteos, las negativas, las acciones destructivas y las que tienen varios puntos de entrada. Si hay subagentes, la hace un revisor que no redactó el documento.
- Modo sin preguntas (`evidence.md` § Cuando no se puede preguntar): cada duda se comprueba en el código, se marca *En revisión* (posible bug), *Propuesto* (recomendación) o `TODO` con la respuesta sugerida y quién debe responder. Ya no se juntan en una sección de supuestos.
- Hechos compartidos en proyectos grandes (`large-projects.md`): los hechos que repiten varios documentos se fijan antes de repartir, los redactores devuelven las contradicciones, y al corregir un hecho se busca en todos los documentos.
- `check_docs.py` avisa cuando se publica algo *Inferido*, cuando hay una sección de supuestos sin confirmar y cuando un `TODO` o pendiente no dice quién responde. Una palabra solo mencionada en `código` o entre comillas no cuenta como pendiente.
- Revisión de afirmaciones, tras la segunda prueba con la app Flutter: cada hallazgo del revisor se comprueba antes de corregir; nuevos patrones a revisar (botones que cambian de efecto según el objeto, reglas de fusión al importar campo por campo, elementos que dependen del tamaño de pantalla y de los datos); un revisor cortado se reanuda.
- Los pendientes del manual llevan la respuesta que sugiere la app, en palabras del lector.

### Cambiado
- `check_docs.py`: valida las fuentes y anclas de los inventarios, estados `[-]`/`[?]`, el total declarado, anclas por visor (GitHub, Docsify, MkDocs), comandos por carpeta y `--json`. Ruta inexistente en `--files` → salida 2; sin documentos → salida 1; los pares de idioma solo se exigen con `--bilingual`.
- `check_ui_texts.py`: estados explícitos, sin aprobación por 60 %, etiquetas en negrita, más formatos i18n, `--strict` y registro de triaje.
- Formato único de pendientes con responsable.

### Corregido
- Escáner de Flutter, a partir de la prueba con una app real:
  - pantallas = los widgets que construye una ruta (sin widgets privados `_X`); rutas anidadas con su ruta completa, nombre, widget y `ShellRoute`, sin duplicados;
  - tablas de Drift con clave primaria, claves foráneas, nulos, valores por defecto, `unique` y enums; providers por tipo;
  - claves de los ARB y si coinciden con la plantilla; sección `flutter:` (assets, fuentes, shaders); FFI y canales con la plataforma; permisos, filtros de intent y `<queries>` del manifiesto de Android;
  - tipo de cada prueba (unitaria, de widgets, de integración) y qué script, instalador o CI construye cada plataforma.
- Carpetas como `storage`, `bin` o `build` dentro del código fuente ya no se saltan (Rust `src/bin/`, Flutter `lib/data/storage/`); fuera de él se saltan y se informan.
- Sin falsos positivos: tablas sacadas de SQL de pruebas, roles ARIA de EPUB (`doc-*`), "tareas programadas" por palabras como *acronym*, código generado y archivos como `tokens.dart` marcados como sensibles.
- El árbol de carpetas respeta `.gitignore` y coincide con los conteos.
- Segunda prueba con la app Flutter:
  - el inventario muestra el tipo de cada prueba y el nombre y widget de cada ruta; cada pantalla dice qué ruta o qué widget la construye;
  - reconoce `flutter build` escrito como lista de argumentos y el CI que llama a un script de publicación;
  - las licencias de terceros (fuentes, librerías, binarios) salen en su propia sección, no como documentación;
  - ya no toma como permiso una comparación con un rol ARIA, como tarea programada un `Timer.periodic`, ni como mensaje al usuario el texto de una excepción;
  - cuenta líneas de GLSL e Inno Setup, reconoce `.cc` como C++ y muestra el filtro `MAIN`/`LAUNCHER` de Android.
- Tercera prueba con la app Flutter:
  - cuenta las pruebas declaradas con envoltorios de `testWidgets`/`test` (p. ej. `readerTest(...)` definido en `test/support/`);
  - cada plataforma separa qué la compila, qué CI llama a ese script (con línea) y qué solo la empaqueta (instalador, `linux/packaging/`); las plataformas sin carpeta se dicen ausentes;
  - con repositorio git, un archivo versionado que coincide con `.gitignore` se analiza igual (`git ls-files`, solo lectura);
  - el árbol marca los archivos sensibles ignorados que se listan solo por nombre;
  - en Dart, solo un archivo con `main()` es punto de entrada.
- Cuarta prueba con la app Flutter:
  - las funciones auxiliares de flecha (`Book _book(...) => …;`) ya no se toman por envoltorios de pruebas; un envoltorio debe pasar su propio parámetro como descripción, y si es privado (`_x`) solo cuenta en su archivo;
  - solo cuenta como prueba un `test`/`testWidgets` con descripción de texto (`test(pixel)` es una función local);
  - el título de la sección de pruebas muestra el total por tipo, y los drivers de `test_driver/` salen como drivers, no como ayudantes;
  - los permisos de Android e iOS pasan a la categoría `device_permission` (guía de privacidad) y ya no aparecen en «Permission checks», la base de la matriz de roles.
- Se detectan `--dart-define` (`bool/int/String.fromEnvironment`), archivos de publicación (scripts de release, `.iss`, `.desktop`, fastlane…), más manifiestos y documentos como `AGENTS.md` y `ATTRIBUTION.md`.
- Python 3.10: sin `tomllib`, los escáneres de Rust y Python leen `Cargo.toml` y `pyproject.toml` con un lector propio (listas, tablas en línea y secciones con punto), compartido en `scanners/base.py`.
- `check_ui_texts.py`: un mensaje de la app que trae sus propias comillas rectas se verifica completo, en vez de cortarse en varias citas.
- `NameError` (`INVENTORY_NAME`) en `check_docs.py`.
