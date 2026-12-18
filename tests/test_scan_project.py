"""scan_project.py: P1-03 stack fixtures, P2-01 contract and compatibility, P1-04 safety."""
from __future__ import annotations

import json
import os
import unittest

from helpers import FAKE_PASSWORD, ProjectCase, run, run_json, snapshot


def findings(data: dict, scanner: str, category: str | None = None) -> list[dict]:
    return [f for f in data["findings"] if f["scanner"] == scanner and (category is None or f["category"] == category)]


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
        self.assertEqual({f["id"] for f in findings(data, "flutter", "platform")}, {"windows", "linux", "android"})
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
        perms = {f["id"] for f in findings(data, "react_native", "permission")}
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
