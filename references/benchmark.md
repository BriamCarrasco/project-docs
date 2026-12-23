# Benchmark del consumo de la skill

**Para quién:** quien mantiene la skill y quiere saber si un cambio de flujo bajó el consumo sin bajar la calidad. No se usa al documentar un proyecto.
**Objetivo:** comparar dos versiones de la skill con el mismo encargo y declarar un ahorro solo cuando hay datos.

## Línea base histórica

Medida con `cost_report.py` sobre una sesión real de documentación de una app móvil, sin contar los mensajes que la sesión copió de su sesión de origen:

| Indicador | Valor |
|---|---:|
| Entrada nueva (entrada + creación de caché) | 5,61 M |
| Lectura de caché | 177,2 M |
| Salida | 1,04 M |
| Llamadas al modelo / a herramientas | 1 196 / 1 339 |
| Agentes / sesión principal | 26 / 268 llamadas, 32 % de la lectura de caché |
| Contexto por llamada | mediana 135 k, p95 298 k |
| Consultas de una sola búsqueda o lectura | más de 1 000 llamadas (`grep`, `sed -n`, `Read`) |

**Limitaciones:** la sesión mezcla dos pasadas de documentación sobre el mismo proyecto (algunos documentos se escribieron dos veces) y la atribución por fase es heurística (las descripciones de los agentes no llevaban etiqueta). Sirve para ubicar los acumuladores, no como línea base por documento. Otra ejecución distinta, de 12 documentos, no se mezcla con esta.

## Metas de diseño

Son objetivos, **no ahorros medidos**. Se comparan contra la versión anterior fijada por commit (`9df00be`, versión 2.2.0), no contra una estimación.

| Indicador | Meta de reducción |
|---|---:|
| Entrada nueva acumulada (incluida la creación de caché) | 60 % |
| Lectura acumulada de caché | 70 % |
| Salida, con el mismo alcance y cobertura | 50 % |
| Llamadas al modelo y a herramientas | 60 % |
| Consumo por documento final comparable | 60 % |

Calidad: no inferior a la referencia, evaluada aparte (§ Calidad). Se apunta a menos del 5 % de afirmaciones falsas en una muestra independiente comparable; ese porcentaje no es la precisión de todo el documento.

## Protocolo

1. **Sin tokens:** las pruebas de `tests/` cubren la instrumentación, la invalidación de evidencias, los paquetes, la reanudación, los presupuestos, la muestra y la seguridad. Corren sin el modelo.
2. **Dos encargos:** A, un manual de usuario; B, un encargo chico de tres documentos (modelo de datos, guía de desarrollo y README).
3. **Mismas condiciones en las dos versiones:** el mismo commit del proyecto (una copia limpia por corrida), el mismo modelo y esfuerzo, el mismo alcance, el modo sin preguntas, el mismo nivel de revisión y una sesión nueva por corrida (caché frío). Alterna el orden de las versiones si repites.
4. **Medir el total:** la sesión con todos sus agentes, revisión, coordinación y corrección.
5. **Repetir** si el presupuesto lo permite, y anotar la variación entre corridas. Una sola corrida por versión da una indicación, no una conclusión.
6. **Declarar ahorro solo con datos,** y no aceptar una regresión de consumo porque mejoró otra métrica.

### Comandos

Cada corrida necesita autorización: consume tokens y cambia la versión de la skill instalada.

```bash
# Versión de referencia, en una carpeta aparte (no toca la instalada)
git -C ~/.claude/skills/project-docs worktree add <tmp>/pd-ref 9df00be

# Copia limpia del proyecto en el commit fijado
git clone <proyecto> <tmp>/proyecto-a && git -C <tmp>/proyecto-a checkout <commit>

# Corrida no interactiva con límite duro (en la copia del proyecto, con la versión a medir instalada)
cd <tmp>/proyecto-a
claude -p "Documenta el manual de usuario de este proyecto con la skill project-docs. No me hagas preguntas." \
  --max-budget-usd <tope> --output-format json > <tmp>/corrida-a.json

# Medición y comparación
python <skill>/scripts/cost_report.py ~/.claude/projects/<carpeta>/<id-de-sesión>.jsonl --deliverables 1 --json <tmp>/a-nueva.json
python <skill>/scripts/cost_report.py --compare <tmp>/a-ref.json <tmp>/a-nueva.json
```

Para medir la versión de referencia, la skill instalada tiene que ser la de `<tmp>/pd-ref` durante esa corrida (por ejemplo, renombrando temporalmente la carpeta instalada). Ese cambio se acuerda antes con quien usa la skill.

## Calidad

Se evalúa por separado y con el mismo procedimiento en las dos versiones:

| Dimensión | Cómo |
|---|---|
| Afirmaciones falsas | Un revisor independiente, con la misma muestra en las dos versiones: `evidence.py sample <doc> --n 20 --seed bench`, más las afirmaciones de riesgo. Falsas / revisadas. |
| Cobertura | Inventarios de cobertura (`check_docs.py`: `inventory-*`), secciones de la guía presentes. |
| Completitud y trazabilidad | Secciones exigidas por la guía; citas `archivo:línea` resueltas; hechos con ID. |
| Comandos correctos | `check_docs.py` (comandos `npm run`/`make` que no existen) y revisión de los demás. |
| Contradicciones | Hechos repetidos entre documentos que dicen distinto (encargo B). |

Un ahorro con calidad inferior no se acepta.
