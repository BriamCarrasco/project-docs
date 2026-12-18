"""Flutter / Dart: pubspec.yaml (SDK, dependencies, the flutter: section), platforms and how each is built, routes
(GoRouter with nesting, ShellRoute, Navigator), screens, Riverpod providers by kind, Drift tables with keys and
constraints, gen-l10n and ARB key parity, native code (FFI, platform channels), Android/iOS manifests and tests.

Screens are the widgets a route builds; without routes, public classes named *Screen/*Page. Private widgets (`_X`)
are never screens. Generated code (*.g.dart, app_localizations*.dart…) is skipped."""
from __future__ import annotations

import json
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
    "flutter_launcher_icons": "release: launcher icons", "flutter_native_splash": "release: native splash",
    "pdfrx": "documents: pdfrx (bundles PDFium native binaries)", "ffmpeg_kit_flutter": "media: FFmpeg (native binaries)",
    "ffi": "native: dart:ffi helpers", "firebase_core": "cloud: Firebase", "google_sign_in": "auth: Google Sign-In",
    "googleapis": "cloud: Google APIs", "url_launcher": "platform: url_launcher", "file_picker": "files: file_picker",
}
WIDGET_RE = re.compile(r"class\s+(\w+)\s+extends\s+(StatelessWidget|StatefulWidget|ConsumerWidget|ConsumerStatefulWidget|"
                       r"HookConsumerWidget|HookWidget)\b")
ROUTE_CALL_RE = re.compile(r"\b(GoRoute|ShellRoute|StatefulShellRoute(?:\.indexedStack)?|StatefulShellBranch)\s*\(")
NAMED_ROUTE_RE = re.compile(r"(?:pushNamed|pushReplacementNamed|popAndPushNamed)\([^,]*,\s*['\"](/[^'\"]*)['\"]|"
                            r"['\"](/[\w/:\-]*)['\"]\s*:\s*\(\s*\w*\s*\)\s*=>\s*(?:const\s+)?(\w+)?")
DRIFT_TABLE_RE = re.compile(r"class\s+(\w+)\s+extends\s+Table\b")
DRIFT_COL_RE = re.compile(r"(\w+Column)\s+get\s+(\w+)\s*=>\s*([^;]*);", re.S)
DRIFT_DB_RE = re.compile(r"@DriftDatabase\(([^)]*)\)", re.S)
SCHEMA_VERSION_RE = re.compile(r"schemaVersion\s*=>\s*(\d+)|int\s+get\s+schemaVersion\s*=>\s*(\d+)")
# A test is declared with a description written as text: test('…'), testWidgets("…"). `test(pixel)` is a local function.
UNIT_TEST_RE = re.compile(r"(?<![\w.])test\(\s*r?['\"]")
WIDGET_TEST_RE = re.compile(r"(?<![\w.])testWidgets\(\s*r?['\"]")
PROVIDER_RE = re.compile(r"final\s+(\w+)\s*=\s*(\w*Provider(?:\.\w+)*)\s*[<(]|"
                         r"@[Rr]iverpod(?:\([^)]*\))?\s+(?:class\s+(\w+)|[\w<>?, ]+?\s+(\w+)\s*\()")
FFI_RE = re.compile(r"DynamicLibrary\.(open|process|executable)\(\s*([^)]*)\)|@Native<")
CHANNEL_RE = re.compile(r"\b(MethodChannel|EventChannel|BasicMessageChannel)\(\s*['\"]([^'\"]+)['\"]")
# `flutter build apk`, or the same passed as a list of arguments: 'build', 'apk' / "build" "windows"
BUILD_RE = re.compile(r"flutter\s+build\s+(apk|appbundle|aab|ipa|ios|web|windows|linux|macos)\b|"
                      r"['\"]build['\"]\s*,?\s*['\"](apk|appbundle|aab|ipa|ios|web|windows|linux|macos)['\"]")
BUILD_PLATFORM = {"apk": "android", "appbundle": "android", "aab": "android", "ipa": "ios", "ios": "ios",
                  "web": "web", "windows": "windows", "linux": "linux", "macos": "macos"}


def applies(ctx: Context) -> bool:
    ok = bool(ctx.by_name("pubspec.yaml"))
    if ok:
        ctx.flags["flutter"] = True   # the generic pass then leaves .dart screens and routes to this scanner
    return ok


def _generated(rel: str) -> bool:
    return bool(re.search(r"\.(g|freezed|gr|mocks|config)\.dart$|(^|/)app_localizations\w*\.dart$|(^|/)generated/", rel))


def _block(text: str, key: str, indent: int = 0) -> list[str]:
    """Lines of the YAML block `key:` at that indentation (its children), comments and blank lines removed."""
    out, inside = [], False
    for line in text.splitlines():
        bare = re.sub(r"\s+#.*$", "", line.rstrip())
        if not bare.strip() or bare.lstrip().startswith("#"):
            continue
        ind = len(bare) - len(bare.lstrip())
        if inside:
            if ind <= indent:
                break
            out.append(bare)
        elif ind == indent and bare.strip() == f"{key}:":
            inside = True
    return out


def _dep_block(text: str, section: str, dep: str) -> list[str]:
    """The nested lines of one dependency inside `section:` (e.g. `sdk: flutter`)."""
    out, inside = [], False
    for line in _block(text, section):
        ind = len(line) - len(line.lstrip())
        if ind == 2:
            if inside:
                break
            inside = line.strip() == f"{dep}:"
            continue
        if inside and ind > 2:
            out.append(line.strip())
    return out


def _flutter_section(text: str) -> dict[str, list[str]]:
    sec: dict[str, list[str]] = {"assets": [], "fonts": [], "shaders": [], "other": []}
    cur = None
    for line in _block(text, "flutter"):
        s = line.strip()
        ind = len(line) - len(line.lstrip())
        if ind == 2 and s.endswith(":"):
            cur = s[:-1]
            continue
        if ind == 2 and ":" in s:
            sec["other"].append(s)
            cur = None
            continue
        if cur in ("assets", "shaders") and s.startswith("- "):
            sec[cur].append(s[2:].strip().strip("'\""))
        elif cur == "fonts":
            m = re.match(r"-?\s*family:\s*(.+)", s)
            if m:
                sec["fonts"].append(m.group(1).strip().strip("'\""))
    return sec


def _call_end(text: str, open_paren: int) -> int:
    """Index of the bracket that closes the one at open_paren (strings skipped)."""
    depth, i, n, quote = 0, open_paren, len(text), None
    while i < n:
        c = text[i]
        if quote:
            if c == "\\":
                i += 2
                continue
            if c == quote:
                quote = None
        elif c in "'\"":
            quote = c
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return n


def _own_args(text: str, start: int, end: int, calls) -> str:
    """The text of one route call without the text of the route calls nested in it."""
    out, i = [], start
    for s, e in sorted((c[2], c[3]) for c in calls if c[2] > start and c[3] < end):
        if s < i:
            continue
        out.append(text[i:s])
        i = e + 1
    out.append(text[i:end])
    return "".join(out)


def _routes(text: str):
    """(kind, full path, name, widget, line) for each GoRouter route, with children joined to their parent path."""
    calls = []
    for m in ROUTE_CALL_RE.finditer(text):
        start = m.end() - 1
        calls.append((m.group(1), m.start(), start, _call_end(text, start)))
    results = []
    for kind, pos, start, end in calls:
        parents = [c for c in calls if c[2] < start and c[3] > end and c[0] == "GoRoute"]
        parent = max(parents, key=lambda c: c[2]) if parents else None
        own = _own_args(text, start, end, calls)
        path = re.search(r"\bpath:\s*['\"]([^'\"]*)['\"]", own)
        name = re.search(r"\bname:\s*['\"]([^'\"]*)['\"]", own)
        widget = re.search(r"\b(?:builder|pageBuilder)\s*:\s*\([^)]*\)\s*(?:=>|\{.*?return)\s*(?:const\s+)?"
                           r"(?:\w+Page\s*\(\s*(?:key:\s*[^,]+,\s*)?child:\s*(?:const\s+)?)?([A-Z]\w*)", own, re.S)
        results.append({"kind": kind, "pos": pos, "path": path.group(1) if path else None,
                        "name": name.group(1) if name else None, "widget": widget.group(1) if widget else None,
                        "parent": parent[1] if parent else None})
    by_pos = {r["pos"]: r for r in results}

    def full(r) -> str | None:
        if r["path"] is None:
            return None
        if r["path"].startswith("/"):
            return r["path"]
        if r["parent"] is None:
            return "/" + r["path"]
        return (full(by_pos[r["parent"]]) or "").rstrip("/") + "/" + r["path"]

    for r in results:
        yield r["kind"], full(r), r["name"], r["widget"], lineno(text, r["pos"])


def _drift_column(chain: str) -> str:
    flags = []
    if "autoIncrement()" in chain:
        flags.append("PK autoincrement")
    if "nullable()" in chain:
        flags.append("nullable")
    if "unique()" in chain:
        flags.append("unique")
    d = re.search(r"withDefault\(\s*(.*?)\)\s*[.(]", chain + "(")
    if d:
        flags.append("default " + " ".join(d.group(1).split())[:30])
    elif "clientDefault(" in chain:
        flags.append("default (set by the app)")
    ref = re.search(r"references\(\s*(\w+)\s*,\s*#(\w+)(?:[^)]*onDelete:\s*KeyAction\.(\w+))?", chain)
    if ref:
        flags.append(f"FK {ref.group(1)}.{ref.group(2)}" + (f" on delete {ref.group(3)}" if ref.group(3) else ""))
    enum = re.search(r"(?:textEnum|intEnum)<(\w+)>", chain)
    if enum:
        flags.append(f"enum {enum.group(1)}")
    named = re.search(r"named\(\s*['\"](\w+)['\"]", chain)
    if named:
        flags.append(f"column {named.group(1)}")
    return ", ".join(flags)


CI_RE = re.compile(r"^\.github/workflows/|codemagic\.ya?ml$|\.gitlab-ci\.yml$|azure-pipelines\.yml$|bitbucket-pipelines\.yml$")


def _build_evidence(ctx: Context) -> dict[str, dict]:
    """Per platform: what compiles it (a release script or CI job running `flutter build`), which CI job runs that
    script, and what only packages the result (installer, .desktop, AppImage files, MSIX config)."""
    ev: dict[str, dict] = {}

    def slot(plat: str) -> dict:
        return ev.setdefault(plat, {"build": set(), "ci": {}, "package": set()})

    for rel in ctx.files:
        low = rel.lower()
        if CI_RE.search(low) or re.search(r"(^|/)(scripts?|tools)/|(^|/)fastlane/", low):
            for m in BUILD_RE.finditer(ctx.read(rel) or ""):
                slot(BUILD_PLATFORM[m.group(1) or m.group(2)])["build"].add(rel)
        if re.search(r"\.(iss|nsi|wxs)$", low):
            slot("windows")["package"].add(rel)
        if re.search(r"(^|/)linux/packaging/|\.desktop$|appimagebuilder|snapcraft\.ya?ml$|flatpak", low):
            slot("linux")["package"].add(rel)
    # A CI job that runs a release script builds what that script builds.
    for wf in [f for f in ctx.files if CI_RE.search(f.lower())]:
        text = (ctx.read(wf) or "").replace("./", "")
        for plat, e in ev.items():
            for script in list(e["build"]):
                if script != wf and not CI_RE.search(script.lower()) and script in text:
                    ln = lineno(text, text.find(script))
                    e["ci"].setdefault(script, []).append(f"{wf}:{ln}")
    return ev


def _platform_note(e: dict | None) -> str:
    if not e or not (e["build"] or e["package"]):
        return "folder present; no build script, installer or CI job found for it"
    parts = []
    if e["build"]:
        parts.append("built by: " + ", ".join(
            s + (f" (run by {', '.join(e['ci'][s])})" if s in e["ci"] else "") for s in sorted(e["build"])))
    else:
        parts.append("no build script or CI job found (only packaging)")
    if e["package"]:
        folders: dict[str, int] = {}
        for p in e["package"]:
            key = p.rsplit("/", 1)[0] + "/" if re.search(r"(^|/)packaging/", p) else p
            folders[key] = folders.get(key, 0) + 1
        parts.append("packaged by: " + ", ".join(k + (f" ({n} file{'s' if n != 1 else ''})" if k.endswith("/") else "") for k, n in sorted(folders.items())))
    return "; ".join(parts)


def _scan_pubspec(ctx: Context, pub: str, build_ev: dict[str, dict]) -> list[Finding]:
    out = []
    base = pub.rsplit("/", 1)[0] if "/" in pub else ""
    mod = base
    text = ctx.read(pub)
    y = simple_yaml_sections(text)
    name = (y.get("name") or {}).get("__value__", "")
    version = (y.get("version") or {}).get("__value__", "")
    env = y.get("environment", {})
    is_flutter = "flutter" in y.get("dependencies", {}) or "flutter" in y
    out.append(Finding("stack", "Flutter" if is_flutter else "Dart", pub, status="confirmed", module=mod,
                       notes=f"package {name} {version}".strip() + (f"; Dart SDK {env['sdk']}" if env.get("sdk") else "")
                       + (f"; Flutter {env['flutter']}" if env.get("flutter") else ""), scanner=NAME))
    for section, kind in (("dependencies", "runtime"), ("dev_dependencies", "dev"), ("dependency_overrides", "override")):
        for dep, ver in (y.get(section) or {}).items():
            if dep == "__value__":
                continue
            spec = ver or "; ".join(_dep_block(text, section, dep)) or "nested"
            out.append(Finding("dependency", dep, pub, lineno(text, text.find(f"\n  {dep}:")) if f"\n  {dep}:" in text else None,
                               "confirmed", mod, f"{kind} {spec}", NAME))
            if dep in NOTABLE:
                out.append(Finding("stack", NOTABLE[dep], pub, status="confirmed", module=mod, notes=f"dependency {dep}", scanner=NAME))
    fsec = _flutter_section(text)
    for key in ("assets", "fonts", "shaders"):
        if fsec[key]:
            out.append(Finding("asset", key, pub, status="confirmed", module=mod, notes=", ".join(fsec[key][:20]), scanner=NAME))
    for tool in ("flutter_launcher_icons", "flutter_native_splash", "msix_config", "flutter_icons"):
        m = re.search(rf"^{tool}:", text, re.M)
        if m:
            out.append(Finding("release", f"{tool} configuration", pub, lineno(text, m.start()), "confirmed", mod,
                               "section in pubspec.yaml", NAME))
            if tool == "msix_config":
                build_ev.setdefault("windows", {"build": set(), "ci": {}, "package": set()})["package"].add(pub + " (msix_config)")
    gen = any(ln.strip() == "generate: true" for ln in _block(text, "flutter"))
    l10n_files = [f for f in ctx.by_name("l10n.yaml") if not base or f.startswith(base + "/")]
    if gen or l10n_files:
        notes = ["flutter: generate: true"] if gen else []
        for lf in l10n_files:
            lt = ctx.read(lf)
            for key in ("arb-dir", "template-arb-file", "output-localization-file"):
                m = re.search(rf"^{key}:\s*(.+)$", lt, re.M)
                if m:
                    notes.append(f"{key} {m.group(1).strip()}")
        out.append(Finding("i18n", "Flutter gen-l10n", l10n_files[0] if l10n_files else pub, status="confirmed", module=mod,
                           notes="; ".join(notes), scanner=NAME))
    for plat in ("android", "ios", "web", "windows", "linux", "macos"):
        folder = f"{base}/{plat}" if base else plat
        if any(f.startswith(folder + "/") for f in ctx.files):
            out.append(Finding("platform", plat, folder + "/", status="confirmed", module=mod,
                               notes=_platform_note(build_ev.get(plat)), scanner=NAME))
        elif is_flutter:
            out.append(Finding("platform", plat, pub, status="confirmed", module=mod,
                               notes=f"no {plat}/ folder: not a target of this app", scanner=NAME))
    return out


def _scan_arb(ctx: Context) -> list[Finding]:
    out, keys = [], {}
    for arb in ctx.by_ext(".arb"):
        try:
            keys[arb] = {k for k in json.loads(ctx.read(arb) or "{}") if not k.startswith("@")}
        except json.JSONDecodeError:
            out.append(Finding("i18n", arb.rsplit("/", 1)[-1], arb, status="unsupported", module=ctx.module_of(arb),
                               notes="ARB file is not valid JSON", scanner=NAME))
    if not keys:
        return out
    declared = []
    for lf in ctx.by_name("l10n.yaml"):
        m = re.search(r"^template-arb-file:\s*(\S+)", ctx.read(lf) or "", re.M)
        if m:
            declared.append(m.group(1))
    template = next((a for a in keys if any(a.endswith("/" + d) or a == d for d in declared)), None) \
        or max(keys, key=lambda a: len(keys[a]))
    for arb, ks in keys.items():
        if arb == template:
            note = f"{len(ks)} keys (template)"
        else:
            missing, extra = keys[template] - ks, ks - keys[template]
            note = f"{len(ks)} keys; " + ("same keys as the template" if not missing and not extra else
                                         f"missing {len(missing)} of the template" + (f" (e.g. {sorted(missing)[0]})" if missing else "")
                                         + (f"; {len(extra)} not in the template" if extra else ""))
        out.append(Finding("i18n", arb.rsplit("/", 1)[-1], arb, status="confirmed", module=ctx.module_of(arb), notes=note, scanner=NAME))
    return out


def _scan_platform_manifests(ctx: Context) -> list[Finding]:
    out = []
    for man in ctx.by_name("AndroidManifest.xml"):
        if "/src/main/" not in man:
            continue
        t = ctx.read(man)
        mod = ctx.module_of(man)
        for m in re.finditer(r"<uses-permission(?:-sdk-\d+)?\s+android:name=\"([^\"]+)\"", t):
            out.append(Finding("device_permission", f"android {m.group(1).rsplit('.', 1)[-1]}", man, lineno(t, m.start()), "confirmed",
                               mod, m.group(1), NAME))
        for m in re.finditer(r"<intent-filter.*?</intent-filter>", t, re.S):
            acts = re.findall(r"<action\s+android:name=\"([^\"]+)\"", m.group(0))
            data = re.findall(r"android:(mimeType|scheme|host|pathPattern)=\"([^\"]+)\"", m.group(0))
            if acts == ["android.intent.action.MAIN"]:
                if "LAUNCHER" in m.group(0):
                    out.append(Finding("integration", "intent filter MAIN/LAUNCHER", man, lineno(t, m.start()), "confirmed", mod,
                                       "the activity that opens from the launcher icon", NAME))
            elif acts:
                out.append(Finding("integration", "intent filter " + ", ".join(a.rsplit(".", 1)[-1] for a in acts), man,
                                   lineno(t, m.start()), "confirmed", mod, "; ".join(f"{k} {v}" for k, v in data[:6]) or "no data filter", NAME))
        q = re.search(r"<queries>(.*?)</queries>", t, re.S)
        if q:
            out.append(Finding("integration", "package visibility <queries>", man, lineno(t, q.start()), "confirmed", mod,
                               " ".join(re.findall(r"android:name=\"([^\"]+)\"", q.group(1)))[:160], NAME))
    for plist in ctx.by_name("Info.plist"):
        t = ctx.read(plist)
        for m in re.finditer(r"<key>(NS\w+UsageDescription)</key>", t):
            out.append(Finding("device_permission", f"ios {m.group(1)}", plist, lineno(t, m.start()), "confirmed", ctx.module_of(plist),
                               "usage description shown to the user", NAME))
    for rel in ctx.by_ext(".kt", ".java", ".swift", ".cc", ".cpp"):
        if not re.match(r"(.*/)?(android|ios|macos|windows|linux)/", rel):
            continue
        t = ctx.read(rel) or ""
        for m in re.finditer(r"(MethodChannel|EventChannel|FlutterMethodChannel|FlutterEventChannel)\s*\([^\"']*[\"']([^\"']+)[\"']", t):
            out.append(Finding("integration", f"platform channel {m.group(2)} (native side)", rel, lineno(t, m.start()), "heuristic",
                               ctx.module_of(rel), m.group(1), NAME))
    return out


def scan(ctx: Context) -> list[Finding]:
    build_ev = _build_evidence(ctx)
    out: list[Finding] = []
    for pub in ctx.by_name("pubspec.yaml"):
        out += _scan_pubspec(ctx, pub, build_ev)
    out += _scan_arb(ctx)
    out += _scan_platform_manifests(ctx)

    route_widgets: dict[str, list[str]] = {}
    widget_classes: list[tuple[str, str, str, int, str]] = []
    sources: dict[str, str] = {}
    wrappers = _test_wrappers(ctx)
    for rel in ctx.by_ext(".dart"):
        if _generated(rel):
            continue
        text = ctx.read(rel)
        if not text:
            continue
        mod = ctx.module_of(rel)
        if is_test_path(rel):
            unit, widget = _count_tests(rel, text, wrappers)
            kind = ("integration/performance" if re.search(r"(^|/)integration_test/", rel) else
                    "driver" if re.search(r"(^|/)test_driver/", rel) else
                    "helper" if not unit and not widget else
                    "widget" if not unit else "unit" if not widget else "unit + widget")
            out.append(Finding("test", rel, rel, status="confirmed", module=mod,
                               notes=f"{kind}: {unit + widget} test(s)" + (f" ({unit} unit, {widget} widget)" if unit and widget else ""),
                               scanner=NAME))
            continue
        sources[rel] = text
        for m in WIDGET_RE.finditer(text):
            widget_classes.append((m.group(1), m.group(2), rel, lineno(text, m.start()), mod))
        for kind, path, rname, widget, ln in _routes(text):
            if widget:
                route_widgets.setdefault(widget, []).append(path or f"{kind} (layout)")
            if kind == "StatefulShellBranch":
                continue
            if path is None:
                out.append(Finding("ui_route", f"{kind} (layout)", rel, ln, "heuristic", mod,
                                   f"wraps its child routes in {widget}" if widget else "wraps its child routes", NAME))
                continue
            note = "GoRoute" + (f" name '{rname}'" if rname else "") + (f" → {widget}" if widget else "")
            out.append(Finding("ui_route", path, rel, ln, "heuristic", mod, note, NAME))
        for m in NAMED_ROUTE_RE.finditer(text):
            if m.group(3):
                route_widgets.setdefault(m.group(3), []).append(m.group(1) or m.group(2))
            out.append(Finding("ui_route", m.group(1) or m.group(2), rel, lineno(text, m.start()), "heuristic", mod,
                               "Navigator named route" + (f" → {m.group(3)}" if m.group(3) else ""), NAME))
        for m in DRIFT_TABLE_RE.finditer(text):
            end = text.find("\n}", m.end())
            body = text[m.end(): end if end != -1 else len(text)]
            cols = []
            for c in DRIFT_COL_RE.finditer(body):
                flags = _drift_column(c.group(3))
                cols.append(f"{c.group(2)} ({c.group(1).replace('Column', '')}{', ' + flags if flags else ''})")
            pk = re.search(r"primaryKey\s*=>\s*\{([^}]*)\}", body)
            uniq = re.search(r"uniqueKeys\s*=>\s*\[(.*?)\];", body, re.S)
            tname = re.search(r"tableName\s*=>\s*['\"](\w+)['\"]", body)
            extra = (f"; primary key ({' '.join(pk.group(1).split())})" if pk else "") + \
                    (f"; unique {' '.join(uniq.group(1).split())[:80]}" if uniq else "") + \
                    (f"; SQL table {tname.group(1)}" if tname else "")
            out.append(Finding("model", m.group(1), rel, lineno(text, m.start()), "heuristic", mod,
                               "Drift table: " + ("; ".join(cols[:40]) or "columns not found") + extra, NAME))
        for m in DRIFT_DB_RE.finditer(text):
            out.append(Finding("other", "DriftDatabase", rel, lineno(text, m.start()), "heuristic", mod, " ".join(m.group(1).split())[:160], NAME))
        for m in SCHEMA_VERSION_RE.finditer(text):
            out.append(Finding("migration", f"schemaVersion {m.group(1) or m.group(2)}", rel, lineno(text, m.start()), "heuristic", mod,
                               "Drift schema version (migrations in MigrationStrategy)", NAME))
        for m in PROVIDER_RE.finditer(text):
            if m.group(1):
                ident, kind = m.group(1), m.group(2)
            else:
                ident, kind = m.group(3) or m.group(4), "@riverpod " + ("class (Notifier)" if m.group(3) else "function")
            out.append(Finding("provider", ident, rel, lineno(text, m.start()), "heuristic", mod, f"Riverpod {kind}", NAME))
        for m in FFI_RE.finditer(text):
            what = f"DynamicLibrary.{m.group(1)}({' '.join(m.group(2).split())[:60]})" if m.group(1) else "@Native binding"
            out.append(Finding("native", what, rel, lineno(text, m.start()), "heuristic", mod, "dart:ffi: native code loaded at run time", NAME))
        for m in CHANNEL_RE.finditer(text):
            out.append(Finding("integration", f"platform channel {m.group(2)}", rel, lineno(text, m.start()), "heuristic", mod,
                               f"{m.group(1)} (Dart side)", NAME))

    has_routes = bool(route_widgets)
    owners: dict[str, list[tuple[int, str]]] = {}       # file -> [(offset, widget class)] to find who builds a screen
    for rel_, text_ in sources.items():
        owners[rel_] = [(m.start(), m.group(1)) for m in WIDGET_RE.finditer(text_)]
    for cls, base_cls, rel, ln, mod in widget_classes:
        if cls.startswith("_"):
            continue    # private widgets are parts of a screen, never a screen
        if cls in route_widgets:
            out.append(Finding("screen", cls, rel, ln, "heuristic", mod, f"{base_cls}; built by route " + ", ".join(sorted(set(route_widgets[cls]))[:3]), NAME))
        elif re.search(r"(Screen|Pantalla)$", cls) or (not has_routes and re.search(r"(Page|Pagina|Vista)$", cls)):
            out.append(Finding("screen", cls, rel, ln, "heuristic", mod, f"{base_cls}; by name; " + _built_by(cls, sources, owners), NAME))
    return out


def _built_by(cls: str, sources: dict[str, str], owners: dict[str, list[tuple[int, str]]]) -> str:
    """Which widgets create `cls` (e.g. ReaderEntry builds ReaderScreen), so the manual knows how the user gets there."""
    makers = []
    for rel, text in sources.items():
        for m in re.finditer(rf"(?<![\w.]){cls}\s*\(", text):
            before = [name for pos, name in owners.get(rel, []) if pos < m.start()]
            maker = before[-1] if before else None
            if maker and maker != cls:
                makers.append(f"{maker} ({rel}:{lineno(text, m.start())})")
            elif not maker:
                makers.append(f"{rel}:{lineno(text, m.start())}")
    makers = sorted(set(makers))
    return ("built by " + ", ".join(makers[:3])) if makers else "no route or widget found that builds it"


def _top_level_functions(text: str):
    """(name, parameters, body) of each top-level function declared at column 0: `void f(...) { … }` or `T f(...) => …;`.
    The body ends at its own closing brace, or at the `;` of an arrow function, never at the next declaration."""
    for m in re.finditer(r"^(?:[A-Za-z_][\w<>?, ]*\s+)?([a-zA-Z_]\w*)\s*(?:<[^>]*>)?\s*\(", text, re.M):
        if m.group(1) in ("main", "if", "for", "while", "switch", "return", "class", "import", "export", "part"):
            continue
        close = _call_end(text, m.end() - 1)
        rest = text[close + 1:]
        lead = re.match(r"\s*(?:async\*?|sync\*)?\s*", rest)
        k = close + 1 + lead.end()
        if text.startswith("=>", k):
            end = text.find(";", k)
            body = text[k: end if end != -1 else len(text)]
        elif text.startswith("{", k):
            body = text[k: _call_end(text, k) + 1]
        else:
            continue                        # a call or a declaration without body, not a function definition
        yield m.group(1), text[m.end(): close], body


def _test_wrappers(ctx: Context) -> dict[tuple[str, str], str]:
    """Helpers in test code that declare a test themselves, e.g. `void readerTest(String description, …) {
    testWidgets(description, …) }`: they must pass one of their own parameters as the test description.
    Key (name, file); private names (`_x`) only count in their own file, as in Dart."""
    found = {}
    for rel in ctx.by_ext(".dart"):
        if not is_test_path(rel) or _generated(rel):
            continue
        for name, params, body in _top_level_functions(ctx.read(rel) or ""):
            pnames = set(re.findall(r"(\w+)\s*(?=[,)=}\]]|$)", params))
            for m in re.finditer(r"(?<![\w.])(testWidgets|test)\(\s*(\w+)\s*[,)]", body):
                if m.group(2) in pnames:
                    found[(name, rel)] = "widget" if m.group(1) == "testWidgets" else "unit"
                    break
    return found


def _count_tests(rel: str, text: str, wrappers: dict[tuple[str, str], str]) -> tuple[int, int]:
    unit, widget = len(UNIT_TEST_RE.findall(text)), len(WIDGET_TEST_RE.findall(text))
    for (name, where), kind in wrappers.items():
        if name.startswith("_") and where != rel:
            continue                       # private to the file that defines it
        calls = len(re.findall(rf"(?<![\w.]){re.escape(name)}\(\s*r?['\"]", text))   # calls with a text description
        if kind == "widget":
            widget += max(calls, 0)
        else:
            unit += max(calls, 0)
    return unit, widget
