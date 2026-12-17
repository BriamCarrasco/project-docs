# README

**Para quién:** quien llega al repositorio por primera vez (desarrollador nuevo, revisor, el propio autor en un año).
**Objetivo:** en dos minutos saber qué es, levantarlo en local y saber dónde está el resto de la documentación.

El README es la puerta de entrada, no el manual completo: lo largo va en `docs/` y el README enlaza.

## Estructura

Adapta las secciones al proyecto; omite las que no apliquen en vez de dejarlas vacías.

```markdown
# <Nombre del proyecto>

<Una o dos frases: qué hace y para quién. Contexto de negocio si ayuda (de qué empresa/área, qué reemplaza).>

## Funcionalidades
- <Concretas, en lenguaje de negocio>

## Stack
<Lenguaje, framework, base de datos, servicios externos, con versiones si el manifiesto las fija.>

## Requisitos
<Runtime y versión (engines, .nvmrc, python_requires), herramientas, servicios (BD, Redis…) y accesos necesarios.>

## Puesta en marcha
<Comandos exactos y copiables: clonar, instalar, configurar `.env` desde el ejemplo, preparar la BD, levantar.>

## Variables de entorno
<Tabla Variable | Descripción | Obligatoria | Por defecto. Si son muchas, solo las mínimas para desarrollo y enlace a la guía de despliegue (§4).>

## Scripts
<Tabla Comando | Qué hace, desde el manifiesto / Makefile.>

## Estructura del proyecto
<Árbol resumido (2–3 niveles) con una línea por carpeta importante.>

## Pruebas y calidad
<Tests, lint, typecheck, cobertura, análisis (SonarQube…).>

## Documentación
<Un enlace a la portada (docs/README.md) y, como acceso rápido, a los dos o tres documentos más usados:>
- [Manual de usuario](docs/10-usuario/MANUAL-DE-USUARIO.md)
- [Guía de desarrollo](docs/05-desarrollo/GUIA-DE-DESARROLLO.md)
- [Cambios por versión](CHANGELOG.md)

## Licencia
<Solo si hay LICENSE o campo license.>
```

## Notas

- Verifica cada variable con una búsqueda en el código (`scan_project.py` las lista con su ubicación). Nunca copies valores de un `.env`; usa los de `.env.example` o placeholders.
- Verifica cada comando contra el manifiesto; `check_docs.py` marca los `npm run`/`make` que no existen.
- En monorepos, el README raíz describe el conjunto (qué paquete hace qué) y cada paquete puede tener un README corto.
- Si el proyecto tiene `docs/README.md` (portada de la documentación), el README raíz enlaza a esa portada.
