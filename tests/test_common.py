"""common/: path safety, .gitignore subset, globs, secret detection and redaction, Markdown anchors and fences."""
from __future__ import annotations

import unittest
from pathlib import Path

from helpers import FAKE_GITHUB_TOKEN, FAKE_PASSWORD, ProjectCase

from common import markdown as md
from common import paths, security


class PathSafety(ProjectCase):
    def test_safe_join(self):
        (self.root / "a").mkdir()
        self.assertIsNotNone(paths.safe_join(self.root, "a/b.txt"))
        self.assertIsNotNone(paths.safe_join(self.root, "a\\b.txt"))
        for bad in ("../x", "a/../../x", "/etc/passwd", "C:/Windows", "C:\\Windows", ""):
            self.assertIsNone(paths.safe_join(self.root, bad), bad)

    def test_glob_to_regex(self):
        rx = paths.glob_to_regex("lib/**")
        self.assertTrue(rx.match("lib/a/b.dart"))
        self.assertFalse(rx.match("libx/a.dart"))
        self.assertTrue(paths.glob_to_regex("src/*.ts").match("src/a.ts"))
        self.assertFalse(paths.glob_to_regex("src/*.ts").match("src/x/a.ts"))
        self.assertTrue(paths.glob_to_regex("pubspec.yaml").match("pubspec.yaml"))
        self.assertTrue(paths.glob_to_regex("docs/").match("docs/a.md"))
        self.assertTrue(paths.glob_to_regex("./config").match("config/app.yml"))

    def test_ignore_rules(self):
        r = paths.IgnoreRules()
        r.add("", "*.log\n!keep.log\n/build\nnode_modules/\n")
        r.add("sub", "local.txt\n")
        self.assertTrue(r.ignored("a/b.log", False))
        self.assertFalse(r.ignored("keep.log", False))
        self.assertTrue(r.ignored("build", True))
        self.assertFalse(r.ignored("x/build", True))       # anchored to the root
        self.assertTrue(r.ignored("sub/local.txt", False))
        self.assertFalse(r.ignored("local.txt", False))     # nested rule applies only inside sub/


class Secrets(unittest.TestCase):
    def test_detect_and_redact(self):
        for line in (f"TOKEN={FAKE_GITHUB_TOKEN}", f"password = '{FAKE_PASSWORD}'", f"postgres://app:{FAKE_PASSWORD}@db/app"):
            self.assertIsNotNone(security.has_secret(line), line)
            red = security.redact(line)
            self.assertNotIn(FAKE_PASSWORD, red)
            self.assertNotIn(FAKE_GITHUB_TOKEN, red)
            self.assertIn(security.REDACTED, red)

    def test_placeholders(self):
        for line in ("password=${DB_PASSWORD}", "token: <tu-token>", "clave=TU_CLAVE", "postgres://u:[CLAVE]@h/db",
                     "const token = process.env.TOKEN", "password: string"):
            self.assertIsNone(security.has_secret(line), line)

    def test_sensitive_names(self):
        for n in (".env", ".env.local", "id_rsa", "cert.pem", "key.properties", "upload.keystore"):
            self.assertTrue(security.is_sensitive(n), n)
        for n in (".env.example", ".env.ejemplo", "README.md"):
            self.assertFalse(security.is_sensitive(n), n)
        self.assertTrue(security.is_data_file("app.sqlite3"))


class TomlFallback(unittest.TestCase):
    """The reader used when tomllib is missing (Python 3.10). Forced here so every Python version tests it."""

    CARGO = ('[package]\nname = "api" # comentario\nversion = "0.3.0"\n\n'
             '[workspace]\nmembers = [\n  "crates/*",   # todos\n  "tools/cli",\n]\n\n'
             '[dependencies]\naxum = "0.7"\ntokio = { version = "1", features = ["full"] }\nserde = { workspace = true }\n\n'
             '[workspace.dependencies]\nanyhow = "1"\n\n[[bin]]\nname = "servidor"\npath = "src/bin/servidor.rs"\n')

    def setUp(self):
        from scanners import base
        self.base = base
        self._saved = base.tomllib
        base.tomllib = None

    def tearDown(self):
        self.base.tomllib = self._saved

    def test_cargo_without_tomllib(self):
        data, exact = self.base.read_toml(self.CARGO)
        self.assertFalse(exact)
        self.assertEqual(data["package"], {"name": "api", "version": "0.3.0"})
        self.assertEqual(data["workspace"]["members"], ["crates/*", "tools/cli"])
        self.assertEqual(data["workspace"]["dependencies"], {"anyhow": "1"})
        self.assertEqual(data["dependencies"]["tokio"], {"version": "1", "features": ["full"]})
        self.assertEqual(data["bin"], [{"name": "servidor", "path": "src/bin/servidor.rs"}])

    def test_pyproject_without_tomllib(self):
        data, _ = self.base.read_toml('[project]\nname = "app"\nrequires-python = ">=3.10"\n'
                                      'dependencies = ["fastapi>=0.110", "pydantic"]\n')
        self.assertEqual(data["project"]["dependencies"], ["fastapi>=0.110", "pydantic"])


class Markdown(unittest.TestCase):
    def test_slugs(self):
        self.assertEqual(md.slug_github("2.1. Iniciar sesión"), "21-iniciar-sesión")
        self.assertEqual(md.slug_docsify("2.1. Iniciar sesión"), "_21-iniciar-sesión")
        self.assertEqual(md.slug_mkdocs("2.1. Iniciar sesión"), "21-iniciar-sesion")
        self.assertEqual(md.slug_github("Editar / borrar"), "editar--borrar")
        self.assertEqual(md.slug_docsify("Editar / borrar"), "editar-borrar")
        self.assertEqual(md.slug_github("Triggers (`validar_org_*`)"), "triggers-validar_org_")

    def test_duplicate_anchors(self):
        a = md.anchors_by_viewer("# T\n\n## Uso\n\n## Uso\n")
        self.assertTrue({"uso", "uso-1"} <= a["github"])
        self.assertTrue({"uso", "uso_1"} <= a["mkdocs"])

    def test_fences(self):
        f = md.scan_fences("````md\n```bash\nx\n```\n````\n")
        self.assertIsNone(f.unclosed)
        self.assertEqual(f.blocks, 1)
        self.assertEqual(md.scan_fences("~~~\nx\n```\n").unclosed, 1)
        self.assertEqual(md.scan_fences("  ```\n  x\n  ```\n").unclosed, None)


if __name__ == "__main__":
    unittest.main()
