"""scan_project.py: P1-03 stack fixtures, P2-01 contract and compatibility, P1-04 safety."""
from __future__ import annotations

import json
import os
import unittest

from helpers import FAKE_PASSWORD, ProjectCase, git, git_available, run, run_json, snapshot


def findings(data: dict, scanner: str, category: str | None = None) -> list[dict]:
    return [f for f in data["findings"] if f["scanner"] == scanner and (category is None or f["category"] == category)]


ROUTER = """
final router = GoRouter(routes: [
  ShellRoute(
    builder: (context, state, child) => LibraryShell(child: child),
    routes: [
      GoRoute(path: '/library', name: 'library', builder: (context, state) => const LibraryScreen()),
      GoRoute(
        path: '/collections',
        builder: (context, state) => const CollectionsScreen(),
        routes: [
          GoRoute(path: ':id', name: 'collection', builder: (context, state) => CollectionScreen(id: state.pathParameters['id']!)),
        ],
      ),
    ],
  ),
  GoRoute(path: '/settings', builder: (c, s) => const SettingsScreen(), routes: [
    GoRoute(path: 'origin', builder: (c, s) => const OriginScreen()),
  ]),
  GoRoute(path: '/reader/:id', name: 'reader', pageBuilder: (c, s) => NoTransitionPage(child: ReaderEntry(id: s.pathParameters['id']!))),
]);
"""


class FlutterApp(ProjectCase):
    """A fictional Flutter desktop/mobile app with the cases a real-project test found: nested GoRouter routes,
    private widgets, Drift, FFI, platform channels, ARB parity, release scripts, test wrappers and more."""

    def setUp(self):
        super().setUp()
        widgets = "\n".join(f"class {c} extends StatelessWidget {{}}" for c in
                            ("LibraryShell", "LibraryScreen", "CollectionsScreen", "CollectionScreen", "SettingsScreen", "OriginScreen",
                             "ReaderEntry", "EmptyLibraryView", "NativePage", "_LevelView", "_ErrorView"))
        self.files({
            ".gitignore": "lib/curl_lab/\ndesign/\nandroid/key.properties\n",
            "lib/main.dart": "void main() => runApp(const LectorApp());\n",
            "lib/app.dart": "class LectorApp extends StatelessWidget {}\n",
            "pubspec.yaml": ("name: lector\nversion: 0.1.0\nenvironment:\n  sdk: '>=3.5.0 <4.0.0'\n"
                             "dependencies:\n  flutter:\n    sdk: flutter\n  flutter_localizations:\n    sdk: flutter\n"
                             "  flutter_riverpod: ^2.5.1\n  drift: ^2.18.0\n  go_router: ^14.0.0\n  pdfrx: ^2.1.4\n"
                             "dev_dependencies:\n  flutter_test:\n    sdk: flutter\n  drift_dev: ^2.18.0\n"
                             "flutter:\n  generate: true\n  uses-material-design: true\n  assets:\n    - assets/images/\n"
                             "  shaders:\n    - shaders/page_curl.frag\n  fonts:\n    - family: Manrope\n      fonts:\n        - asset: fonts/Manrope.ttf\n"
                             "    - family: Newsreader\n      fonts:\n        - asset: fonts/Newsreader.ttf\n"
                             "flutter_launcher_icons:\n  android: true\n"),
            "l10n.yaml": "arb-dir: lib/l10n\ntemplate-arb-file: app_es.arb\n",
            "lib/l10n/app_es.arb": json.dumps({"@@locale": "es", "abrir": "Abrir", "cerrar": "Cerrar", "@abrir": {}}),
            "lib/l10n/app_en.arb": json.dumps({"@@locale": "en", "abrir": "Open"}),
            "lib/l10n/app_localizations.dart": "// GENERATED\nfinal acronym = 'cron'; const role = 'admin';\n",
            "lib/core/router/app_router.dart": ROUTER,
            "lib/features/library/widgets.dart": widgets,
            "lib/features/reader/native/paginator.dart": "class Paginator { void paginar() {} }\n",
            "lib/features/reader/reader_screen.dart": "class ReaderScreen extends ConsumerStatefulWidget {}\n",
            "lib/features/reader/reader_entry.dart": ("class ReaderEntry extends ConsumerWidget {\n  Widget build(c, ref) {\n"
                                                     "    return ReaderScreen(id: id);\n  }\n}\n"),
            "lib/data/comic/comic_archive.dart": "void w() { throw UnsupportedError('read only archive'); }\n",
            "assets/licenses/pdfium/LICENSE": "BSD", "assets/licenses/libarchive/COPYING.txt": "BSD",
            "assets/fonts/Manrope/OFL.txt": "OFL",
            "linux/runner/main.cc": "int main() {}\n",
            "lib/data/storage/random_source.dart": "import 'dart:ffi';\nfinal lib = DynamicLibrary.open('libc.so.6');\n",
            "lib/data/comic/libarchive.dart": "final a = DynamicLibrary.open(nombreLib());\n",
            "lib/data/library/folder_access.dart": "const canal = MethodChannel('lector/saf');\n",
            "lib/data/epub/epub_document.dart": "// an acronym list\nfinal role = 'doc-pagebreak';\nvoid f() { if (role == 'doc-pagebreak') {} }\n",
            "lib/core/theme/tokens.dart": "const radioBorde = 12.0;\n",
            "lib/perf_probe.dart": "const medir = bool.fromEnvironment('LECTOR_PERF');\nfinal t = Timer.periodic(d, (_) {});\n",
            "lib/state.dart": ("final libros = StreamProvider<List<Libro>>((ref) => ref.watch(repo).libros());\n"
                               "final progreso = FutureProvider.family<double, int>((ref, id) async => 0);\n"
                               "final ajustes = NotifierProvider<Ajustes, Estado>(Ajustes.new);\n"),
            "lib/data/local/tables.dart": (
                "class Books extends Table {\n  IntColumn get id => integer().autoIncrement()();\n"
                "  TextColumn get format => textEnum<BookFormat>()();\n  TextColumn get title => text().nullable()();\n"
                "  IntColumn get pages => integer().withDefault(const Constant(0))();\n}\n"
                "class Bookmarks extends Table {\n  IntColumn get bookId => integer().references(Books, #id, onDelete: KeyAction.cascade)();\n"
                "  IntColumn get page => integer()();\n  @override\n  Set<Column> get primaryKey => {bookId, page};\n}\n"),
            "lib/data/local/app_database.dart": "@DriftDatabase(tables: [Books, Bookmarks])\nclass Db { int get schemaVersion => 20; }\n",
            "lib/curl_lab/experimento.dart": "class CurlLab {}\n",
            "design/maqueta.txt": "x",
            "shaders/page_curl.frag": "void main() {\n}\n",
            "test/data/migration_test.dart": "void main() { test('m', () { db.execute('CREATE TABLE books_old (id INTEGER)'); }); }\n",
            "test/widget_test.dart": "void main() { testWidgets('a', (t) async {}); testWidgets('b', (t) async {}); }\n",
            "test/support/reader_harness.dart": ("class Harness {}\n\nvoid readerTest(String description, Future<void> Function(WidgetTester) body) {\n"
                                                 "  testWidgets(description, (tester) async => body(tester));\n}\n"),
            "test/library/grid_test.dart": ("Book _book(int id) => Book(id: id);\n\nvoid main() {\n  test('a', () { _book(1); _book(2); });\n"
                                            "  testWidgets('b', (t) async { _book(3); });\n  _pump('no es de este archivo');\n}\n"),
            "test/library/pump_test.dart": ("void _pump(String d) {\n  testWidgets(d, (t) async {});\n}\n\n"
                                            "void main() {\n  _pump('uno');\n  _pump('dos');\n}\n"),
            "test/reader/paint_test.dart": ("int contar(bool Function(int) test) {\n  var n = 0;\n  if (test(1)) n++;\n  return n;\n}\n\n"
                                            "void main() {\n  testWidgets('dibuja', (t) async {});\n}\n"),
            "test_driver/perf_driver.dart": "Future<void> main() => integrationDriver();\n",
            "test/reader/reader_screen_test.dart": "void main() {\n  readerTest('a', (t) async {});\n  readerTest('b', (t) async {});\n  test('c', () {});\n}\n",
            "integration_test/perf_test.dart": "void main() { testWidgets('scroll', (t) async {}); }\n",
            "android/app/src/main/AndroidManifest.xml": (
                '<manifest><uses-permission android:name="android.permission.READ_EXTERNAL_STORAGE"/>'
                '<application><activity><intent-filter><action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.LAUNCHER"/></intent-filter>'
                '<intent-filter><action android:name="android.intent.action.VIEW"/><data android:mimeType="application/epub+zip"/></intent-filter>'
                '</activity></application><queries><intent><action android:name="android.intent.action.OPEN_DOCUMENT_TREE"/></intent></queries></manifest>'),
            "android/app/src/main/kotlin/cl/lector/MainActivity.kt": 'MethodChannel(engine.dartExecutor.binaryMessenger, "lector/saf")\n',
            "android/key.properties": "storePassword=x\n",
            "windows/runner/main.cpp": "//", "macos/Runner/AppDelegate.swift": "//",
            "windows/installer/lector.iss": "[Setup]\n", "linux/packaging/lector.desktop": "[Desktop Entry]\n",
            "scripts/release.ps1": "& flutter @('build', 'apk', '--release')\n& flutter build windows\n",
            "scripts/release-linux.sh": "flutter build linux --release\n",
            ".github/workflows/linux.yml": "steps:\n  - run: ./scripts/release-linux.sh\n",
            "AGENTS.md": "# Agentes\n", "ATTRIBUTION.md": "# Créditos\n", "LICENSE": "GPL",
        })
        code, self.data = run_json("scan_project.py", str(self.root))
        self.assertEqual(code, 0)
        self.md = run("scan_project.py", str(self.root)).stdout

    def ids(self, category: str, scanner: str = "flutter") -> set[str]:
        return {f["id"] for f in findings(self.data, scanner, category)}

    def note(self, category: str, ident: str) -> str:
        return next(f["notes"] for f in findings(self.data, "flutter", category) if f["id"] == ident)

    def test_01_storage_folder_in_lib_is_code(self):
        self.assertIn("native", {f["category"] for f in self.data["findings"] if f["source"] == "lib/data/storage/random_source.dart"})

    def test_02_03_screens_are_route_targets_and_public(self):
        screens = self.ids("screen")
        self.assertEqual(screens, {"LibraryShell", "LibraryScreen", "CollectionsScreen", "CollectionScreen", "SettingsScreen",
                                   "OriginScreen", "ReaderEntry", "ReaderScreen"})
        self.assertNotIn("lib/features/reader/native/paginator.dart", self.data["ui"])

    def test_04_routes_nested_named_unique(self):
        routes = [f for f in findings(self.data, "flutter", "ui_route")]
        paths = [f["id"] for f in routes]
        self.assertEqual(sorted(p for p in paths if p.startswith("/")),
                         ["/collections", "/collections/:id", "/library", "/reader/:id", "/settings", "/settings/origin"])
        self.assertEqual(len(self.data["ui_routes"]), len(paths))          # no second copy from the generic pass
        self.assertIn("name 'collection' → CollectionScreen", self.note("ui_route", "/collections/:id"))
        self.assertIn("→ ReaderEntry", self.note("ui_route", "/reader/:id"))
        self.assertIn("LibraryShell", self.note("ui_route", "ShellRoute (layout)"))

    def test_05_06_no_tables_from_tests_no_aria_roles(self):
        models = {m[0] for m in self.data["models"]}
        self.assertNotIn("books_old", models)
        self.assertEqual(self.data["roles"], [])
        self.assertEqual(self.data["perm_checks"], [])

    def test_07_08_no_false_sensitive_or_jobs(self):
        self.assertNotIn("lib/core/theme/tokens.dart", self.data["sensitive_code"])
        self.assertIn("android/key.properties", self.data["sensitive"])
        self.assertEqual(self.data["jobs"], [])

    def test_09_tree_follows_gitignore(self):
        tree = self.md.split("## Directory tree", 1)[1]
        self.assertNotIn("curl_lab", tree)
        self.assertNotIn("design", tree)

    def test_10_sdk_dependency_label(self):
        self.assertEqual(self.note("dependency", "flutter"), "runtime sdk: flutter")

    def test_missing_detections(self):
        self.assertIn("LECTOR_PERF", self.data["env"])
        self.assertIn("Manrope, Newsreader", self.note("asset", "fonts"))
        self.assertIn("shaders/page_curl.frag", self.note("asset", "shaders"))
        self.assertEqual(len(findings(self.data, "flutter", "native")), 2)
        channels = self.ids("integration")
        self.assertTrue({"platform channel lector/saf", "platform channel lector/saf (native side)"} <= channels, channels)
        self.assertIn("intent filter VIEW", channels)
        books = self.note("model", "Books")
        for part in ("PK autoincrement", "enum BookFormat", "nullable", "default const Constant(0)"):
            self.assertIn(part, books)
        self.assertIn("FK Books.id on delete cascade", self.note("model", "Bookmarks"))
        self.assertIn("primary key (bookId, page)", self.note("model", "Bookmarks"))
        kinds = {f["id"]: f["notes"] for f in findings(self.data, "flutter", "provider")}
        self.assertEqual(kinds, {"libros": "Riverpod StreamProvider", "progreso": "Riverpod FutureProvider.family",
                                 "ajustes": "Riverpod NotifierProvider"})
        self.assertEqual(self.note("i18n", "app_es.arb"), "2 keys (template)")
        self.assertIn("missing 1 of the template (e.g. cerrar)", self.note("i18n", "app_en.arb"))
        tests = {f["id"]: f["notes"] for f in findings(self.data, "flutter", "test")}
        self.assertTrue(tests["integration_test/perf_test.dart"].startswith("integration/performance"))
        self.assertTrue(tests["test/widget_test.dart"].startswith("widget: 2"))
        self.assertTrue(tests["test/support/reader_harness.dart"].startswith("helper"), tests)
        self.assertEqual(tests["test/reader/reader_screen_test.dart"], "unit + widget: 3 test(s) (1 unit, 2 widget)")
        self.assertEqual(tests["test/library/grid_test.dart"], "unit + widget: 2 test(s) (1 unit, 1 widget)")   # arrow helper, foreign _pump
        self.assertEqual(tests["test/library/pump_test.dart"], "widget: 2 test(s)")                              # private wrapper, own file
        self.assertEqual(tests["test/reader/paint_test.dart"], "widget: 1 test(s)")                              # test(1) is a local function
        self.assertIn("`test_driver/perf_driver.dart` — integration test driver", self.md)
        self.assertNotIn("perf_driver.dart`, ", self.md.split("Helpers and fixtures:")[-1].split("\n")[0] + ", ")
        self.assertIn("12 tests: 1 integration/performance, 3 unit, 8 widget", self.md)
        self.assertNotIn("## Permission checks", self.md)        # Android/iOS permissions are device access, not user roles
        self.assertIn("android READ_EXTERNAL_STORAGE", {f["id"] for f in findings(self.data, "flutter", "device_permission")})
        self.assertIn("GLSL", self.data["langs"])
        self.assertIn("Inno Setup", self.data["langs"])
        self.assertTrue({"AGENTS.md", "ATTRIBUTION.md", "LICENSE"} <= set(self.data["docs"]))
        self.assertEqual(len(self.data["third_party_licenses"]), 3)
        self.assertFalse([d for d in self.data["docs"] if d.startswith("assets/")])
        self.assertIn("## Third-party licenses (3 files)", self.md)
        self.assertGreater(self.data["lines"]["GLSL"], 0)
        self.assertIn("linux/runner/main.cc", self.data["entry_points"])
        self.assertIn("lib/main.dart", self.data["entry_points"])
        self.assertNotIn("lib/app.dart", self.data["entry_points"])
        self.assertIn("key.properties  (sensitive or data, gitignored", self.md)
        self.assertEqual(self.data["messages"], [])                       # an exception text is not a message for the user
        self.assertIn("intent filter MAIN/LAUNCHER", channels)
        self.assertIn("built by ReaderEntry (lib/features/reader/reader_entry.dart:3)", self.note("screen", "ReaderScreen"))
        self.assertIn("built by route /reader/:id", self.note("screen", "ReaderEntry"))
        self.assertIn("`/collections/:id` — `lib/core/router/app_router.dart:", self.md)
        self.assertIn("GoRoute name 'collection' → CollectionScreen", self.md)
        self.assertIn("`test/widget_test.dart` — widget: 2 test(s)", self.md)
        self.assertTrue({"scripts/release.ps1", "windows/installer/lector.iss", "linux/packaging/lector.desktop"} <= set(self.data["release"]))

    def test_platforms_say_how_they_are_built(self):
        self.assertEqual(self.note("platform", "android"), "built by: scripts/release.ps1")     # 'build', 'apk' as a list
        self.assertEqual(self.note("platform", "windows"), "built by: scripts/release.ps1; packaged by: windows/installer/lector.iss")
        self.assertEqual(self.note("platform", "linux"), "built by: scripts/release-linux.sh (run by .github/workflows/linux.yml:2); "
                                                         "packaged by: linux/packaging/ (1 file)")
        self.assertEqual(self.note("platform", "ios"), "no ios/ folder: not a target of this app")
        self.assertIn("windows/installer/lector.iss", self.note("platform", "windows"))
        self.assertIn("no build script, installer or CI job", self.note("platform", "macos"))


class AmbiguousFolders(ProjectCase):
    def test_rust_src_bin_and_reported_skips(self):
        self.files({"Cargo.toml": '[package]\nname = "x"\n', "src/bin/herramienta.rs": "fn main() {}\n",
                    "storage/logs/app.log": "x", "build/salida.txt": "x", "app/storage/datos.php": "<?php\n"})
        code, data = run_json("scan_project.py", str(self.root))
        self.assertEqual(data["langs"].get("Rust"), 1)          # src/bin/ is code
        reasons = {s["path"]: s["reason"] for s in data["skipped"]}
        self.assertIn("build/", reasons)                        # skipped, and said so
        self.assertIn("storage/logs/", reasons)
        self.assertNotIn("storage/", reasons)                   # storage/ is only skipped in a Laravel project
        self.assertEqual(data["langs"].get("PHP"), 1)           # app/storage/ is inside a source folder: read

    @unittest.skipUnless(git_available(), "git not installed")
    def test_versioned_file_matching_gitignore_is_read(self):
        self.files({".gitignore": "/test_driver/perf_driver.dart\nsalida/\n", "test_driver/perf_driver.dart": "void main() {}\n",
                    "salida/x.txt": "x", "pubspec.yaml": "name: x\n"})
        git(self.root, "init", "-q")
        git(self.root, "add", "-f", "test_driver/perf_driver.dart")
        before = snapshot(self.root)
        code, data = run_json("scan_project.py", str(self.root))
        self.assertIn("test_driver/perf_driver.dart", data["tests"])          # git keeps it, so the inventory does too
        self.assertIn("salida/", {s["path"] for s in data["skipped"]})       # not versioned: still skipped
        self.assertEqual(snapshot(self.root), before)                          # git ls-files is read-only

    def test_laravel_storage_skipped(self):
        self.files({"artisan": "#!/usr/bin/env php\n", "storage/framework/x.php": "<?php\n", "app/Http/Kernel.php": "<?php\n"})
        code, data = run_json("scan_project.py", str(self.root))
        self.assertEqual(data["langs"].get("PHP"), 1)


class PythonScripts(ProjectCase):
    def test_scripts_run_directly_are_entry_points(self):
        main = 'def main():\n    pass\n\n\nif __name__ == "__main__":\n    main()\n'
        self.files({"tools/exportar.py": main, "tools/lib/util.py": "def ayuda():\n    return 1\n",
                    "tests/test_exportar.py": main, "tools/notas.py": "# if __name__ == '__main__': no aplica\n"})
        code, data = run_json("scan_project.py", str(self.root))
        self.assertEqual(code, 0)
        self.assertEqual(data["entry_points"], ["tools/exportar.py"])


class Stacks(ProjectCase):
    def test_flutter(self):
        self.files({
            "pubspec.yaml": ("name: notas\nversion: 1.2.0+3\nenvironment:\n  sdk: '>=3.3.0 <4.0.0'\n  flutter: '>=3.19.0'\n"
                             "dependencies:\n  flutter:\n    sdk: flutter\n  flutter_riverpod: ^2.5.1\n  drift: ^2.18.0\n  go_router: ^14.0.0\n"
                             "dev_dependencies:\n  flutter_test:\n    sdk: flutter\n  build_runner: ^2.4.0\nflutter:\n  generate: true\n"),
            "l10n.yaml": "arb-dir: lib/l10n\n", "lib/l10n/app_es.arb": '{"hola": "Hola"}',
            "lib/main.dart": "final router = GoRouter(routes: [GoRoute(path: '/notas', builder: (c, s) => const NotasScreen())]);\n"
                             "class NotasScreen extends ConsumerWidget {}\nfinal notasProvider = StateNotifierProvider<X, Y>((ref) => X());\n",
            "lib/db.dart": "class Notas extends Table {\n  IntColumn get id => integer().autoIncrement()();\n  TextColumn get titulo => text()();\n}\n"
                           "@DriftDatabase(tables: [Notas])\nclass Db { int get schemaVersion => 3; }\n",
            "windows/runner/main.cpp": "//", "linux/main.cc": "//", "android/app/build.gradle": "//",
            "test/notas_test.dart": "void main() { test('a', () {}); testWidgets('b', (t) async {}); }\n",
        })
        code, data = run_json("scan_project.py", str(self.root))
        self.assertEqual(code, 0)
        self.assertIn("flutter", data["scanners_applied"])
        deps = {f["id"] for f in findings(data, "flutter", "dependency")}
        self.assertTrue({"flutter", "flutter_riverpod", "drift", "go_router", "build_runner"} <= deps, deps)
        self.assertGreater(len(data["deps"]), 0)
        stacks = " ".join(f["id"] for f in findings(data, "flutter", "stack"))
        for s in ("Flutter", "Riverpod", "Drift"):
            self.assertIn(s, stacks)
        plats = findings(data, "flutter", "platform")
        self.assertEqual({f["id"] for f in plats if not f["notes"].startswith("no ")}, {"windows", "linux", "android"})
        self.assertEqual({f["id"] for f in plats if f["notes"].startswith("no ")}, {"ios", "web", "macos"})
        self.assertIn("/notas", {f["id"] for f in findings(data, "flutter", "ui_route")})
        model = [f for f in findings(data, "flutter", "model") if f["id"] == "Notas"][0]
        self.assertIn("titulo", model["notes"])
        self.assertIn("schemaVersion 3", {f["id"] for f in findings(data, "flutter", "migration")})
        self.assertTrue(findings(data, "flutter", "i18n"))
        self.assertIn("2 test(s)", findings(data, "flutter", "test")[0]["notes"])
        md = run("scan_project.py", str(self.root)).stdout
        self.assertIn("## Stacks detected", md)
        self.assertNotIn("## Dependencies (0)", md)

    def test_spring_boot(self):
        self.files({
            "pom.xml": ("<project xmlns='http://maven.apache.org/POM/4.0.0'><groupId>cl.demo</groupId><artifactId>api</artifactId><version>1.0</version>"
                        "<parent><groupId>org.springframework.boot</groupId><artifactId>spring-boot-starter-parent</artifactId><version>3.3.1</version></parent>"
                        "<properties><java.version>21</java.version></properties><dependencies>"
                        "<dependency><groupId>org.springframework.boot</groupId><artifactId>spring-boot-starter-web</artifactId></dependency>"
                        "<dependency><groupId>org.flywaydb</groupId><artifactId>flyway-core</artifactId></dependency></dependencies></project>"),
            "src/main/resources/application.properties": f"spring.datasource.password=${{DB_PASSWORD}}\nspring.profiles.active=dev\napp.api-key={FAKE_PASSWORD}\n",
            "src/main/resources/application-prod.yml": "spring:\n  datasource:\n    url: ${DB_URL:jdbc:postgresql://localhost/app}\n",
            "src/main/resources/db/migration/V1__init.sql": "CREATE TABLE usuario (id bigint primary key);\n",
            "src/main/java/cl/demo/UsuarioController.java": (
                "@RestController\n@RequestMapping(\"/api/usuarios\")\npublic class UsuarioController {\n"
                "  @GetMapping(\"/{id}\")\n  public Usuario ver() {}\n  @PostMapping\n  public Usuario crear(@Valid @RequestBody UsuarioDto d) {}\n"
                "  @PreAuthorize(\"hasRole('ADMIN')\")\n  @DeleteMapping(\"/{id}\")\n  public void borrar() {}\n}\n"),
            "src/main/java/cl/demo/Usuario.java": "@Entity\n@Table(name = \"usuario\")\npublic class Usuario { @NotBlank String nombre; }\n",
            "src/main/java/cl/demo/UsuarioRepository.java": "public interface UsuarioRepository extends JpaRepository<Usuario, Long> {}\n",
            "src/test/java/cl/demo/UsuarioControllerTest.java": "class UsuarioControllerTest { @Test void a() {} }\n",
        })
        r = run("scan_project.py", str(self.root), "--json")
        self.assertNotIn(FAKE_PASSWORD, r.stdout)
        data = json.loads(r.stdout)
        env = {f["id"] for f in findings(data, "spring_boot", "env")}
        self.assertTrue({"DB_PASSWORD", "DB_URL"} <= env, env)
        self.assertIn("DB_PASSWORD", data["env"])
        routes = {f["id"] for f in findings(data, "spring_boot", "route")}
        self.assertEqual(routes, {"GET /api/usuarios/{id}", "POST /api/usuarios", "DELETE /api/usuarios/{id}"})
        self.assertTrue(any("literal value in sensitive key app.api-key" in f["id"] for f in findings(data, "spring_boot", "config")))
        self.assertIn("Usuario", {f["id"] for f in findings(data, "spring_boot", "model")})
        self.assertIn("V1__init.sql", {f["id"] for f in findings(data, "spring_boot", "migration")})
        self.assertTrue(findings(data, "spring_boot", "permission"))
        self.assertIn("Spring Boot 3.3.1", findings(data, "spring_boot", "stack")[0]["notes"])
        md = run("scan_project.py", str(self.root)).stdout
        self.assertNotIn(FAKE_PASSWORD, md)

    def test_angular(self):
        self.files({
            "angular.json": json.dumps({"projects": {"portal": {"projectType": "application", "sourceRoot": "src",
                                                                  "architect": {"build": {"options": {"outputPath": "dist/portal"}}}}}}),
            "package.json": json.dumps({"dependencies": {"@angular/core": "^18.0.0"}}),
            "src/app/app.routes.ts": "export const routes: Routes = [{ path: 'clientes', component: X, canActivate: [authGuard] },"
                                     " { path: 'admin', loadChildren: () => import('./admin/admin.routes') }];\n",
            "src/app/pages/clientes.page.ts": "@Component({ selector: 'app-clientes', template: '' }) export class C {}\n",
            "src/app/auth.guard.ts": "export const authGuard: CanActivateFn = () => true;\n",
            "src/app/form.ts": "this.form = this.fb.group({ correo: ['', [Validators.required, Validators.email]] }); new FormGroup({});\n",
            "src/app/app.component.spec.ts": "it('a', () => {}); it('b', () => {});\n",
        })
        code, data = run_json("scan_project.py", str(self.root))
        uir = {f["id"] for f in findings(data, "angular", "ui_route")}
        self.assertIn("/clientes", uir)
        self.assertTrue(any(x.startswith("lazy Children") for x in uir))
        self.assertTrue(findings(data, "angular", "permission"))
        self.assertIn("component app-clientes", {f["id"] for f in findings(data, "angular", "screen")})

    def test_react_native_expo(self):
        self.files({
            "package.json": json.dumps({"dependencies": {"expo": "~51.0.0", "react-native": "0.74.0", "expo-router": "~3.5.0", "i18next": "^23"}}),
            "app.json": json.dumps({"expo": {"name": "Visitas", "slug": "visitas", "version": "1.0.0", "platforms": ["ios", "android"],
                                             "android": {"package": "cl.demo.visitas", "permissions": ["CAMERA"]},
                                             "ios": {"infoPlist": {"NSCameraUsageDescription": "Para fotos"}}}}),
            "app/_layout.tsx": "export default function L() {}", "app/(tabs)/index.tsx": "x", "app/visita/[id].tsx": "x",
            "__tests__/app.test.tsx": "it('a', () => {})",
        })
        code, data = run_json("scan_project.py", str(self.root))
        perms = {f["id"] for f in findings(data, "react_native", "device_permission")}
        self.assertEqual(perms, {"android CAMERA", "ios NSCameraUsageDescription"})
        routes = {f["id"] for f in findings(data, "react_native", "ui_route")}
        self.assertTrue({"/", "/visita/[id]"} <= routes, routes)
        self.assertIn("Expo", " ".join(f["id"] for f in findings(data, "react_native", "stack")))

    def test_rust(self):
        self.files({
            "Cargo.toml": '[workspace]\nmembers = ["crates/*"]\n',
            "crates/api/Cargo.toml": '[package]\nname = "api"\nversion = "0.3.0"\nedition = "2021"\n\n[dependencies]\naxum = "0.7"\ntokio = { version = "1", features = ["full"] }\n',
            "crates/api/src/main.rs": 'mod rutas;\nfn main() { let app = Router::new().route("/salud", get(salud)); }\n#[test]\nfn t() {}\n',
            "crates/api/src/lib.rs": "pub fn crear() {}\npub struct Config;\n",
        })
        code, data = run_json("scan_project.py", str(self.root))
        deps = {f["id"] for f in findings(data, "rust", "dependency")}
        self.assertEqual(deps, {"axum", "tokio"})
        self.assertIn("crates/*", {f["id"] for f in findings(data, "rust", "workspace")})
        self.assertIn("GET /salud", {f["id"] for f in findings(data, "rust", "route")})
        self.assertIn("pub fn crear", {f["id"] for f in findings(data, "rust", "public_api")})

    def test_sqlite(self):
        self.files({
            "schema.sql": ("-- sqlite schema\nCREATE TABLE IF NOT EXISTS nota (\n  id INTEGER PRIMARY KEY AUTOINCREMENT,\n  titulo TEXT NOT NULL,\n"
                           "  carpeta_id INTEGER REFERENCES carpeta(id),\n  UNIQUE (titulo, carpeta_id)\n);\nCREATE INDEX idx_nota_titulo ON nota(titulo);\nPRAGMA user_version = 4;\n"),
            "datos/app.db": b"SQLite format 3\x00 contenido real que no se debe leer",
            "requirements.txt": "sqlite-utils\n",
        })
        r = run("scan_project.py", str(self.root), "--json")
        self.assertNotIn("contenido real", r.stdout)
        data = json.loads(r.stdout)
        nota = [f for f in findings(data, "sqlite", "model") if f["id"] == "nota"][0]
        self.assertIn("titulo TEXT [NOT NULL]", nota["notes"])
        self.assertIn("UNIQUE", nota["notes"])
        self.assertIn("user_version 4", {f["id"] for f in findings(data, "sqlite", "migration")})
        self.assertIn("datos/app.db", data["data_files"])

    def test_monorepo_same_route_in_two_services(self):
        self.files({
            "servicios/a/package.json": '{"name": "a", "dependencies": {"express": "4"}}',
            "servicios/a/server.js": "app.get('/salud', h)\n",
            "servicios/b/package.json": '{"name": "b", "dependencies": {"express": "4"}}',
            "servicios/b/server.js": "app.get('/salud', h)\n",
        })
        md = run("scan_project.py", str(self.root)).stdout
        self.assertIn("module `servicios/a`", md)
        self.assertIn("module `servicios/b`", md)

    def test_previous_stacks_still_detected(self):
        self.files({"package.json": '{"name": "x", "scripts": {"dev": "vite"}, "dependencies": {"express": "4", "react": "18"}}',
                    "src/server.ts": "app.post('/api/login', h); const k = process.env.API_URL;\n",
                    "app.py": "@app.get('/items')\ndef f(): return os.getenv('DB_HOST')\n",
                    "requirements.txt": "fastapi==0.110\n"})
        code, data = run_json("scan_project.py", str(self.root))
        routes = {(r[0], r[1]) for r in data["routes"]}
        self.assertTrue({("POST", "/api/login"), ("GET", "/items")} <= routes, routes)
        self.assertTrue({"API_URL", "DB_HOST"} <= set(data["env"]))
        self.assertTrue({"Express", "React", "FastAPI"} <= set(data["frameworks"]))


class Safety(ProjectCase):
    def test_secrets_and_sensitive_files_never_printed(self):
        self.files({".env": f"DB_PASSWORD={FAKE_PASSWORD}\n", ".env.example": f"API_KEY={FAKE_PASSWORD}\nDB_HOST=localhost\n",
                    "src/auth/password.ts": f"if (user.role === 'admin') {{ const password = \"{FAKE_PASSWORD}\"; }}\n",
                    "package.json": "{}"})
        r = run("scan_project.py", str(self.root))
        out = r.stdout + r.stderr
        self.assertNotIn(FAKE_PASSWORD, out)
        self.assertIn("`.env`", out)
        self.assertIn(".env.example:1", out)            # example with a real-looking credential is flagged
        self.assertIn("src/auth/password.ts", out)      # logic file is still read (role check found)
        r = run("scan_project.py", str(self.root), "--json")
        self.assertNotIn(FAKE_PASSWORD, r.stdout)

    def test_gitignore_large_files_and_symlinks(self):
        self.files({".gitignore": "generado/\n*.log\n!importante.log\n", "generado/x.ts": "process.env.OCULTA",
                    "a.log": "x", "importante.log": "x", "src/grande.ts": "x" * 1_100_000, "src/ok.ts": "process.env.VISIBLE\n"})
        outside = self.root.parent / "fuera"
        outside.mkdir()
        (outside / "secreto.ts").write_text("process.env.FUERA\n", encoding="utf-8")
        linked = True
        try:
            os.symlink(outside, self.root / "enlace", target_is_directory=True)
        except (OSError, NotImplementedError):
            linked = False
        code, data = run_json("scan_project.py", str(self.root))
        self.assertIn("VISIBLE", data["env"])
        self.assertNotIn("OCULTA", data["env"])
        self.assertNotIn("FUERA", data["env"])
        reasons = {s["path"]: s["reason"] for s in data["skipped"]}
        self.assertEqual(reasons.get("generado/"), "gitignored")
        self.assertEqual(reasons.get("a.log"), "gitignored")
        self.assertNotIn("importante.log", reasons)
        self.assertIn("over the size limit", reasons.get("src/grande.ts", ""))
        if linked:
            self.assertIn("symlink", reasons.get("enlace/", ""))

    def test_invalid_root_and_read_only(self):
        r = run("scan_project.py", str(self.root / "nada"))
        self.assertEqual(r.returncode, 2)
        self.files({"package.json": '{"scripts": {"a": "b"}}', "src/x.ts": "app.get('/a', h)"})
        before = snapshot(self.root)
        run("scan_project.py", str(self.root))
        self.assertEqual(before, snapshot(self.root))


if __name__ == "__main__":
    unittest.main()


class CompactViews(ProjectCase):
    """--summary, --sections and --from: smaller reads of the same inventory. The sensitive-file list always travels."""

    def setUp(self) -> None:
        super().setUp()
        self.files({
            "package.json": json.dumps({"name": "demo", "scripts": {"test": "vitest"}, "dependencies": {"express": "^4"}}),
            "src/server.js": "const app = require('express')();\napp.get('/api/items', (q, r) => r.json([]));\n",
            "test/items.test.js": "test('lists items', () => {});\n",
            ".env": "API_KEY=" + FAKE_PASSWORD + "\n",
        })

    def full(self) -> str:
        r = run("scan_project.py", str(self.root))
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_default_output_keeps_every_section_and_adds_the_snapshot(self):
        out = self.full()
        for heading in ("## ⚠ Sensitive files", "## Tests", "## HTTP routes", "## Directory tree"):
            self.assertIn(heading, out)
        self.assertIn("Snapshot: ", out)
        self.assertNotIn(FAKE_PASSWORD, out)

    def test_sections_keep_header_and_sensitive_files(self):
        r = run("scan_project.py", str(self.root), "--sections", "tests")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("# Project inventory", r.stdout)
        self.assertIn("## ⚠ Sensitive files", r.stdout)
        self.assertIn("`.env`", r.stdout)
        self.assertIn("## Tests", r.stdout)
        self.assertNotIn("## HTTP routes", r.stdout)
        self.assertNotIn("## Directory tree", r.stdout)

    def test_summary_lists_every_section_key(self):
        r = run("scan_project.py", str(self.root), "--summary")
        self.assertEqual(r.returncode, 0, r.stderr)
        for key in ("`tests`", "`http`", "`tree`"):
            self.assertIn(key, r.stdout)
        self.assertNotIn("```", r.stdout)            # no tree body
        self.assertIn("`.env`", r.stdout)

    def test_from_filters_a_saved_inventory_identically(self):
        saved = self.root.parent / "inventario.md"
        saved.write_text(self.full(), encoding="utf-8")
        before = snapshot(self.root)
        a = run("scan_project.py", "--from", str(saved), "--sections", "http,tests")
        b = run("scan_project.py", str(self.root), "--sections", "http,tests")
        self.assertEqual(a.returncode, 0, a.stderr)
        self.assertEqual(a.stdout, b.stdout)
        self.assertEqual(before, snapshot(self.root))

    def test_bad_usage_exits_2(self):
        saved = self.root.parent / "inventario.md"
        saved.write_text(self.full(), encoding="utf-8")
        self.assertEqual(run("scan_project.py", str(self.root), "--sections", "nope").returncode, 2)
        self.assertEqual(run("scan_project.py", "--from", str(saved)).returncode, 2)          # needs a filter
        self.assertEqual(run("scan_project.py", "--from", str(saved), str(self.root), "--summary").returncode, 2)
        self.assertEqual(run("scan_project.py", "--from", str(saved) + ".missing", "--summary").returncode, 2)
        self.assertEqual(run("scan_project.py").returncode, 2)

    @unittest.skipUnless(git_available(), "git not installed")
    def test_snapshot_names_the_commit_and_uncommitted_changes(self):
        git(self.root, "init", "-q")
        git(self.root, "add", "package.json")
        git(self.root, "commit", "-q", "-m", "init")
        out = self.full()
        self.assertRegex(out, r"Snapshot: git commit `[0-9a-f]{7,}`, \d+ uncommitted change\(s\)")

    def test_from_reads_the_coordinator_sections(self):
        saved = self.root.parent / "inventario.md"
        saved.write_text(self.full() + "\n## Catálogo compartido\n- Rol: `Administrador`\n\n"
                         "## Hechos compartidos\n- Esquema: versión 3 (`db/schema.sql:1`)\n", encoding="utf-8")
        r = run("scan_project.py", "--from", str(saved), "--sections", "facts,catalog")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("versión 3", r.stdout)
        self.assertIn("`Administrador`", r.stdout)
        self.assertNotIn("## Tests", r.stdout)
