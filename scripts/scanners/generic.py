"""Language-agnostic pass (the original scan_project logic): manifests, entry points, environment variables,
HTTP routes of many frameworks, UI screens and client routes, data models, permission checks, messages, roles,
jobs, docs, tests and CI. Everything here is heuristic unless it comes from a manifest."""
from __future__ import annotations

import os
import re
from collections import Counter, defaultdict
from pathlib import Path

from common import security

from . import nodejs, python
from .base import Context

LANG_BY_EXT = {
    ".py": "Python", ".js": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript",
    ".jsx": "JavaScript (JSX)", ".ts": "TypeScript", ".tsx": "TypeScript (TSX)",
    ".java": "Java", ".kt": "Kotlin", ".cs": "C#", ".go": "Go", ".rs": "Rust", ".php": "PHP",
    ".rb": "Ruby", ".swift": "Swift", ".dart": "Dart", ".c": "C", ".h": "C/C++ header",
    ".cpp": "C++", ".cc": "C++", ".vue": "Vue", ".svelte": "Svelte", ".html": "HTML", ".css": "CSS",
    ".scss": "SCSS", ".sql": "SQL", ".sh": "Shell", ".ps1": "PowerShell", ".r": "R",
    ".scala": "Scala", ".lua": "Lua", ".ex": "Elixir", ".exs": "Elixir", ".vb": "VB.NET",
    ".razor": "Razor", ".cshtml": "Razor", ".blade.php": "Blade", ".frag": "GLSL", ".vert": "GLSL", ".glsl": "GLSL",
    ".iss": "Inno Setup", ".kts": "Kotlin script", ".m": "Objective-C", ".mm": "Objective-C++",
}
CODE_EXTS = set(LANG_BY_EXT) - {".html", ".css", ".scss", ".frag", ".vert", ".glsl", ".iss"}
# Generated code: never a source of screens, jobs, roles or messages (it repeats what its source says).
GENERATED_RE = re.compile(r"\.(g|freezed|gr|mocks|config|pb|pbenum|pbjson|pbgrpc)\.dart$|(^|/)app_localizations[\w]*\.dart$|"
                          r"(^|/)generated/|\.gen\.(ts|js|go|dart)$|routeTree\.gen\.ts$|_pb2(_grpc)?\.py$|\.designer\.cs$", re.I)
# Release / packaging: what turns the code into something users install (installers, store builds, packages).
RELEASE_RE = re.compile(r"(^|/)(scripts?|tools)/[^/]*(release|publish|package|bundle|installer|sign)[^/]*$|\.iss$|\.nsi$|"
                        r"(^|/)packaging/|\.desktop$|(^|/)fastlane/|(^|/)codemagic\.ya?ml$|(^|/)snapcraft\.ya?ml$|"
                        r"(^|/)AppImageBuilder\.ya?ml$|(^|/)electron-builder\.(json|ya?ml)$|(^|/)\.goreleaser\.ya?ml$|"
                        r"(^|/)msix_config|\.wxs$|(^|/)Package\.appxmanifest$|(^|/)flatpak|\.flatpakref$|\.spec$", re.I)

MANIFESTS = [
    "package.json", "pyproject.toml", "requirements.txt", "requirements-dev.txt", "Pipfile",
    "setup.py", "setup.cfg", "go.mod", "Cargo.toml", "pom.xml", "build.gradle",
    "build.gradle.kts", "composer.json", "Gemfile", "pubspec.yaml", "mix.exs",
    "Dockerfile", "docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml",
    "Makefile", "Procfile", ".env.example", ".env.sample", ".nvmrc", ".python-version",
    "angular.json", "vite.config.ts", "vite.config.js", "next.config.js", "next.config.mjs",
    "nuxt.config.ts", "tsconfig.json", "manage.py", "artisan", "serverless.yml", "vercel.json",
    "netlify.toml", "app.json", "web.config", "appsettings.json", "l10n.yaml", "analysis_options.yaml",
    "pubspec.lock", "AndroidManifest.xml", "settings.gradle", "settings.gradle.kts", "CMakeLists.txt",
    "sonar-project.properties", "Info.plist", "Podfile", "Package.swift", "build.yaml", "melos.yaml",
]

FRAMEWORK_HINTS = {
    "express": "Express", "fastify": "Fastify", "@nestjs/core": "NestJS", "koa": "Koa",
    "next": "Next.js", "nuxt": "Nuxt", "react": "React", "vue": "Vue", "@angular/core": "Angular",
    "svelte": "Svelte", "electron": "Electron", "react-native": "React Native", "vite": "Vite",
    "prisma": "Prisma", "@prisma/client": "Prisma", "sequelize": "Sequelize", "typeorm": "TypeORM",
    "mongoose": "Mongoose", "knex": "Knex", "drizzle-orm": "Drizzle", "socket.io": "Socket.IO",
    "jest": "Jest", "vitest": "Vitest", "mocha": "Mocha", "cypress": "Cypress", "playwright": "Playwright",
    "@playwright/test": "Playwright", "tailwindcss": "Tailwind CSS", "bootstrap": "Bootstrap",
    "django": "Django", "flask": "Flask", "fastapi": "FastAPI", "sqlalchemy": "SQLAlchemy",
    "pydantic": "Pydantic", "celery": "Celery", "pytest": "pytest", "streamlit": "Streamlit",
    "pandas": "pandas", "alembic": "Alembic", "uvicorn": "Uvicorn", "gunicorn": "Gunicorn",
    "laravel/framework": "Laravel", "symfony/": "Symfony", "spring-boot": "Spring Boot",
    "gin-gonic/gin": "Gin", "labstack/echo": "Echo", "gofiber/fiber": "Fiber", "actix-web": "Actix Web",
    "axum": "Axum", "rails": "Ruby on Rails", "flutter": "Flutter", "expo": "Expo",
}

ENV_PATTERNS = [
    re.compile(r"process\.env\.([A-Z][A-Z0-9_]+)"),
    re.compile(r"process\.env\[\s*['\"]([A-Z][A-Z0-9_]+)['\"]\s*\]"),
    re.compile(r"import\.meta\.env\.([A-Z][A-Z0-9_]+)"),
    re.compile(r"os\.environ(?:\.get)?\s*[\[(]\s*['\"]([A-Z][A-Z0-9_]+)['\"]"),
    re.compile(r"os\.getenv\(\s*['\"]([A-Z][A-Z0-9_]+)['\"]"),
    re.compile(r"\bgetenv\(\s*['\"]([A-Z][A-Z0-9_]+)['\"]"),
    re.compile(r"System\.getenv\(\s*\"([A-Z][A-Z0-9_]+)\""),
    re.compile(r"Environment\.GetEnvironmentVariable\(\s*\"([A-Z][A-Z0-9_]+)\""),
    re.compile(r"\benv\(\s*['\"]([A-Z][A-Z0-9_]+)['\"]"),
    re.compile(r"os\.Getenv\(\s*\"([A-Z][A-Z0-9_]+)\""),
    re.compile(r"std::env::var\(\s*\"([A-Z][A-Z0-9_]+)\""),
    re.compile(r"ENV\[\s*['\"]([A-Z][A-Z0-9_]+)['\"]\s*\]"),
    re.compile(r"config\(\s*['\"]([A-Z][A-Z0-9_]+)['\"]"),  # python-decouple
    re.compile(r"(?:String|bool|int)\.fromEnvironment\(\s*['\"]([A-Z][A-Z0-9_]+)['\"]"),  # Dart --dart-define (compile time)
    re.compile(r"Platform\.environment\[\s*['\"]([A-Z][A-Z0-9_]+)['\"]\s*\]"),  # Dart
]

ROUTE_PATTERNS = [
    (re.compile(r"\b(?:app|router|route|server|api|fastify)\.(get|post|put|patch|delete|all)\(\s*['\"`]([^'\"`]+)['\"`]"), "js"),
    (re.compile(r"@\w+\.(get|post|put|patch|delete|route|api_route)\(\s*['\"]([^'\"]*)['\"]"), "py"),
    (re.compile(r"\b(re_)?path\(\s*r?['\"]([^'\"]*)['\"]"), "django"),
    (re.compile(r"@(Get|Post|Put|Patch|Delete|Request)Mapping\(\s*(?:value\s*=\s*|path\s*=\s*)?\{?\s*\"([^\"]*)\""), "java"),
    (re.compile(r"\[(Http(?:Get|Post|Put|Patch|Delete))\(\s*\"([^\"]*)\"\s*\)\]"), "cs"),
    (re.compile(r"\bMap(Get|Post|Put|Patch|Delete)\(\s*\"([^\"]*)\""), "cs-minimal"),
    (re.compile(r"Route::(get|post|put|patch|delete|any|resource|apiResource)\(\s*['\"]([^'\"]+)['\"]"), "php"),
    (re.compile(r"\.\s*(GET|POST|PUT|PATCH|DELETE|Get|Post|Put|Patch|Delete|HandleFunc|Handle)\(\s*\"(/[^\"]*)\""), "go"),
    (re.compile(r"@(Get|Post|Put|Patch|Delete)\(\s*['\"]?([^'\")]*)['\"]?\s*\)"), "nest"),
]
CONTROLLER_PREFIX = [
    re.compile(r"@Controller\(\s*['\"]([^'\"]*)['\"]"),
    re.compile(r"\[Route\(\s*\"([^\"]*)\"\s*\)\]"),
    re.compile(r"@RequestMapping\(\s*(?:value\s*=\s*|path\s*=\s*)?\"([^\"]*)\""),
    re.compile(r"APIRouter\([^)]*prefix\s*=\s*['\"]([^'\"]*)['\"]"),
]
UI_DIR_NAMES = {"pages", "views", "screens", "templates", "routes", "app", "layouts", "resources",
                "vistas", "pantallas", "paginas", "areas", "features", "modules", "modulos"}
UI_NAME_HINT = re.compile(r"(page|pantalla|screen|view|vista|pagina|route)s?$", re.I)
UI_ROUTE_PATTERNS = [
    re.compile(r"<Route\b[^>]*\bpath=\{?['\"`]([^'\"`]+)['\"`]"),
    re.compile(r"\bpath\s*:\s*['\"`](/[^'\"`]*)['\"`]"),
]
UI_EXTS = {".jsx", ".tsx", ".vue", ".svelte", ".html", ".cshtml", ".razor", ".php", ".blade.php", ".dart"}
MODEL_HINTS = [
    (re.compile(r"^\s*model\s+(\w+)\s*\{", re.M), "Prisma model"),
    (re.compile(r"class\s+(\w+)\(\s*(?:models\.Model|db\.Model|Base|SQLModel|DeclarativeBase)"), "ORM model"),
    (re.compile(r"@Entity(?:\([^)]*\))?\s*(?:export\s+)?(?:public\s+)?class\s+(\w+)"), "Entity"),
    (re.compile(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[`\"\[]?(\w+)", re.I), "SQL table"),
    (re.compile(r"mongoose\.model\(\s*['\"](\w+)['\"]"), "Mongoose model"),
    (re.compile(r"sequelize\.define\(\s*['\"](\w+)['\"]"), "Sequelize model"),
    (re.compile(r"Schema::create\(\s*['\"](\w+)['\"]"), "Laravel migration"),
    (re.compile(r"public\s+DbSet<(\w+)>"), "EF Core DbSet"),
]
UI_TEXT_HINTS = re.compile(r"(?:alert|toast|message|notify|swal|flash|error)\w*\(\s*['\"`]([^'\"`]{8,120})['\"`]", re.I)
ROLE_HINTS = re.compile(r"\b(?:role|rol|perfil|permission|permiso)s?\b\s*[:=]+\s*['\"]([A-Za-z_\-]{3,30})['\"]", re.I)
ARIA_ROLES = {"alert", "alertdialog", "button", "checkbox", "combobox", "dialog", "grid", "group",
              "link", "list", "listbox", "listitem", "menu", "menubar", "menuitem", "navigation",
              "none", "option", "presentation", "progressbar", "radio", "radiogroup", "region",
              "row", "search", "separator", "slider", "status", "switch", "tab", "table", "tablist",
              "tabpanel", "textbox", "toolbar", "tooltip", "tree", "img", "banner", "main", "form",
              "heading", "article", "complementary", "contentinfo", "log", "marquee", "timer", "rol",
              "application", "cell", "columnheader", "definition", "directory", "document", "feed", "figure",
              "gridcell", "math", "meter", "note", "rowgroup", "rowheader", "scrollbar", "searchbox", "spinbutton",
              "term", "treegrid", "treeitem", "caption", "code", "deletion", "emphasis", "insertion", "paragraph",
              "strong", "subscript", "superscript", "time", "generic", "mark", "comment", "suggestion"}


def is_aria_role(value: str) -> bool:
    """ARIA, DPUB-ARIA (EPUB: doc-pagebreak, doc-noteref…) and graphics roles describe markup, not user permissions."""
    v = value.lower()
    return v in ARIA_ROLES or v.startswith(("doc-", "graphics-"))
# Where the code decides who can do what: guards, policies, role comparisons, RLS, grants.
PERM_HINTS = re.compile(
    r"@PreAuthorize|@Secured|@RolesAllowed|\[Authorize|@login_required|@permission_required|permission_classes|"
    r"has_perm\(|Gate::|->can\(|@can\b|\bcreate\s+policy\b|\bgrant\s+\w+\s+on\b|\brequire(Role|Rol|Admin|Permiso|Permission|Auth)\w*\(|"
    r"\b(?:puede|can|has(?:Role|Permission|Access)|is(?:Admin|Rol)|es(?:Admin|Rol)|autoriza|authorize|checkPermission|verificarPermiso)(?-i:[A-Z]\w*)?\(|"
    r"\b(rol|role|roles)\b\s*(===|!==|==|!=|\bin\b|\.includes\()|\.(rol|role)\s*(===|!==|==|!=)", re.I)
PY_MAIN = re.compile(r"""^if\s+__name__\s*==\s*["']__main__["']\s*:""", re.M)
TEST_RE = re.compile(r"(^|/)(tests?|__tests__|spec|e2e|cypress|pruebas|fixtures|__mocks__|integration_test)(/|$)|\.(test|spec)\.\w+$|_test\.(py|go|dart)$|(^|/)test_[^/]*\.py$")


def ext_of(name: str) -> str:
    low = name.lower()
    return ".blade.php" if low.endswith(".blade.php") else os.path.splitext(low)[1]


def parse_text_deps(rel: str, name: str, text: str, info: dict) -> None:
    if name.startswith("requirements") or name in ("Pipfile", "pyproject.toml"):
        python.parse_manifest(name, text, info)
    elif name == "composer.json":
        import json
        try:
            data = json.loads(text or "{}")
            for sec in ("require", "require-dev"):
                for dep, ver in (data.get(sec) or {}).items():
                    info["deps"][dep] = ver
            if data.get("scripts"):
                info["packages"].append({"file": rel, "name": data.get("name"), "scripts": data.get("scripts")})
        except json.JSONDecodeError:
            pass
    elif name == "go.mod":
        for m in re.finditer(r"^\s*([\w.\-/]+)\s+v[\d.]+", text, re.M):
            info["deps"][m.group(1)] = ""
    elif name in ("pom.xml", "build.gradle", "build.gradle.kts"):
        for m in re.finditer(r"<artifactId>([^<]+)</artifactId>|['\"][\w.\-]+:([\w.\-]+):", text):
            info["deps"][m.group(1) or m.group(2)] = ""
    elif name == "Gemfile":
        for m in re.finditer(r"^\s*gem\s+['\"]([\w\-]+)['\"]", text, re.M):
            info["deps"][m.group(1)] = ""
    elif name == "Makefile":
        info["make_targets"] = [m.group(1) for m in re.finditer(r"^([A-Za-z0-9_\-.]+):(?!=)", text, re.M) if not m.group(1).startswith(".")]
    elif security.ENV_EXAMPLE.match(name):
        for i, line in enumerate(text.splitlines(), 1):
            m = re.match(r"\s*(?:export\s+)?([A-Z][A-Z0-9_]*)\s*=", line)
            if m:
                info["env"][m.group(1)].add(rel + " (example)")
            if security.has_secret(line):
                info["example_risks"].append(f"{rel}:{i}")
    elif name.lower().endswith(".csproj"):
        for m in re.finditer(r"PackageReference\s+Include=\"([^\"]+)\"", text):
            info["deps"][m.group(1)] = ""


def new_info() -> dict:
    return {
        "packages": [], "deps": {}, "py_scripts": [], "make_targets": [],
        "env": defaultdict(set), "routes": [], "sensitive_code": [], "ui_routes": set(), "models": [], "ui": [], "sensitive": [],
        "docs": [], "tests": [], "ci": [], "manifests": [], "entry_points": [], "example_risks": [], "data_files": [],
        "messages": set(), "roles": set(), "perm_checks": [], "langs": Counter(), "lines": Counter(), "files": 0,
        "migrations": set(), "jobs": [], "release": [], "generated": 0, "third_party_licenses": [],
    }


def collect(ctx: Context) -> dict:
    info = new_info()
    spring = ctx.flags.get("spring")
    for r in ctx.files:
        name = r.rsplit("/", 1)[-1]
        info["files"] += 1
        e = ext_of(name)
        if security.is_sensitive(name):
            if e in CODE_EXTS:
                # A code file with a sensitive-sounding name is listed only if it really looks like credentials:
                # "tokens.dart" with design tokens is not; "password.ts" with a literal secret is.
                if security.is_strongly_sensitive(name) or security.has_secret(ctx.read(r) or ""):
                    info["sensitive_code"].append(r)
            else:
                info["sensitive"].append(r)
                continue
        if security.is_data_file(name):
            info["data_files"].append(r)
            continue
        lang = LANG_BY_EXT.get(e)
        if lang:
            info["langs"][lang] += 1
        if name in MANIFESTS or name.endswith(".csproj") or security.ENV_EXAMPLE.match(name):
            info["manifests"].append(r)
            if name == "package.json":
                nodejs.parse_package_json(r, ctx.read(r), info)
            else:
                parse_text_deps(r, name, ctx.read(r), info)
        low = r.lower()
        if RELEASE_RE.search(r):
            info["release"].append(r)
        if (re.search(r"(^|/)(licen[cs]es?|third[_-]?party|vendor)/", low) or
                ("/" in r and re.match(r"(licen[cs]e|copying|notice|ofl)\b", name, re.I) and not low.startswith("docs/"))):
            info["third_party_licenses"].append(r)     # bundled fonts, libraries, binaries: not the project's own docs
        elif re.match(r"(readme|changelog|contributing|license|licence|security|code_of_conduct|agents|claude|attribution|notice|"
                    r"authors|maintainers|governance|support|copying)\b", name, re.I) or low.startswith("docs/") or "/docs/" in low:
            if e in (".md", ".rst", ".txt", ".adoc", "") or name.upper().startswith("LICENSE"):
                info["docs"].append(r)
        is_test = bool(TEST_RE.search(low))
        generated = bool(GENERATED_RE.search(r))
        if generated:
            info["generated"] += 1
        if is_test:
            info["tests"].append(r)
        if low.startswith(".github/workflows/") or name in (".gitlab-ci.yml", "azure-pipelines.yml", "Jenkinsfile", "bitbucket-pipelines.yml"):
            info["ci"].append(r)
        if re.search(r"(^|/)migrations?(/|$)|(^|/)alembic/versions/|(^|/)db/migration/|(^|/)db/changelog/", low):
            info["migrations"].add(str(Path(r).parent.as_posix()))
        stem = Path(name).stem.lower()
        if stem in ("main", "index", "app", "server", "cli", "manage", "wsgi", "asgi", "program", "startup", "__main__") and e in CODE_EXTS:
            if r.count("/") <= 3 and not (e == ".dart" and not re.search(r"\bmain\s*\(", ctx.read(r) or "")):
                info["entry_points"].append(r)     # in Dart only a file with main() starts the app (app.dart is the root widget)
        elif e == ".py" and not is_test and not generated and PY_MAIN.search(ctx.read(r) or ""):
            info["entry_points"].append(r)         # a Python script run directly: `if __name__ == "__main__":`
        parts ={x.lower() for x in Path(r).parts[:-1]}
        if e in UI_EXTS and not is_test and not generated and not (e == ".dart" and ctx.flags.get("flutter")) \
                and "components" not in parts and "componentes" not in parts and (
                parts & UI_DIR_NAMES or UI_NAME_HINT.search(Path(name).stem.split(".")[0])):
            info["ui"].append(r)
        m_next = re.search(r"(?:^|/)app/(.*?)/?route\.(?:t|j)s$", r) or re.search(r"(?:^|/)pages/(api/.*?)(?:/index)?\.(?:t|j)sx?$", r)
        if m_next:
            url = "/" + re.sub(r"\([^)]*\)/?", "", m_next.group(1)).strip("/")
            src = ctx.read(r)
            methods = re.findall(r"export\s+(?:async\s+)?(?:function|const|let)\s+(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\b", src)
            for grp in re.findall(r"export\s*(?:const\s*)?\{([^}]*)\}", src):
                methods += re.findall(r"\b(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\b", grp)
            for meth in sorted(set(methods)) or ["ANY"]:
                info["routes"].append((meth, url, r, ctx.module_of(r)))

        if e in CODE_EXTS or e in (".html", ".yml", ".yaml", ".prisma", ".sql", ".frag", ".vert", ".glsl", ".iss") or name.endswith(".prisma"):
            text = ctx.read(r)
            if not text:
                continue
            info["lines"][lang or e] += text.count("\n")
            for pat in ENV_PATTERNS:
                for m in pat.finditer(text):
                    info["env"][m.group(1)].add(r)
            if e in (".yml", ".yaml") and "compose" in name:
                for m in re.finditer(r"\$\{([A-Z][A-Z0-9_]+)", text):
                    info["env"][m.group(1)].add(r)
            if e in CODE_EXTS and not is_test and not generated:
                prefix = ""
                for cp in CONTROLLER_PREFIX:
                    m = cp.search(text)
                    if m:
                        prefix = m.group(1)
                        break
                for pat, kind in ROUTE_PATTERNS:
                    if kind == "django" and "urlpatterns" not in text:
                        continue
                    if kind == "nest" and "@Controller" not in text:
                        continue
                    if kind == "go" and e != ".go":
                        continue
                    if kind == "java" and spring:
                        continue  # the Spring Boot scanner resolves prefixes per class
                    if kind == "js" and e in (".jsx", ".tsx", ".vue", ".svelte"):
                        continue  # client-side HTTP calls, not server routes
                    for m in pat.finditer(text):
                        method, p = m.group(1), m.group(2)
                        if kind == "django":
                            method = "PATH"
                        full = (prefix.rstrip("/") + "/" + p.lstrip("/")) if prefix and kind in ("nest", "cs", "java", "py") else p
                        line = text.count("\n", 0, m.start()) + 1
                        info["routes"].append((method.upper(), full or "/", f"{r}:{line}", ctx.module_of(r)))
                if e in (".jsx", ".tsx", ".vue", ".svelte", ".js", ".ts", ".dart") and not (e == ".dart" and ctx.flags.get("flutter")):
                    for pat in UI_ROUTE_PATTERNS:   # Flutter routes come from the flutter scanner, with nesting resolved
                        for m in pat.finditer(text):
                            if not m.group(1).startswith("/api"):
                                info["ui_routes"].add((m.group(1), r))
                for m in UI_TEXT_HINTS.finditer(text):
                    ident = re.search(r"[A-Za-z_]\w*$", text[max(0, m.start() - 40):m.start()] + m.group(0).split("(")[0])
                    if ident and re.fullmatch(r"[A-Z]\w+(Error|Exception)", ident.group(0)):
                        continue    # UnsupportedError('…'), StateError('…'): an exception for the developer, not a message
                    if len(info["messages"]) < 80:
                        info["messages"].add(security.redact(m.group(1).strip()))
                for i, line in enumerate(text.splitlines(), 1):
                    if PERM_HINTS.search(line) and len(info["perm_checks"]) < 400:
                        lits = re.findall(r"['\"]([\w:-]+)['\"]", line)
                        if lits and re.search(r"\b(rol|role|roles)\b", line, re.I) and all(is_aria_role(x) for x in lits):
                            continue
                        info["perm_checks"].append(f"{r}:{i}: {security.redact(line.strip())[:140]}")
                for role in ROLE_HINTS.findall(text):
                    if not is_aria_role(role):
                        info["roles"].add(role)
                if re.search(r"\bcron\b|\bschedule\.|@Scheduled|setInterval\(|celery\.task|@shared_task|node-cron|BackgroundService|"
                             r"Workmanager\(|BGTaskScheduler|AlarmManager|WorkManager|cron\.schedule|apscheduler", text):
                    info["jobs"].append(r)
            for pat, kind in ([] if is_test or generated else MODEL_HINTS):   # SQL inside tests is fixture data, not the model
                for m in pat.finditer(text):
                    info["models"].append((m.group(1), kind, r))
    return info


def frameworks(deps: dict) -> list[str]:
    found = set()
    for dep in deps:
        dl = dep.lower()
        for key, label in FRAMEWORK_HINTS.items():
            if dl == key or (key.endswith("/") and dl.startswith(key)) or ("/" in key and dl.endswith(key)):
                found.add(label)
    return sorted(found)
