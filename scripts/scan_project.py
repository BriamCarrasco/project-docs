#!/usr/bin/env python3
"""Inventory a software project so documentation can be written from facts.

Usage:
    python scan_project.py <project_root> [--json out.json] [--max-depth 3]

Prints a Markdown inventory to stdout: stack, manifests, scripts, entry points,
environment variables, HTTP routes, UI screens, data models, existing docs,
tests, CI/Docker, and sensitive files that must NOT be read or quoted.

It only reads files; it never modifies the project. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

IGNORE_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "bower_components", "vendor", ".venv", "venv",
    "env", "__pycache__", ".mypy_cache", ".pytest_cache", ".tox", "dist", "build", "out",
    "target", "bin", "obj", ".next", ".nuxt", ".svelte-kit", ".angular", ".gradle", ".idea",
    ".vscode", "coverage", ".cache", ".parcel-cache", ".turbo", "storage", "logs", "tmp",
    ".terraform", "Pods", "DerivedData", ".dart_tool", "packages", "cobertura", "htmlcov",
    "lcov-report", "playwright-report", "test-results", "uploads",
}

# Files whose CONTENT must never be read or copied into docs (names only are reported).
SENSITIVE_PATTERNS = [
    re.compile(p, re.I) for p in [
        r"^\.env(\..*)?$", r"secret", r"credential", r"password", r"passwd", r"clave",
        r"contrase", r"token", r"\.pem$", r"\.key$", r"\.p12$", r"\.pfx$", r"\.jks$",
        r"^id_(rsa|dsa|ecdsa|ed25519)", r"\.kdbx$", r"htpasswd", r"service[-_]?account.*\.json$",
    ]
]
ENV_EXAMPLE = re.compile(r"^\.env\.(example|sample|template|dist|ejemplo|plantilla)$", re.I)
SENSITIVE_ALLOW = re.compile(r"\.(example|sample|template|dist|ejemplo|plantilla)$", re.I)

LANG_BY_EXT = {
    ".py": "Python", ".js": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript",
    ".jsx": "JavaScript (JSX)", ".ts": "TypeScript", ".tsx": "TypeScript (TSX)",
    ".java": "Java", ".kt": "Kotlin", ".cs": "C#", ".go": "Go", ".rs": "Rust", ".php": "PHP",
    ".rb": "Ruby", ".swift": "Swift", ".dart": "Dart", ".c": "C", ".h": "C/C++ header",
    ".cpp": "C++", ".vue": "Vue", ".svelte": "Svelte", ".html": "HTML", ".css": "CSS",
    ".scss": "SCSS", ".sql": "SQL", ".sh": "Shell", ".ps1": "PowerShell", ".r": "R",
    ".scala": "Scala", ".lua": "Lua", ".ex": "Elixir", ".exs": "Elixir", ".vb": "VB.NET",
    ".razor": "Razor", ".cshtml": "Razor", ".blade.php": "Blade",
}
CODE_EXTS = set(LANG_BY_EXT) - {".html", ".css", ".scss"}

MANIFESTS = [
    "package.json", "pyproject.toml", "requirements.txt", "requirements-dev.txt", "Pipfile",
    "setup.py", "setup.cfg", "go.mod", "Cargo.toml", "pom.xml", "build.gradle",
    "build.gradle.kts", "composer.json", "Gemfile", "pubspec.yaml", "mix.exs",
    "Dockerfile", "docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml",
    "Makefile", "Procfile", ".env.example", ".env.sample", ".nvmrc", ".python-version",
    "angular.json", "vite.config.ts", "vite.config.js", "next.config.js", "next.config.mjs",
    "nuxt.config.ts", "tsconfig.json", "manage.py", "artisan", "serverless.yml", "vercel.json",
    "netlify.toml", "app.json", "web.config", "appsettings.json",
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
    "axum": "Axum", "rails": "Ruby on Rails", "flutter": "Flutter",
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
]

ROUTE_PATTERNS = [
    # Express / Koa / Fastify style
    (re.compile(r"\b(?:app|router|route|server|api|fastify)\.(get|post|put|patch|delete|all)\(\s*['\"`]([^'\"`]+)['\"`]"), "js"),
    # Flask / FastAPI / Bottle decorators
    (re.compile(r"@\w+\.(get|post|put|patch|delete|route|api_route)\(\s*['\"]([^'\"]*)['\"]"), "py"),
    # Django urls
    (re.compile(r"\b(re_)?path\(\s*r?['\"]([^'\"]*)['\"]"), "django"),
    # Spring
    (re.compile(r"@(Get|Post|Put|Patch|Delete|Request)Mapping\(\s*(?:value\s*=\s*|path\s*=\s*)?\{?\s*\"([^\"]*)\""), "java"),
    # ASP.NET
    (re.compile(r"\[(Http(?:Get|Post|Put|Patch|Delete))\(\s*\"([^\"]*)\"\s*\)\]"), "cs"),
    (re.compile(r"\bMap(Get|Post|Put|Patch|Delete)\(\s*\"([^\"]*)\""), "cs-minimal"),
    # Laravel
    (re.compile(r"Route::(get|post|put|patch|delete|any|resource|apiResource)\(\s*['\"]([^'\"]+)['\"]"), "php"),
    # Go (gin/echo/chi/fiber/net-http)
    (re.compile(r"\.\s*(GET|POST|PUT|PATCH|DELETE|Get|Post|Put|Patch|Delete|HandleFunc|Handle)\(\s*\"(/[^\"]*)\""), "go"),
    # NestJS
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
              "heading", "article", "complementary", "contentinfo", "log", "marquee", "timer", "rol"}

MAX_READ = 1_000_000


# Where the code decides who can do what: guards, policies, role comparisons, RLS, grants.
PERM_HINTS = re.compile(
    r"@PreAuthorize|@Secured|@RolesAllowed|\[Authorize|@login_required|@permission_required|permission_classes|"
    r"has_perm\(|Gate::|->can\(|@can\b|\bcreate\s+policy\b|\bgrant\s+\w+\s+on\b|\brequire(Role|Rol|Admin|Permiso|Permission|Auth)\w*\(|"
    r"\b(?:puede|can|has(?:Role|Permission|Access)|is(?:Admin|Rol)|es(?:Admin|Rol)|autoriza|authorize|checkPermission|verificarPermiso)(?-i:[A-Z]\w*)?\(|"
    r"\b(rol|role|roles)\b\s*(===|!==|==|!=|\bin\b|\.includes\()|\.(rol|role)\s*(===|!==|==|!=)", re.I)


def is_sensitive(name: str) -> bool:
    if SENSITIVE_ALLOW.search(name):
        return False
    return any(p.search(name) for p in SENSITIVE_PATTERNS)


def ext_of(name: str) -> str:
    low = name.lower()
    if low.endswith(".blade.php"):
        return ".blade.php"
    return os.path.splitext(low)[1]


def read_text(path: Path) -> str:
    try:
        if path.stat().st_size > MAX_READ:
            return ""
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


MANIFEST_NAMES = ("package.json", "pyproject.toml", "setup.py", "Cargo.toml", "go.mod", "composer.json", "pubspec.yaml")


def ignored_dir(d: Path) -> bool:
    """`packages/` is a dependency cache in .NET/NuGet, but in a monorepo it holds the project's own code."""
    if d.name == ".github":
        return False
    if d.name.startswith("."):
        return True
    if d.name == "packages":
        try:
            return not any((c / m).exists() for c in d.iterdir() if c.is_dir() for m in MANIFEST_NAMES)
        except OSError:
            return True
    return d.name in IGNORE_DIRS


def walk(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if not ignored_dir(Path(dirpath) / d))
        for f in sorted(filenames):
            yield Path(dirpath) / f


def tree(root: Path, max_depth: int, max_entries: int = 25) -> list[str]:
    lines = [root.name + "/"]

    def rec(d: Path, prefix: str, depth: int):
        try:
            entries = sorted(d.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        except OSError:
            return
        entries = [e for e in entries if not (e.is_dir() and ignored_dir(e))]
        shown = entries[:max_entries]
        for i, e in enumerate(shown):
            last = i == len(shown) - 1 and len(entries) <= max_entries
            conn = "└── " if last else "├── "
            if e.is_dir():
                count = sum(1 for _ in walk(e))
                lines.append(f"{prefix}{conn}{e.name}/  ({count} files)")
                if depth < max_depth:
                    rec(e, prefix + ("    " if last else "│   "), depth + 1)
            else:
                lines.append(f"{prefix}{conn}{e.name}")
        if len(entries) > max_entries:
            lines.append(f"{prefix}└── … {len(entries) - max_entries} more")

    rec(root, "", 1)
    return lines


def parse_package_json(path: Path, info: dict):
    try:
        data = json.loads(read_text(path) or "{}")
    except json.JSONDecodeError:
        return
    rel = info["rel"](path)
    info["packages"].append({
        "file": rel, "name": data.get("name"), "version": data.get("version"),
        "description": data.get("description"), "scripts": data.get("scripts", {}),
        "engines": data.get("engines"), "main": data.get("main"), "bin": data.get("bin"),
        "license": data.get("license"),
    })
    for sec in ("dependencies", "devDependencies", "peerDependencies"):
        for dep, ver in (data.get(sec) or {}).items():
            info["deps"][dep] = ver


def parse_text_deps(path: Path, info: dict):
    text = read_text(path)
    name = path.name
    if name.startswith("requirements") or name == "Pipfile":
        for line in text.splitlines():
            m = re.match(r"\s*([A-Za-z0-9_.\-\[\]]+)\s*([=<>~!].*)?$", line)
            if m and not line.strip().startswith(("#", "-", "[")):
                info["deps"][m.group(1).lower().split("[")[0]] = (m.group(2) or "").strip()
    elif name == "pyproject.toml":
        for m in re.finditer(r"['\"]([A-Za-z0-9_.\-]+)\s*([<>=~!][^'\"]*)?['\"]", text):
            info["deps"].setdefault(m.group(1).lower(), (m.group(2) or "").strip())
        scripts = re.search(r"\[(?:project\.scripts|tool\.poetry\.scripts)\]\s*\n((?:.+\n?)+?)(?:\n\[|\Z)", text)
        if scripts:
            info["py_scripts"].extend(l.strip() for l in scripts.group(1).splitlines() if "=" in l)
    elif name == "composer.json":
        try:
            data = json.loads(text or "{}")
            for sec in ("require", "require-dev"):
                for dep, ver in (data.get(sec) or {}).items():
                    info["deps"][dep] = ver
            if data.get("scripts"):
                info["packages"].append({"file": info["rel"](path), "name": data.get("name"), "scripts": data.get("scripts")})
        except json.JSONDecodeError:
            pass
    elif name == "go.mod":
        for m in re.finditer(r"^\s*([\w.\-/]+)\s+v[\d.]+", text, re.M):
            info["deps"][m.group(1)] = ""
    elif name in ("pom.xml", "build.gradle", "build.gradle.kts"):
        for m in re.finditer(r"<artifactId>([^<]+)</artifactId>|['\"][\w.\-]+:([\w.\-]+):", text):
            info["deps"][m.group(1) or m.group(2)] = ""
    elif name == "Cargo.toml":
        sec = re.search(r"\[dependencies\]\s*\n((?:.+\n?)+?)(?:\n\[|\Z)", text)
        if sec:
            for l in sec.group(1).splitlines():
                if "=" in l:
                    info["deps"][l.split("=")[0].strip()] = ""
    elif name == "Gemfile":
        for m in re.finditer(r"^\s*gem\s+['\"]([\w\-]+)['\"]", text, re.M):
            info["deps"][m.group(1)] = ""
    elif name == "Makefile":
        info["make_targets"] = [m.group(1) for m in re.finditer(r"^([A-Za-z0-9_\-.]+):(?!=)", text, re.M) if not m.group(1).startswith(".")]
    elif ENV_EXAMPLE.match(name):
        for line in text.splitlines():
            m = re.match(r"\s*(?:export\s+)?([A-Z][A-Z0-9_]*)\s*=", line)
            if m:
                info["env"][m.group(1)].add(info["rel"](path) + " (example)")
    elif name.lower().endswith((".csproj",)):
        for m in re.finditer(r"PackageReference\s+Include=\"([^\"]+)\"", text):
            info["deps"][m.group(1)] = ""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--json", help="also write the raw inventory as JSON to this path")
    ap.add_argument("--max-depth", type=int, default=3)
    args = ap.parse_args()

    root = Path(args.root).resolve()
    if not root.is_dir():
        sys.exit(f"Not a directory: {root}")

    def rel(p: Path) -> str:
        return p.relative_to(root).as_posix()

    info = {
        "rel": rel, "packages": [], "deps": {}, "py_scripts": [], "make_targets": [],
        "env": defaultdict(set), "routes": [], "sensitive_code": [], "ui_routes": set(), "models": [], "ui": [], "sensitive": [],
        "docs": [], "tests": [], "ci": [], "manifests": [], "entry_points": [],
        "messages": set(), "roles": set(), "perm_checks": [], "langs": Counter(), "lines": Counter(), "files": 0,
        "migrations": set(), "jobs": [],
    }

    for path in walk(root):
        name = path.name
        r = rel(path)
        info["files"] += 1
        e = ext_of(name)
        if is_sensitive(name):
            if e in CODE_EXTS:
                info["sensitive_code"].append(r)
            else:
                info["sensitive"].append(r)
                continue
        lang = LANG_BY_EXT.get(e)
        if lang:
            info["langs"][lang] += 1
        if name in MANIFESTS or name.endswith(".csproj") or ENV_EXAMPLE.match(name):
            info["manifests"].append(r)
            if name == "package.json":
                parse_package_json(path, info)
            else:
                parse_text_deps(path, info)
        low = r.lower()
        if re.match(r"(readme|changelog|contributing|license|licence|security|code_of_conduct)", name, re.I) or low.startswith("docs/") or "/docs/" in low:
            if e in (".md", ".rst", ".txt", ".adoc", "") or name.upper().startswith("LICENSE"):
                info["docs"].append(r)
        is_test = bool(re.search(r"(^|/)(tests?|__tests__|spec|e2e|cypress|pruebas|fixtures|__mocks__)(/|$)|\.(test|spec)\.\w+$|_test\.(py|go)$|(^|/)test_[^/]*\.py$", low))
        if is_test:
            info["tests"].append(r)
        if low.startswith(".github/workflows/") or name in (".gitlab-ci.yml", "azure-pipelines.yml", "Jenkinsfile", "bitbucket-pipelines.yml"):
            info["ci"].append(r)
        if re.search(r"(^|/)migrations?(/|$)|(^|/)alembic/versions/", low):
            info["migrations"].add(str(Path(r).parent.as_posix()))
        stem = Path(name).stem.lower()
        if stem in ("main", "index", "app", "server", "cli", "manage", "wsgi", "asgi", "program", "startup", "__main__") and e in CODE_EXTS:
            if r.count("/") <= 3:
                info["entry_points"].append(r)
        parts = {x.lower() for x in Path(r).parts[:-1]}
        if e in UI_EXTS and not is_test and "components" not in parts and "componentes" not in parts and (
                parts & UI_DIR_NAMES or UI_NAME_HINT.search(Path(name).stem.split(".")[0])):
            info["ui"].append(r)
        # Next.js app router (app/**/route.ts) and pages router (pages/api/**)
        m_next = re.search(r"(?:^|/)app/(.*?)/?route\.(?:t|j)s$", r) or re.search(r"(?:^|/)pages/(api/.*?)(?:/index)?\.(?:t|j)sx?$", r)
        if m_next:
            url = "/" + re.sub(r"\([^)]*\)/?", "", m_next.group(1)).strip("/")
            src = read_text(path)
            methods = re.findall(r"export\s+(?:async\s+)?(?:function|const|let)\s+(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\b", src)
            for grp in re.findall(r"export\s*(?:const\s*)?\{([^}]*)\}", src):
                methods += re.findall(r"\b(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\b", grp)
            methods = sorted(set(methods)) or ["ANY"]
            for meth in methods:
                info["routes"].append((meth, url, r))

        if e in CODE_EXTS or e in (".html", ".yml", ".yaml", ".prisma", ".sql") or name.endswith(".prisma"):
            text = read_text(path)
            if not text:
                continue
            info["lines"][lang or e] += text.count("\n")
            for pat in ENV_PATTERNS:
                for m in pat.finditer(text):
                    info["env"][m.group(1)].add(r)
            if e in (".yml", ".yaml") and "compose" in name:
                for m in re.finditer(r"\$\{([A-Z][A-Z0-9_]+)", text):
                    info["env"][m.group(1)].add(r)
            if e in CODE_EXTS and not is_test:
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
                    if kind == "js" and e in (".jsx", ".tsx", ".vue", ".svelte"):
                        continue  # client-side HTTP calls, not server routes
                    for m in pat.finditer(text):
                        method, p = m.group(1), m.group(2)
                        if kind == "django":
                            method = "PATH"
                        full = (prefix.rstrip("/") + "/" + p.lstrip("/")) if prefix and kind in ("nest", "cs", "java", "py") else p
                        line = text.count("\n", 0, m.start()) + 1
                        info["routes"].append((method.upper(), full or "/", f"{r}:{line}"))
                if e in (".jsx", ".tsx", ".vue", ".svelte", ".js", ".ts", ".dart"):
                    for pat in UI_ROUTE_PATTERNS:
                        for m in pat.finditer(text):
                            if not m.group(1).startswith("/api"):
                                info["ui_routes"].add((m.group(1), r))
                for msg in UI_TEXT_HINTS.findall(text):
                    if len(info["messages"]) < 80:
                        info["messages"].add(msg.strip())
                if not is_test:
                    for i, line in enumerate(text.splitlines(), 1):
                        if PERM_HINTS.search(line) and len(info["perm_checks"]) < 400:
                            info["perm_checks"].append(f"{r}:{i}: {line.strip()[:140]}")
                for role in ROLE_HINTS.findall(text):
                    if role.lower() not in ARIA_ROLES:
                        info["roles"].add(role)
                if re.search(r"cron|schedule\.|@Scheduled|setInterval\(|celery\.task|@shared_task|node-cron|BackgroundService", text):
                    info["jobs"].append(r)
            for pat, kind in MODEL_HINTS:
                for m in pat.finditer(text):
                    info["models"].append((m.group(1), kind, r))

    # Frameworks
    frameworks = set()
    for dep in info["deps"]:
        dl = dep.lower()
        for key, label in FRAMEWORK_HINTS.items():
            if dl == key or (key.endswith("/") and dl.startswith(key)) or ("/" in key and dl.endswith(key)):
                frameworks.add(label)
    frameworks = sorted(frameworks)

    out = []
    w = out.append
    w(f"# Project inventory: {root.name}\n")
    w(f"Root: `{root}`  ")
    w(f"Files scanned (excluding ignored dirs): {info['files']}\n")

    w("## ⚠ Sensitive files — do NOT open or quote their contents")
    if info["sensitive"]:
        for s in info["sensitive"]:
            w(f"- `{s}`")
    else:
        w("- none detected")
    w("")

    if info["sensitive_code"]:
        w("## Source files with sensitive-sounding names — read the logic if needed, never quote literal secrets")
        for s_ in info["sensitive_code"]:
            w(f"- `{s_}`")
        w("")

    w("## Languages (files / approx. lines)")
    for lang, n in info["langs"].most_common(12):
        w(f"- {lang}: {n} files, ~{info['lines'].get(lang, 0)} lines")
    w("")
    w("## Frameworks & key libraries detected")
    w("- " + (", ".join(frameworks) if frameworks else "none detected from manifests"))
    w("")
    w("## Manifests & config files")
    for m in info["manifests"]:
        w(f"- `{m}`")
    w("")
    if info["packages"]:
        w("## Package metadata & scripts")
        for p in info["packages"]:
            w(f"### `{p['file']}` — {p.get('name') or ''} {p.get('version') or ''}")
            if p.get("description"):
                w(f"Description: {p['description']}")
            if p.get("engines"):
                w(f"Engines: {p['engines']}")
            if p.get("license"):
                w(f"License: {p['license']}")
            for k, v in (p.get("scripts") or {}).items():
                w(f"- `{k}`: `{v}`")
            w("")
    if info["py_scripts"]:
        w("## Python console scripts")
        for s in info["py_scripts"]:
            w(f"- `{s}`")
        w("")
    if info["make_targets"]:
        w("## Makefile targets")
        w("- " + ", ".join(f"`{t}`" for t in info["make_targets"]))
        w("")
    w("## Dependencies (" + str(len(info["deps"])) + ")")
    deps = sorted(info["deps"].items())
    w(", ".join(f"{d}{(' ' + v) if v else ''}" for d, v in deps[:120]) + (" …" if len(deps) > 120 else ""))
    w("")
    w("## Entry point candidates")
    for e in info["entry_points"][:30] or ["none found"]:
        w(f"- `{e}`")
    w("")
    w("## Environment variables (name → where used). Values are never read.")
    if info["env"]:
        for k in sorted(info["env"]):
            locs = sorted(info["env"][k])
            w(f"- `{k}` — {', '.join(locs[:4])}{' …' if len(locs) > 4 else ''}")
    else:
        w("- none detected")
    w("")
    w(f"## HTTP routes detected ({len(info['routes'])}) — heuristic, verify in code")
    seen = set()
    for method, p, loc in info["routes"][:300]:
        key = (method, p)
        if key in seen:
            continue
        seen.add(key)
        w(f"- `{method} {p}` — {loc}")
    if not info["routes"]:
        w("- none detected")
    w("")
    w(f"## UI screens / views ({len(info['ui'])}) — candidates for the user manual")
    for u in info["ui"][:150]:
        w(f"- `{u}`")
    if len(info["ui"]) > 150:
        w(f"- … {len(info['ui']) - 150} more")
    w("")
    if info["ui_routes"]:
        w(f"## Client-side routes ({len(info['ui_routes'])}) — screens the user navigates to")
        for path_, loc in sorted(info["ui_routes"])[:150]:
            w(f"- `{path_}` — `{loc}`")
        w("")
    if info["roles"]:
        w("## Role / permission names seen in code")
        w("- " + ", ".join(sorted(info["roles"])))
        w("")
    if info["messages"]:
        w("## User-facing messages seen in code (sample) — useful for troubleshooting tables")
        for m in sorted(info["messages"])[:60]:
            w(f"- \"{m}\"")
        w("")
    if info["perm_checks"]:
        w(f"## Permission checks ({len(info['perm_checks'])}) — where the code decides who can do what; base for the roles matrix")
        w("Heuristic: verify each line. A check that only exists in the front end is not protection.")
        for c in info["perm_checks"]:
            w(f"- `{c}`")
        w("")
    w(f"## Data models / tables ({len(info['models'])})")
    for name, kind, loc in info["models"][:200]:
        w(f"- {name} ({kind}) — `{loc}`")
    if not info["models"]:
        w("- none detected")
    w("")
    if info["migrations"]:
        w("## Migration folders")
        for m in sorted(info["migrations"]):
            w(f"- `{m}`")
        w("")
    if info["jobs"]:
        w("## Scheduled / background job candidates")
        for j in info["jobs"][:30]:
            w(f"- `{j}`")
        w("")
    w("## Existing documentation")
    for d in info["docs"] or ["none"]:
        w(f"- `{d}`")
    w("")
    test_rx = re.compile(r"\.(test|spec)\.\w+$|_test\.(py|go)$|(^|/)test_[^/]*\.py$|(Tests?|Spec)\.(cs|java|kt)$")
    test_files = [t for t in info["tests"] if test_rx.search(t)]
    helpers = [t for t in info["tests"] if t not in test_files]
    w(f"## Tests ({len(test_files)} test files, {len(helpers)} helpers) — the test plan lists every test file")
    for t in test_files:
        w(f"- `{t}`")
    if helpers:
        w("Helpers and fixtures: " + ", ".join(f"`{h}`" for h in helpers[:20]))
    w("")
    w("## CI / deployment")
    for c in info["ci"] or ["no CI config found"]:
        w(f"- `{c}`")
    w("")
    w("## Directory tree")
    w("```")
    out.extend(tree(root, args.max_depth))
    w("```")

    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(out))

    if args.json:
        dump = {k: (sorted(v) if isinstance(v, set) else v) for k, v in info.items() if k != "rel"}
        dump["env"] = {k: sorted(v) for k, v in info["env"].items()}
        dump["langs"] = dict(info["langs"])
        dump["lines"] = dict(info["lines"])
        dump["frameworks"] = frameworks
        Path(args.json).write_text(json.dumps(dump, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
