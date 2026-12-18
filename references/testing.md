# Plan e informe de pruebas

**Para quién:** quien desarrolla y mantiene el sistema, quien lo recibe (el cliente, TI) y quien lo audita.
**Objetivo:**
- El **plan** dice qué se prueba, cómo, con qué herramientas y con qué criterio se da una versión por buena.
- El **informe** dice qué pasó cuando se ejecutaron las pruebas de una versión concreta, con resultados reales.

**Archivos:**
- `docs/08-pruebas/PLAN-DE-PRUEBAS.md`: uno, y se actualiza.
- `docs/08-pruebas/informes/AAAA-MM-DD-<versión>.md`: uno por ejecución. Los informes anteriores no se editan: son el historial.

## De dónde sale cada dato

| Necesitas | Búscalo en |
|---|---|
| Niveles y herramientas | configuración de Vitest, Jest, pytest, Playwright o Cypress; dependencias de prueba; `scan_project.py` § Tests |
| Qué cubre cada archivo de prueba | los `describe` y `it` o `test` de cada archivo; sus imports dicen qué módulo prueban |
| Cobertura mínima | `vitest.config`, `jest.config` (`coverageThreshold`), `.coveragerc`, `sonar-project.properties`, scripts de cobertura |
| Cuándo corren | scripts `test` y `cobertura`, hooks de git, workflows de CI |
| Pruebas manuales | `docs/convenciones.md`, plantilla de PR, notas de despliegue, lo que el desarrollador cuente |
| Entornos y datos de prueba | fuentes en memoria, fixtures, seeds, bases de prueba, sistemas externos simulados |
| Trazabilidad | requisitos del SRS y archivos de prueba (busca el servicio, la ruta o el mensaje en los tests) |

### Plan e informe tienen distinta evidencia

Ver `evidence.md`:
- **El plan es *Observado*:** lista las pruebas que existen, lo que dicen verificar sus `describe` e `it`, la cobertura mínima configurada y los workflows que las corren. Que una prueba exista no dice que pase; que el CI tenga un paso `npm test` no dice que esté en verde.
- **El informe es *Verificado*:** solo con números de una ejecución real, con fecha, commit y comando.
- **Los criterios de aceptación y las pruebas manuales** son *Confirmado* si el desarrollador los dio. Las pruebas que recomiendas y no existen son *Propuesto*: van en una sección aparte del plan, nunca en el inventario del §4.
- **En la trazabilidad del plan,** "cubierto por `horas.test.ts`" significa que existe una prueba, no que pase.

## Plan de pruebas: estructura

```markdown
# Plan de pruebas — <Producto>

**Versión documentada:** `<versión>`

## Índice

## 1. Alcance
<Qué se prueba y qué no (por ejemplo, el sistema externo real se prueba a mano antes de desplegar).>

## 2. Estrategia
<Tabla Nivel | Qué verifica | Herramienta | Dónde están (carpeta y patrón de nombre) | Cuándo corre. Niveles: unitarias,
integración (servicios, rutas), interfaz (componentes), extremo a extremo, arquitectura, seguridad, manuales.>

## 3. Entornos y datos de prueba
<Con qué datos corre cada nivel, qué se simula (sistema externo, navegador, reloj) y cómo.>

## 4. Inventario de pruebas
<Tabla Archivo | Nivel | Qué verifica (en una línea) | Requisitos que cubre. Una fila por archivo de prueba.>

## 5. Pruebas manuales
<Lo que no se automatiza, como casos numerados: ID | Caso | Pasos | Resultado esperado | Cuándo se ejecuta.>

## 6. Criterios de aceptación de una versión
<Lo que tiene que cumplirse para publicar: todas las pruebas pasan, cobertura mínima, análisis estático sin problemas
nuevos, pruebas manuales hechas.>

## 7. Cobertura
<Mínimo exigido, cómo se mide, qué queda fuera de la medición y por qué.>

## 8. Trazabilidad
<Tabla Requisito | Pruebas. Los requisitos sin prueba se listan aparte: son el trabajo pendiente de calidad.>

## 9. Cómo ejecutar las pruebas
<Comandos exactos para cada nivel y para la cobertura; cómo ver el informe.>
```

## Informe de pruebas: estructura

```markdown
# Informe de pruebas — <Producto> <versión>

**Fecha:** <AAAA-MM-DD HH:MM> · **Commit:** `<hash corto>` · **Ejecutado por:** <quién o "Claude, a pedido de …">
**Entorno:** <sistema operativo, versión de Node o Python, base de datos>

## Resumen
<Tabla Nivel | Total | Pasan | Fallan | Omitidas | Duración. Cobertura obtenida contra el mínimo. Veredicto: cumple o no
cumple los criterios del plan.>

## Fallas
<Por cada prueba que falla: archivo, nombre de la prueba, mensaje de error (recortado) y causa probable. Si no hay, dilo.>

## Pruebas omitidas
<Cuáles y por qué.>

## Pruebas manuales
<Tabla ID | Resultado | Observaciones, solo si se hicieron. Las que no se hicieron se dicen.>

## Observaciones
<Pruebas lentas, inestables (pasan o fallan sin cambios) y advertencias relevantes.>

## Salida de la ejecución
<Los comandos que se corrieron. Si la salida es larga, el resumen final del ejecutor de pruebas.>
```

## Reglas del informe

- **El informe solo contiene resultados de una ejecución real.** Nunca escribas números que no salieron de una corrida. Si no se pudo ejecutar, no hay informe: dilo en el resumen final y explica cómo generarlo.
- **Pide permiso antes de ejecutar** si las pruebas levantan servicios (base de datos, contenedores), tardan más de unos minutos o tocan sistemas externos. Si son unitarias y locales, ejecútalas y dilo.
- **Si tú no puedes ejecutarlas,** ofrece al desarrollador el comando para que lo corra y te pegue la salida. Con esa salida escribes el informe, y lo dices en "Ejecutado por".
- **Las fallas no se arreglan:** se informan. El encargo es documentar.
- **Las pruebas manuales que no se hicieron se dicen,** no se dan por buenas.

## Verificación

- El inventario del §4 del plan tiene una fila por cada archivo de prueba del proyecto. Cuéntalos (`scan_project.py` da el total) y compara.
- Cada comando del plan existe.
- Los números del informe coinciden con la salida de la ejecución.
- Corre `check_docs.py`.

## Qué preguntarle al desarrollador

- Qué se prueba a mano antes de desplegar, y quién lo hace.
- Si hay un entorno de pruebas con datos reales o de prueba del sistema externo.
- Si las pruebas que fallan o se omiten son conocidas.
