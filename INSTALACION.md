# Guía de instalación — project-docs

**Versión documentada:** [`0.1.0`](https://github.com/BriamCarrasco/project-docs/releases/tag/v0.1.0)

Cómo instalar, comprobar, actualizar y desinstalar la skill `project-docs` en Claude Code. Es para quien la va a usar en sus proyectos. Qué hace la skill y cómo pedirle cosas está en el [README](README.md); las opciones de cada script, en [`references/scripts.md`](references/scripts.md).

## 1. Requisitos

| Necesitas | Para qué | Notas |
|---|---|---|
| Claude Code | Cargar y usar la skill | En la terminal, la app de escritorio o un IDE. |
| Python 3.10 o superior | Correr los scripts de la skill (`scripts/`) | Solo la biblioteca estándar: no hay que instalar paquetes. La CI prueba 3.10 y 3.13. |
| Git (opcional) | Instalar y actualizar con `git`; `check_drift.py`, que compara la documentación con el commit en que se verificó | Sin Git, `check_drift.py` compara huellas de los archivos fuente en vez de commits (hasta 2 000 archivos por documento). |

**Sistemas:** la CI prueba Windows y Linux (Ubuntu). macOS no se prueba en la CI.

**El comando de Python:** las guías de la skill usan `python`. Si en tu sistema solo existe `python3` (común en Linux y macOS), escribe `python3` en los comandos de esta guía. Para comprobar cuál tienes:

```bash
python --version      # o: python3 --version
```

## 2. Elegir dónde instalarla

Claude Code carga las skills desde dos lugares. La carpeta de la skill debe llamarse `project-docs` y tener `SKILL.md` en su raíz.

| Alcance | Carpeta | Úsalo cuando |
|---|---|---|
| Global (tu usuario) | `~/.claude/skills/project-docs/` (Windows: `%USERPROFILE%\.claude\skills\project-docs\`) | quieres la skill en todos tus proyectos |
| Por proyecto | `.claude/skills/project-docs/` dentro del repositorio | quieres versionarla con un proyecto y compartirla con su equipo |

En los pasos siguientes se usa la carpeta global. Para instalarla por proyecto, cambia la ruta por `<tu-proyecto>/.claude/skills/project-docs`.

## 3. Instalar

### 3.1. Con Git (recomendado)

Así se actualiza con un solo comando ([§5](#5-actualizar)).

Linux o macOS:

```bash
git clone https://github.com/BriamCarrasco/project-docs.git ~/.claude/skills/project-docs
```

Windows (PowerShell):

```powershell
git clone https://github.com/BriamCarrasco/project-docs.git "$env:USERPROFILE\.claude\skills\project-docs"
```

Para una versión concreta, agrega `--branch v0.1.0` al comando.

> Si la instalas por proyecto con `git clone`, queda un repositorio dentro de otro, y el repositorio del proyecto no guarda sus archivos. Para versionarla con el proyecto, usa el zip ([§3.2](#32-desde-el-zip-de-una-versión)).

### 3.2. Desde el zip de una versión

1. Abre la [última versión](https://github.com/BriamCarrasco/project-docs/releases/latest) y descarga **Source code (zip)**. El archivo se llama `project-docs-<versión>.zip`, por ejemplo `project-docs-0.1.0.zip`.
2. El zip trae todo dentro de una carpeta `project-docs-<versión>/`. Descomprímelo en la carpeta de skills y cambia el nombre de esa carpeta a `project-docs`.

Linux o macOS (con el zip en la carpeta actual):

```bash
mkdir -p ~/.claude/skills
unzip project-docs-0.1.0.zip -d ~/.claude/skills
mv ~/.claude/skills/project-docs-0.1.0 ~/.claude/skills/project-docs
```

Windows (PowerShell):

```powershell
$skills = "$env:USERPROFILE\.claude\skills"
New-Item -ItemType Directory -Force $skills | Out-Null
Expand-Archive .\project-docs-0.1.0.zip -DestinationPath $skills
Rename-Item "$skills\project-docs-0.1.0" project-docs
```

El zip también trae `tests/` y `.github/`. La skill no los usa al trabajar, pero sirven para comprobar la instalación ([§4](#4-comprobar-la-instalación)); puedes borrarlos si no los quieres. No borres `CHANGELOG.md`: la skill lee de ahí su versión. Si ya existe una carpeta `project-docs`, `mv` y `Rename-Item` fallan: bórrala antes ([§5](#5-actualizar)).

## 4. Comprobar la instalación

1. **Abre una sesión nueva de Claude Code.** Las skills se cargan al iniciar la sesión.
2. **Escribe `/project-docs`** o pregunta qué skills tiene disponibles: debe aparecer `project-docs`. No hace falta nombrarla para usarla: basta pedir, por ejemplo, «documenta el proyecto».
3. **Prueba los scripts** (opcional):

   ```bash
   cd ~/.claude/skills/project-docs
   python -m unittest discover -s tests
   ```

   Debe terminar en `OK`.

## 5. Actualizar

**Con Git:**

```bash
git -C ~/.claude/skills/project-docs pull
```

**Con el zip:** borra la carpeta `project-docs` e instala la versión nueva como en [§3.2](#32-desde-el-zip-de-una-versión). La carpeta de la skill no guarda datos tuyos: los inventarios, las evidencias y los informes de cada ejecución quedan fuera de ella, y la documentación queda en tus proyectos.

Abre una sesión nueva de Claude Code para que cargue la versión actualizada. Qué cambió en cada versión: [CHANGELOG](CHANGELOG.md).

## 6. Desinstalar

Borra la carpeta de la skill.

```bash
rm -rf ~/.claude/skills/project-docs
```

```powershell
Remove-Item -Recurse -Force "$env:USERPROFILE\.claude\skills\project-docs"
```

La documentación que la skill escribió en tus proyectos (la carpeta `docs/`, el `README.md` y el manifiesto de la documentación) no se borra: es parte de cada proyecto.

## 7. Problemas frecuentes

| Problema | Causa probable | Qué hacer |
|---|---|---|
| La skill no aparece en Claude Code | La sesión se abrió antes de instalarla, o la carpeta tiene otro nombre o un nivel de más (`project-docs/project-docs-0.1.0/SKILL.md`) | Comprueba que exista `~/.claude/skills/project-docs/SKILL.md` y abre una sesión nueva. |
| `python: command not found` o el comando abre la tienda de Windows | Python no está instalado, o el comando se llama `python3` | Instala Python 3.10 o superior, o usa `python3` ([§1](#1-requisitos)). |
| Un script falla o da resultados raros | Puede ser un Python anterior a 3.10: no está soportado ni se prueba, y puede fallar o equivocarse | Comprueba con `python --version` y, si es anterior, actualiza Python. |
| `check_drift.py` deja documentos como `no-verificable` | El documento se verificó con Git y ahora no hay Git; el clon no tiene historial (un clon superficial); o la historia se reescribió | Instala Git, o trae el historial con `git fetch --unshallow` en el proyecto. Si la historia se reescribió, vuelve a marcar el documento como verificado. |
