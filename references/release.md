# Guía de publicación de versiones (release)

**Para quién:** quien genera y publica una versión de una aplicación instalable (escritorio, móvil, CLI) o de una librería.
**Objetivo:** que cualquiera del equipo publique una versión nueva siguiendo pasos exactos, la verifique y sepa cómo retirarla, sin depender de la memoria de una persona.
**Archivo:** `docs/06-despliegue/GUIA-DE-PUBLICACION.md`.

## Release no es despliegue

- **Release:** se genera un artefacto (instalador, APK, binario, paquete) y se publica para que otros lo instalen: una tienda, GitHub Releases, npm, PyPI, crates.io, Maven Central. Va **aquí**.
- **Despliegue:** se instala una versión en servidores que el equipo opera. Va en la **guía de despliegue** (`deployment.md`).

Un proyecto puede tener las dos cosas (una API desplegada y una app móvil publicada). Cada una va en su documento, y se enlazan entre sí. Una app local-first sin servidor solo tiene esta guía.

## Qué va aquí y qué no

| Tema | Dónde va |
|---|---|
| Qué cambió en cada versión | **CHANGELOG.md** en la raíz. Aquí se enlaza y se dice cuándo actualizarlo, no se copia |
| Compilar en local para desarrollar | **Guía de desarrollo** |
| Versionado, artefactos por plataforma, firma, publicación, verificación, retirada | **Aquí** |

## De dónde sale cada dato

| Necesitas | Búscalo en |
|---|---|
| Versión actual y dónde se cambia | `pubspec.yaml` (`version: 1.2.3+45`), `package.json`, `Cargo.toml`, `pom.xml`, `build.gradle` (`versionName`, `versionCode`), `pyproject.toml`, tags de git |
| Plataformas | Flutter: carpetas `android/`, `ios/`, `windows/`, `linux/`, `macos/`, `web/`; Electron: `electron-builder.yml` o `forge.config.*`; React Native/Expo: `app.json`, `eas.json` |
| Comandos de compilación | scripts del manifiesto, `Makefile`, workflows de release (`.github/workflows/*release*`), `flutter build <plataforma>`, `cargo build --release`, `mvn package` |
| Firma | `android/key.properties` (nombre del archivo y de sus claves, **nunca** su contenido), `signingConfigs` en Gradle, certificados de Windows (`signtool`), notarización de macOS, `secrets.NOMBRE` del CI |
| Publicación | workflows con `gh release`, `softprops/action-gh-release`, `npm publish`, `twine upload`, `cargo publish`, `fastlane`, `eas submit` |
| Instaladores | MSIX (`msix_config` en `pubspec.yaml`), Inno Setup (`.iss`), AppImage, `.deb`, Flatpak |
| Versiones anteriores | tags de git, releases publicados, historial del registro de paquetes |

## Estructura

````markdown
# Guía de publicación — <Producto>

**Versión documentada:** `<versión>`

<Qué se publica (artefactos y canales) y qué no cubre: el despliegue a servidores está en GUIA-DE-DESPLIEGUE.md.>

## Índice

## 1. Qué se publica
<Tabla Artefacto | Plataforma | Formato | Canal de publicación | Quién lo usa.>

## 2. Versionado
<Esquema (SemVer, número de compilación), dónde se cambia la versión, cuándo se sube cada parte, relación con los tags.>

## 3. Requisitos previos
<Herramientas y versiones por plataforma, cuentas (tienda, registro) por nombre de rol, accesos a la firma.>

## 4. Firma y configuración
<Tabla Elemento (archivo o variable, por nombre) | Para qué | Dónde se configura | Quién lo custodia.
Sin valores, sin contraseñas, sin rutas a claves reales.>

## 5. Generar los artefactos
### 5.1. <Plataforma>
<Pasos numerados con comandos exactos y dónde queda el artefacto. Uno por plataforma.>

## 6. Publicar
<Pasos para cada canal: tienda, GitHub Releases, registro de paquetes. Qué se automatiza en el CI y qué es manual.>

## 7. Verificar después de publicar
<Instalar desde el canal real en un equipo limpio, abrir la app, comprobar la versión mostrada, una prueba rápida.>

## 8. Retirar o volver atrás
<Cómo se retira una versión (yank en npm/crates.io, despublicar en la tienda, marcar el release como borrador) y cómo
se publica de nuevo la anterior. Lo que no se puede deshacer (una versión de npm no se reutiliza) se dice.>

## 9. Lista de verificación de una versión
<Casillas: versión subida, CHANGELOG actualizado, pruebas en verde, artefactos firmados, publicación verificada.>
````

## Reglas

- **Cada comando existe** en el manifiesto, el Makefile o el workflow; `check_docs.py` valida los `npm run …` y `make …`.
- **La firma se documenta por nombre:** el archivo de claves y sus variables se nombran; su contenido, contraseñas y ubicación real en un equipo no se escriben.
- **Lo que hace el CI y lo que se hace a mano se separa.** Un workflow presente es Observado; que la última publicación salió bien solo es Verificado con evidencia (el release publicado, el log del CI). Ver [evidence.md](evidence.md).
- **Una plataforma sin configuración de release** (por ejemplo, `ios/` sin firma ni workflow) se dice: "no hay proceso de publicación para iOS", no se inventa uno.
- **El CHANGELOG se enlaza;** esta guía dice cuándo y cómo se actualiza, no repite su contenido.

## Verificación

- La versión del §2 coincide con la del manifiesto.
- Cada plataforma con carpeta o configuración tiene su §5.x, o se dice por qué no se publica.
- Cada secreto de firma del workflow (`secrets.NOMBRE`) aparece por nombre en el §4.
- Corre `check_docs.py`.
- Conteo para el resumen: plataformas, canales de publicación, pasos automatizados y manuales.

## Qué preguntarle al desarrollador

- Quién publica y quién custodia las claves de firma.
- Las cuentas de tienda o registro y a nombre de quién están.
- Si alguna plataforma se compila pero no se publica, y por qué.
- Cómo se avisa a los usuarios de una versión nueva.
- Si ya hubo que retirar una versión y cómo se hizo.
