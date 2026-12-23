# Revisión de afirmaciones contra el código

**Para quién:** el coordinador al cerrar un CREATE o un UPDATE grande, y quien hace un AUDIT.
**Objetivo:** confirmar que no quedan afirmaciones falsas antes de entregar, revisando con un lector independiente lo que tiene riesgo y una muestra de lo demás, no el documento entero dos veces. La revisión final es una confirmación, no el filtro principal: los errores se buscan antes de escribir (`hallazgos.md`), y si esta revisión encuentra muchos, el proceso falló antes (§ Meta).
**Cuándo:** siempre antes de entregar, después de `check_docs.py` y `check_ui_texts.py`. Es obligatoria en CREATE.

## Por qué no bastan los scripts

`check_docs.py` comprueba enlaces, anclas, comandos y la cobertura del inventario. `check_ui_texts.py` comprueba que cada texto citado exista en el código. Ninguno comprueba que lo que el documento **dice** sobre ese texto sea cierto.

Un manual puede citar el mensaje exacto "«*título*» archivado" y afirmar que sale al archivar desde dos lugares, cuando solo sale desde uno. Una guía puede decir "solo el manifiesto de debug pide INTERNET" cuando el de profile también lo pide. Los dos casos pasan todos los scripts con 0 errores.

En una prueba real, siete documentos con 0 errores y 0 advertencias tenían 10 afirmaciones falsas entre 180 revisadas. Todas se encontraron leyendo el código.

## Qué comprueba un script y qué un revisor

Antes de pasar nada a un revisor, los scripts comprueban lo que se puede comprobar sin interpretar: citas `archivo:línea`, enlaces y anclas, comandos `npm run`/`make`, inventarios de cobertura (`check_docs.py`), textos de la interfaz (`check_ui_texts.py`), hechos con su fuente cambiada (`evidence.py check`) y conteos que salen del inventario. El revisor no repite esas comprobaciones: se ocupa del **significado**.

## Quién revisa

Las afirmaciones de riesgo las revisa un lector **independiente** de quien redactó: un subagente que no vea el razonamiento del redactor y que lea el código por su cuenta. Quien redactó tiende a releer lo que quiso decir y no lo que escribió.

- **Con subagentes:** si tienes la herramienta para lanzarlos, el revisor independiente es **obligatorio** para las afirmaciones de riesgo, aunque tú mismo seas un subagente o el encargo sea un solo documento. Un revisor por **grupo de documentos** que comparten evidencia (o uno solo, si son pocos), todos en un mismo turno. Recibe las afirmaciones identificadas, sus referencias y el acceso al código; no tus conclusiones.
- **Sin subagentes** (solo si no tienes la herramienta): hazlo tú, abriendo el código de cada afirmación. El resumen final dice que la revisión no fue independiente y por qué.

## Qué revisar

1. **Todas las afirmaciones de riesgo** del redactor (`hallazgos.md` § 4) y de los hechos `risk: true` que el documento usa: acciones destructivas, permisos, seguridad, persistencia, configuraciones, excepciones y los demás tipos de la tabla. Un hecho del almacén que ya está `model-verified` y no cambió (`evidence.py check`) no se audita de nuevo: se comprueba solo que el documento lo diga igual que el registro y en el mismo contexto.
2. **Una muestra reproducible** de las demás líneas, para encontrar lo que el redactor no vio como riesgo: `evidence.py sample <documento> --n 5 --seed <id de la ejecución> --exclude <líneas de la lista de riesgo>` (8 en un manual de usuario). La misma semilla da la misma muestra: otra persona puede repetirla.
3. Toda sección "Supuestos", "Pendientes" o `TODO` (abajo).

Con menos de 10 afirmaciones de riesgo en un documento grande, sospecha de la lista: amplía la muestra a 10. Prioriza los tipos más propensos a error, que son los que los redactores aciertan menos:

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

Además, revisa toda sección "Supuestos", "Pendientes" o `TODO`: lo que el código responde no es un supuesto, y una recomendación no es un hecho (`evidence.md` § Cuando no se puede preguntar).

## Hechos compartidos

Cuando varios documentos repiten un mismo hecho, revisa que digan lo mismo:

1. Agrupa los hechos que aparecen en más de un documento (rutas de datos, versiones, límites, qué pasa sin un componente opcional, qué se pierde al borrar algo, qué plataformas se publican). Con almacén, son los registros con varios `consumers` o cuyo ID aparece en varios documentos.
2. Comprueba el hecho **una vez** en el código y, en cada documento, solo que lo diga igual y en el contexto correcto (la misma condición, la misma plataforma). No repitas la auditoría completa del hecho por cada documento.
3. **Al corregir un hecho, búscalo en todos los documentos**, no solo en el que lo reportó: `grep -rn "<ID o palabra clave>" docs/`. Un hecho corregido en un solo lugar deja una contradicción nueva.

## Formato del encargo al revisor

```text
[pd:review:<doc>] Revisa (solo lectura) las afirmaciones de <documentos> del proyecto en <ruta absoluta>.
Afirmaciones de riesgo de cada redactor: <run>/tasks/<id>.json (campo de afirmaciones de riesgo).
Hechos que usan, para comparar (no para darlos por ciertos):
  python <skill>/scripts/evidence.py pack <run>/evidence.jsonl --root <proyecto> --doc <doc>
Muestra adicional: python <skill>/scripts/evidence.py sample <documento> --n <5|8> --seed <run> --exclude <líneas>
Para abrir el código, en tandas: python <skill>/scripts/evidence.py snippets --root <proyecto> <ruta:a-b> ...
Abre solo los rangos que citan las afirmaciones y lo necesario para buscar variantes (evidence.py outline para
ubicarlas); no abras archivos completos con cat ni varios por llamada.
Lee del documento solo las líneas de cada afirmación y su párrafo, no el documento entero.
No modifiques archivos, no ejecutes builds, pruebas ni servicios, no abras archivos sensibles.

1. Cada afirmación de riesgo y de la muestra: OK o FALSA, con archivo:línea del código. Compruébala en el código
   aunque coincida con un hecho del almacén. Busca las variantes (otras implementaciones, otras entradas).
2. Las secciones de supuestos y pendientes: qué responde el código, qué es una recomendación y qué falta.
3. Aparte de las afirmaciones: lo que al leer el código parezca un error del código (no del documento), con
   qué hace hoy, archivo:línea, por qué parece un error y su efecto. No lo cuentes como afirmación falsa.
Escribe <run>/tasks/rev-<doc>.json con | Hallazgo | Severidad | Doc:línea | Código archivo:línea | Corrección |,
la lista de afirmaciones revisadas y problemas_del_codigo. Responde solo la ruta y una línea: N revisadas,
M falsas, K problemas del código.
```

Severidades, iguales que en AUDIT: **Alta** si la afirmación es falsa o el procedimiento no funciona, **Media** si falta algo que la guía exige o la información está incompleta, **Baja** si es de estilo.

## Meta

Si la revisión encuentra **más de ~5 %** de afirmaciones falsas en un documento, el error no es solo de ese documento: falló una etapa anterior. Antes de corregir, identifica cuál y dilo en el resumen final:

| Si los errores son… | Falló | Qué hacer en la próxima ejecución |
|---|---|---|
| citas de línea fuera del archivo | el redactor no corrió `check_docs.py --files` | exigirlo en el encargo |
| comportamientos de una sola configuración | la pasada de hallazgos | revisar `not-implemented` y `env-defaults` de `scan_risks.py` |
| el mismo hecho mal en varios documentos | el hecho no estaba en el almacén, o no tenía `risk` | registrarlo con su condición y marcarlo `risk` para que se revise antes de repartir |
| afirmaciones fuera de la lista de riesgo (las encontró la muestra) | la lista de riesgo del redactor | ampliar la muestra en ese tipo de documento y nombrar el tipo en el encargo |
| absolutas y conteos | comprobar al escribir | pedir la lista de afirmaciones de riesgo |
| filas o IDs que ya cambiaron | el orden de las etapas | esperar a que lo que alimenta al documento esté corregido |

`cost_report.py` mide el consumo por documento y la proporción de corrección (métrica secundaria).

## Después de la revisión

- **Comprueba cada hallazgo antes de corregir.** El revisor también se equivoca: puede contar mal, leer una rama que no corresponde o confundir una llamada interna con una prueba. Abre el código que cita y confirma la diferencia. Un hallazgo que no se confirma no se aplica; si muestra que el texto se presta a confusión, aclara el texto.
- **Quién corrige:** el redactor del documento, reanudado con un mensaje que lleva la ruta de la lista de hallazgos (no los hallazgos copiados): ya tiene el contexto. Un agente nuevo vuelve a leer todo.
- **Parches localizados:** se corrige la línea o el párrafo afectado con `Edit`; no se regenera el documento ni se reescriben secciones que siguen siendo ciertas. Después, `check_docs.py --files` sobre lo tocado.
- **En CREATE y UPDATE:** corrige cada afirmación falsa. Si la corrección cambia un hecho del almacén, corrígelo ahí (`add --replace`) y llévalo a todos sus consumidores: el campo `consumers` y `grep -rn "<ID>" docs/` dicen dónde está. Si la diferencia entre el documento y el código es un **bug del código**, no la conviertas en supuesto: documenta lo que hace hoy la aplicación, marca el punto *En revisión* y repórtalo en el resumen final.
- **En AUDIT:** informa los hallazgos; no corrijas nada.
- **En el resumen final,** da la cifra: "N afirmaciones revisadas, M falsas, todas corregidas", quién revisó (revisor independiente o tú, y por qué) y cuántos hallazgos del revisor no se confirmaron.
- **No se repite una revisión completa:** un documento ya revisado solo se vuelve a revisar en las líneas que cambiaron.
- **Si un revisor se corta** (límite de uso, error de la API), reanúdalo con un mensaje en vez de lanzar uno nuevo: conserva lo que ya revisó. Un resultado de 0 errores en los scripts no reemplaza esta cifra.
