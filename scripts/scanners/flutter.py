"""Flutter / Dart: pubspec.yaml (SDK, dependencies), platforms, Riverpod, Drift/SQLite, routes, screens, ARB, tests."""
from __future__ import annotations

import re

from .base import Context, Finding, is_test_path, lineno, simple_yaml_sections

NAME = "flutter"
NOTABLE = {
    "flutter_riverpod": "state: Riverpod", "riverpod": "state: Riverpod", "hooks_riverpod": "state: Riverpod",
    "riverpod_annotation": "state: Riverpod (codegen)", "provider": "state: Provider", "flutter_bloc": "state: BLoC",
    "get": "state/navigation: GetX", "drift": "database: Drift (SQLite)", "sqflite": "database: sqflite (SQLite)",
    "sqlite3": "database: sqlite3", "sqlite3_flutter_libs": "database: SQLite native libs", "isar": "database: Isar",
    "hive": "storage: Hive", "shared_preferences": "storage: shared_preferences", "go_router": "navigation: GoRouter",
    "auto_route": "navigation: auto_route", "dio": "http: Dio", "http": "http: package:http",
    "flutter_localizations": "i18n: flutter_localizations", "intl": "i18n: intl", "path_provider": "files: path_provider",
    "window_manager": "desktop: window_manager", "msix": "release: MSIX packaging", "flutter_secure_storage": "secrets: secure storage",
}
SCREEN_RE = re.compile(r"class\s+(\w+)\s+extends\s+(StatelessWidget|StatefulWidget|ConsumerWidget|ConsumerStatefulWidget|HookConsumerWidget|HookWidget)\b")
GOROUTE_RE = re.compile(r"GoRoute\(\s*(?:[^)]*?\s)?path:\s*['\"]([^'\"]+)['\"]", re.S)
NAMED_ROUTE_RE = re.compile(r"(?:pushNamed|pushReplacementNamed|popAndPushNamed)\([^,]*,\s*['\"](/[^'\"]*)['\"]|['\"](/[\w/:\-]*)['\"]\s*:\s*\(\s*\w*\s*\)\s*=>")
DRIFT_TABLE_RE = re.compile(r"class\s+(\w+)\s+extends\s+Table\b")
DRIFT_COL_RE = re.compile(r"(\w+Column)\s+get\s+(\w+)\s*=>")
DRIFT_DB_RE = re.compile(r"@DriftDatabase\(([^)]*)\)", re.S)
SCHEMA_VERSION_RE = re.compile(r"schemaVersion\s*=>\s*(\d+)|int\s+get\s+schemaVersion\s*=>\s*(\d+)")
TEST_CALL_RE = re.compile(r"\b(?:test|testWidgets)\(")
PROVIDER_RE = re.compile(r"final\s+(\w+)\s*=\s*(\w*Provider)(?:\.\w+)*\s*[<(]|@riverpod\s+(?:class\s+(\w+)|[\w<>?]+\s+(\w+)\s*\()")


def applies(ctx: Context) -> bool:
    return bool(ctx.by_name("pubspec.yaml"))


def scan(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    for pub in ctx.by_name("pubspec.yaml"):
        base = pub.rsplit("/", 1)[0] if "/" in pub else ""
        mod = base
        text = ctx.read(pub)
        y = simple_yaml_sections(text)
        name = (y.get("name") or {}).get("__value__", "")
        version = (y.get("version") or {}).get("__value__", "")
        env = y.get("environment", {})
        deps = y.get("dependencies", {})
        is_flutter = "flutter" in deps or "flutter" in y
        out.append(Finding("stack", "Flutter" if is_flutter else "Dart", pub, status="confirmed", module=mod,
                           notes=f"package {name} {version}".strip() + (f"; Dart SDK {env['sdk']}" if env.get("sdk") else "")
                           + (f"; Flutter {env['flutter']}" if env.get("flutter") else ""), scanner=NAME))
        for section, kind in (("dependencies", "runtime"), ("dev_dependencies", "dev"), ("dependency_overrides", "override")):
            for dep, ver in (y.get(section) or {}).items():
                if dep == "__value__":
                    continue
                out.append(Finding("dependency", dep, pub, lineno(text, text.find(f"\n  {dep}:")) if f"\n  {dep}:" in text else None,
                                   "confirmed", mod, f"{kind} {ver or '(nested: sdk/git/path)'}", NAME))
                if dep in NOTABLE:
                    out.append(Finding("stack", NOTABLE[dep], pub, status="confirmed", module=mod, notes=f"dependency {dep}", scanner=NAME))
        if (y.get("flutter") or {}).get("generate") == "true" or ctx.by_name("l10n.yaml"):
            out.append(Finding("i18n", "Flutter gen-l10n", pub, status="confirmed", module=mod, notes="flutter: generate: true / l10n.yaml", scanner=NAME))
        for plat in ("android", "ios", "web", "windows", "linux", "macos"):
            folder = f"{base}/{plat}" if base else plat
            if any(f.startswith(folder + "/") for f in ctx.files):
                out.append(Finding("platform", plat, folder + "/", status="confirmed", module=mod, notes="platform folder present", scanner=NAME))
    for arb in ctx.by_ext(".arb"):
        out.append(Finding("i18n", arb.rsplit("/", 1)[-1], arb, status="confirmed", module=ctx.module_of(arb), notes="ARB translations", scanner=NAME))
    for rel in ctx.by_ext(".dart"):
        if rel.endswith((".g.dart", ".freezed.dart")):
            continue
        text = ctx.read(rel)
        if not text:
            continue
        mod = ctx.module_of(rel)
        if is_test_path(rel):
            n_tests = len(TEST_CALL_RE.findall(text))
            out.append(Finding("test", rel, rel, status="confirmed", module=mod, notes=f"{n_tests} test(s)", scanner=NAME))
            continue
        for m in SCREEN_RE.finditer(text):
            if re.search(r"(Screen|Page|View|Pantalla|Vista)$", m.group(1)):
                out.append(Finding("screen", m.group(1), rel, lineno(text, m.start()), "heuristic", mod, m.group(2), NAME))
        for m in GOROUTE_RE.finditer(text):
            out.append(Finding("ui_route", m.group(1), rel, lineno(text, m.start()), "heuristic", mod, "GoRoute", NAME))
        for m in NAMED_ROUTE_RE.finditer(text):
            out.append(Finding("ui_route", m.group(1) or m.group(2), rel, lineno(text, m.start()), "heuristic", mod, "Navigator named route", NAME))
        for m in DRIFT_TABLE_RE.finditer(text):
            body = text[m.end(): text.find("\n}", m.end()) if "\n}" in text[m.end():] else len(text)]
            cols = [f"{c.group(2)} ({c.group(1)})" for c in DRIFT_COL_RE.finditer(body)]
            out.append(Finding("model", m.group(1), rel, lineno(text, m.start()), "heuristic", mod,
                               "Drift table: " + (", ".join(cols[:30]) or "columns not found"), NAME))
        for m in DRIFT_DB_RE.finditer(text):
            out.append(Finding("other", "DriftDatabase", rel, lineno(text, m.start()), "heuristic", mod, " ".join(m.group(1).split())[:160], NAME))
        for m in SCHEMA_VERSION_RE.finditer(text):
            out.append(Finding("migration", f"schemaVersion {m.group(1) or m.group(2)}", rel, lineno(text, m.start()), "heuristic", mod,
                               "Drift schema version (migrations in MigrationStrategy)", NAME))
        for m in PROVIDER_RE.finditer(text):
            ident = next(g for g in m.groups() if g)
            out.append(Finding("other", f"provider {ident}", rel, lineno(text, m.start()), "heuristic", mod, "Riverpod provider", NAME))
    return out
