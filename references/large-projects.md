# Proyectos grandes y encargos de varios documentos

Un manual de usuario completo o un diccionario de datos reconstruido desde 40 migraciones puede pasar de mil líneas. Escribir varios de esos documentos en un solo contexto lo satura y baja la calidad de los últimos. Cuando hay herramienta para lanzar subagentes (Agent/Task), reparte el trabajo.

## Cuándo repartir

- Se piden 3 o más documentos grandes (cualquiera de la estructura de `style.md`), o
- el proyecto tiene más de ~150 archivos de código, o más de ~20 migraciones, o más de ~15 pantallas, o
- hay que agregar comentarios en muchos archivos.

En otro caso, hazlo tú directamente: lanzar subagentes tiene un costo fijo.

## Cómo repartir

Tú eres el **coordinador**: decides el alcance, corres el inventario, lanzas los redactores, verificas y reportas.

1. Corre `scan_project.py` y guarda el inventario en un archivo temporal (fuera del repo):
   `python <skill>/scripts/scan_project.py <proyecto> > <temp>/inventario.md`
2. Decide los archivos de salida y los nombres de módulo/rol/estado que todos deben usar igual (por ejemplo, del menú de la app). Escríbelos en el mismo inventario bajo "## Acuerdos para redactores".
3. Lanza **en paralelo, en un solo turno** (respetando las dos tandas del punto 4), un subagente `general-purpose` por documento, con este formato:

```
Redacta <documento> del proyecto en <ruta absoluta del proyecto>.

Primero lee:
- <skill>/references/style.md
- <skill>/references/<guía del documento>.md
- <temp>/inventario.md (inventario y acuerdos de nombres)

Archivo de salida: <ruta absoluta>/docs/<NN-tema>/<ARCHIVO>.md
Idioma: español (sin traducción, salvo que el usuario la haya pedido: en ese caso, al terminar escribe <ARCHIVO>.en.md con la misma estructura).
Documentación existente que debes actualizar en vez de reemplazar: <rutas o "ninguna">.
Alcance: <módulos/pantallas/tablas que cubre, si se dividió un documento grande>.
No leas ni cites: <archivos sensibles del inventario>.
No modifiques nada fuera de los archivos de salida.
No dejes TODO ni "Pendiente de confirmar": lo que el código no responde, anótalo como pregunta.
Al terminar, responde solo: archivos escritos, secciones omitidas y por qué, y las preguntas para el desarrollador
(cada una con qué encontraste, en qué archivo, y la respuesta que sugiere el código).
```

4. **Orden y dependencias.** Algunos documentos se alimentan de otros: la especificación de requisitos usa el inventario del manual de usuario y los archivos de prueba; el plan de pruebas usa los requisitos; la matriz de permisos y la referencia de API deben decir lo mismo sobre cada rol. Lanza primero, en paralelo, los que no dependen de nadie (manual de usuario con su inventario, arquitectura, modelo de datos, API, matriz de permisos, guías de desarrollo y despliegue, operación, respaldos). Lanza en una segunda tanda la especificación de requisitos y el plan de pruebas, pasándoles las rutas de lo ya escrito.
5. Para comentarios en el código, reparte por carpetas **sin solaparse** (dos agentes nunca editan el mismo archivo).
6. Un manual de usuario muy grande se puede partir por módulos. Primero arma **tú** el inventario completo (`docs/10-usuario/.inventario-manual.md`, ver `user-manual.md` Paso 1), o encárgaselo a un solo agente. Después asigna a cada redactor sus módulos y sus elementos del inventario: un agente escribe los módulos 4.1–4.4 en un archivo temporal, otro los 4.5–4.8. Cada uno devuelve qué elementos cubrió y en qué sección. Al final tú unes las partes, renumeras, armas el índice, la referencia de errores (sección 7) y el glosario, marcas el inventario y corres `check_docs.py` hasta que la cobertura esté completa.
7. Cuando terminen, junta las preguntas de todos los redactores, quita las repetidas y hazlas al desarrollador en una tanda (`SKILL.md`, paso 5). Después integra las respuestas en los documentos.
8. Corre `check_docs.py` (y `check_ui_texts.py` si hay manual de usuario), corrige lo que falle y revisa la coherencia entre documentos (mismos nombres de roles, módulos y estados; enlaces cruzados entre documentos hermanos).
