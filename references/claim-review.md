# Revisión de afirmaciones contra el código

**Para quién:** el coordinador al cerrar un CREATE o un UPDATE grande, y quien hace un AUDIT.
**Objetivo:** confirmar que no quedan afirmaciones falsas antes de entregar. Los scripts no las ven. La revisión final es una confirmación, no el filtro principal: los errores se buscan antes de escribir (`hallazgos.md`), y si esta revisión encuentra muchos, el proceso falló antes (§ Meta).
**Cuándo:** siempre antes de entregar, después de `check_docs.py` y `check_ui_texts.py`. Es obligatoria en CREATE.

## Por qué no bastan los scripts

`check_docs.py` comprueba enlaces, anclas, comandos y la cobertura del inventario. `check_ui_texts.py` comprueba que cada texto citado exista en el código. Ninguno comprueba que lo que el documento **dice** sobre ese texto sea cierto.

Un manual puede citar el mensaje exacto "«*título*» archivado" y afirmar que sale al archivar desde dos lugares, cuando solo sale desde uno. Una guía puede decir "solo el manifiesto de debug pide INTERNET" cuando el de profile también lo pide. Los dos casos pasan todos los scripts con 0 errores.

En una prueba real, siete documentos con 0 errores y 0 advertencias tenían 10 afirmaciones falsas entre 180 revisadas. Todas se encontraron leyendo el código.

## Quién revisa

Lo ideal es un revisor **independiente** de quien redactó: un subagente nuevo que no vea el razonamiento del redactor y que lea el documento terminado y el código. Quien redactó tiende a releer lo que quiso decir y no lo que escribió.

- **Con subagentes:** si tienes la herramienta para lanzarlos, el revisor independiente es **obligatorio**, aunque tú mismo seas un subagente o el encargo sea un solo documento. Revisar tu propio documento no lo reemplaza. Un revisor por cada documento grande o por cada par de documentos chicos, todos en un mismo turno. No le pases tus conclusiones ni el razonamiento del redactor: solo el documento, su guía, el proyecto y la ruta de los hechos compartidos para comparar. Cada afirmación la comprueba en el código, aunque coincida con un hecho compartido.
- **Sin subagentes** (solo si no tienes la herramienta para lanzarlos): hazlo tú, documento por documento, abriendo el código de cada afirmación. No te fíes de lo que recuerdas de la redacción. El resumen final dice que la revisión no fue independiente y por qué.

## Qué revisar

Toma al menos **10 afirmaciones por documento**, o 15 en un manual de usuario, repartidas por todo el texto y no solo el principio. Parte de la **lista de afirmaciones de riesgo** que devolvió el redactor (`hallazgos.md` § 4): compruébala y agrega afirmaciones que no estén en ella, porque lo que el redactor no vio como riesgo es justo lo que falla. Prioriza las afirmaciones más propensas a error, porque son las que los redactores aciertan menos:

| Tipo | Ejemplo | Cómo se comprueba |
|---|---|---|
| **Absolutas y exclusivas**: "solo", "nunca", "siempre", "todos", "ninguno" | "Solo el manifiesto de debug pide INTERNET" | Busca con grep todos los casos, no solo el que viste. |
| **Listas y conteos cerrados** | "Cinco pruebas usan `X`", "nueve archivos montan la app" | Recuenta con grep. Si la lista salió de memoria, falla a menudo. |
| **Rangos de versión o de tamaño** | "La prueba arma bases desde la versión 12" | Busca el valor mínimo y el máximo reales. |
| **Negativas** | "Sin la biblioteca, la app no ofrece CBR" | Sigue el camino de error en el código: a menudo hay un plan B. |
| **Una acción con varias entradas** | Archivar desde el menú y desde la ficha | Abre cada punto de entrada. Suelen diferir en el aviso, el deshacer o la confirmación. |
| **Acciones destructivas** | "Quitar una carpeta borra el progreso y los marcadores" | Recorre las claves foráneas en cascada y los borrados explícitos. Enumera **todo** lo que se pierde. |
| **Variantes de un mismo texto** | Un diálogo de confirmación con o sin nombre de carpeta | Busca todas las claves o ramas que muestran ese mensaje. |
| **Umbrales** | "En ventana ancha se ve el contador" | Comprueba a qué umbral corresponde cada elemento: puede haber varios (720 px, 900 px). |
| **Dependencias entre capas o módulos** | "La biblioteca solo usa la capa de datos" | Revisa los imports del módulo completo. |
| **Botones que cambian de efecto según el objeto** | "**Eliminar** en la ficha archiva el libro" (pero si el libro no tiene carpeta, lo borra) | Busca las condiciones del manejador (`if`, `switch`, operador ternario) y describe cada rama: con carpeta o sin ella, uno o varios, propio o ajeno. |
| **Reglas de fusión al importar o sincronizar** | "La importación nunca sobrescribe hacia atrás" | Recorre el código campo por campo y anota cuáles solo avanzan (el más reciente gana), cuáles solo rellenan lo vacío, cuáles **pisan** lo local y cuáles se ponen en nulo. |
| **Elementos que dependen del tamaño de pantalla** | "En ventanas de 1000 px se ve **Esta semana**" | Además del umbral, busca las condiciones de datos que acompañan al elemento (si hay un libro empezado, si la lista está vacía). |
| **Válidas solo con una configuración** | "Al renombrar un cliente, sus reservas se actualizan" (solo con la implementación en memoria) | Abre cada implementación de la función (`scan_risks.py` § not-implemented) y cada valor de la variable que la cambia. |
| **Hechos que repiten varios documentos** | La ruta de la base, la versión del esquema, el comportamiento sin un componente opcional | Compara lo que dice cada documento (ver § Hechos compartidos). |

Además de la muestra, revisa toda sección "Supuestos", "Pendientes" o `TODO`: lo que el código responde no es un supuesto, y una recomendación no es un hecho (`evidence.md` § Cuando no se puede preguntar).

## Hechos compartidos

Cuando varios documentos repiten un mismo hecho, revisa que digan lo mismo:

1. Arma la lista de los hechos que aparecen en más de un documento: rutas de datos, versiones, límites, qué pasa sin un componente opcional, qué se pierde al borrar algo, qué plataformas se publican.
2. Compara lo que dice cada documento con el código.
3. **Al corregir un hecho, búscalo en todos los documentos**, no solo en el que lo reportó: `grep -rn "<palabra clave>" docs/`. Un hecho corregido en un solo lugar deja una contradicción nueva.

## Formato del encargo al revisor

```text
Revisa (solo lectura) <documento> del proyecto en <ruta absoluta>.
Guía del documento: <skill>/references/<guía>.md; lee también style.md y evidence.md.
Hechos compartidos, para comparar (no para darlos por ciertos):
python <skill>/scripts/scan_project.py --from <temp>/inventario.md --sections facts
No modifiques archivos, no ejecutes builds, pruebas ni servicios, no abras archivos sensibles: <lista>.

1. Compara las secciones del documento con las de su guía.
2. Contrasta al menos <10|15> afirmaciones con el código, priorizando los tipos de
   <skill>/references/claim-review.md § Qué revisar. Para cada una: línea del documento, OK o FALSA,
   archivo:línea del código.
3. Revisa las secciones de supuestos y pendientes: qué responde el código, qué es una recomendación
   y qué falta de verdad.
Responde con una tabla | Hallazgo | Severidad | Doc:línea | Código archivo:línea | Corrección | y la lista
de afirmaciones revisadas.
```

Severidades, iguales que en AUDIT: **Alta** si la afirmación es falsa o el procedimiento no funciona, **Media** si falta algo que la guía exige o la información está incompleta, **Baja** si es de estilo.

## Meta

Si la revisión encuentra **más de ~5 %** de afirmaciones falsas en un documento, el error no es solo de ese documento: falló una etapa anterior. Antes de corregir, identifica cuál y dilo en el resumen final:

| Si los errores son… | Falló | Qué hacer en la próxima ejecución |
|---|---|---|
| citas de línea fuera del archivo | el redactor no corrió `check_docs.py --files` | exigirlo en el encargo |
| comportamientos de una sola configuración | la pasada de hallazgos | revisar `not-implemented` y `env-defaults` de `scan_risks.py` |
| el mismo hecho mal en varios documentos | la verificación de hechos compartidos | hacerla revisar antes de repartir |
| absolutas y conteos | comprobar al escribir | pedir la lista de afirmaciones de riesgo |
| filas o IDs que ya cambiaron | el orden de las etapas | esperar a que lo que alimenta al documento esté corregido |

`cost_report.py` mide cuánto costó la corrección; la meta es que quede bajo ~5 % de los tokens.

## Después de la revisión

- **Comprueba cada hallazgo antes de corregir.** El revisor también se equivoca: puede contar mal, leer una rama que no corresponde o confundir una llamada interna con una prueba. Abre el código que cita y confirma la diferencia. Un hallazgo que no se confirma no se aplica; si muestra que el texto se presta a confusión, aclara el texto.
- **Quién corrige:** el redactor del documento, reanudado con un mensaje que lleva la ruta de la lista de hallazgos (no los hallazgos copiados): ya tiene el contexto. Un agente nuevo vuelve a leer todo.
- **En CREATE y UPDATE:** corrige cada afirmación falsa, y en cada corrección busca el mismo hecho en los demás documentos. Si la diferencia entre el documento y el código es un **bug del código**, no la conviertas en supuesto: documenta lo que hace hoy la aplicación, marca el punto *En revisión* y repórtalo en el resumen final.
- **En AUDIT:** informa los hallazgos; no corrijas nada.
- **En el resumen final,** da la cifra: "N afirmaciones revisadas, M falsas, todas corregidas", quién revisó (revisor independiente o tú, y por qué) y cuántos hallazgos del revisor no se confirmaron.
- **Si un revisor se corta** (límite de uso, error de la API), reanúdalo con un mensaje en vez de lanzar uno nuevo: conserva lo que ya revisó. Un resultado de 0 errores en los scripts no reemplaza esta cifra.
