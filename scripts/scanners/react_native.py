"""React Native / Expo: package.json, app.json / app.config.*, platforms, declared permissions (Expo, Android
manifest, iOS usage descriptions), navigation (React Navigation, expo-router), screens, i18n and tests."""
from __future__ import annotations

import json
import re

from .base import Context, Finding, is_test_path, lineno

NAME = "react_native"
STACK_SCREEN_RE = re.compile(r"<(\w+)\.Screen\b[^>]*\bname=[{]?['\"]([^'\"]+)['\"]", re.S)
ANDROID_PERM_RE = re.compile(r"<uses-permission\b[^>]*android:name=\"([^\"]+)\"")
IOS_USAGE_RE = re.compile(r"<key>(NS\w+UsageDescription)</key>")


def applies(ctx: Context) -> bool:
    for p in ctx.by_name("package.json"):
        t = ctx.read(p)
        if '"react-native"' in t or '"expo"' in t:
            return True
    return False


def scan(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    for pkg in ctx.by_name("package.json"):
        try:
            data = json.loads(ctx.read(pkg) or "{}")
        except json.JSONDecodeError:
            continue
        deps = {**(data.get("dependencies") or {}), **(data.get("devDependencies") or {})}
        mod = ctx.module_of(pkg)
        for key, label in (("react-native", "React Native"), ("expo", "Expo"), ("expo-router", "navigation: expo-router"),
                           ("@react-navigation/native", "navigation: React Navigation"), ("i18next", "i18n: i18next"),
                           ("react-i18next", "i18n: react-i18next"), ("i18n-js", "i18n: i18n-js"), ("expo-localization", "i18n: expo-localization"),
                           ("detox", "e2e: Detox"), ("jest", "tests: Jest"), ("expo-sqlite", "database: expo-sqlite (SQLite)"),
                           ("react-native-sqlite-storage", "database: SQLite")):
            if key in deps:
                out.append(Finding("stack", label, pkg, status="confirmed", module=mod, notes=f"{key} {deps[key]}", scanner=NAME))
    for cfg in ctx.by_name("app.json"):
        mod = ctx.module_of(cfg)
        try:
            data = json.loads(ctx.read(cfg) or "{}")
        except json.JSONDecodeError:
            continue
        expo = data.get("expo") if isinstance(data.get("expo"), dict) else None
        if not expo:
            continue
        out.append(Finding("stack", f"Expo app {expo.get('name', '')}", cfg, status="confirmed", module=mod,
                           notes=f"slug {expo.get('slug')}; version {expo.get('version')}; sdk {expo.get('sdkVersion', '(from package.json)')}", scanner=NAME))
        for plat in expo.get("platforms") or []:
            out.append(Finding("platform", plat, cfg, status="confirmed", module=mod, notes="expo.platforms", scanner=NAME))
        ios, android = expo.get("ios") or {}, expo.get("android") or {}
        if ios.get("bundleIdentifier"):
            out.append(Finding("platform", "ios", cfg, status="confirmed", module=mod, notes=f"bundleIdentifier {ios['bundleIdentifier']}", scanner=NAME))
        if android.get("package"):
            out.append(Finding("platform", "android", cfg, status="confirmed", module=mod, notes=f"package {android['package']}", scanner=NAME))
        for perm in android.get("permissions") or []:
            out.append(Finding("device_permission", f"android {perm}", cfg, status="confirmed", module=mod, notes="declared in app.json", scanner=NAME))
        for key in (ios.get("infoPlist") or {}):
            if key.endswith("UsageDescription"):
                out.append(Finding("device_permission", f"ios {key}", cfg, status="confirmed", module=mod, notes="declared in app.json", scanner=NAME))
        for plugin in expo.get("plugins") or []:
            name = plugin[0] if isinstance(plugin, list) else plugin
            out.append(Finding("other", f"expo plugin {name}", cfg, status="confirmed", module=mod, scanner=NAME))
    for cfg in ctx.by_name("app.config.js", "app.config.ts"):
        out.append(Finding("config", "Expo dynamic config", cfg, status="unsupported", module=ctx.module_of(cfg),
                           notes="JavaScript config: not evaluated; read it by hand", scanner=NAME))
    for man in [f for f in ctx.files if f.endswith("AndroidManifest.xml")]:
        text = ctx.read(man)
        for m in ANDROID_PERM_RE.finditer(text):
            out.append(Finding("device_permission", f"android {m.group(1)}", man, lineno(text, m.start()), "confirmed", ctx.module_of(man), "AndroidManifest.xml", NAME))
    for plist in [f for f in ctx.files if f.endswith("Info.plist")]:
        text = ctx.read(plist)
        for m in IOS_USAGE_RE.finditer(text):
            out.append(Finding("device_permission", f"ios {m.group(1)}", plist, lineno(text, m.start()), "confirmed", ctx.module_of(plist), "Info.plist", NAME))
    app_dirs = {f.split("/app/")[0] + "/app/" if "/app/" in f else "app/" for f in ctx.files if re.search(r"(^|/)app/_layout\.(t|j)sx?$", f)}
    for rel in ctx.by_ext(".tsx", ".jsx", ".ts", ".js"):
        mod = ctx.module_of(rel)
        if is_test_path(rel):
            if re.search(r"\.(tsx|jsx)$", rel) or "/e2e/" in rel:
                out.append(Finding("test", rel, rel, status="confirmed", module=mod, scanner=NAME))
            continue
        for ad in app_dirs:
            if rel.startswith(ad) and re.search(r"\.(t|j)sx$", rel) and not rel.rsplit("/", 1)[-1].startswith(("_", "+")):
                route = "/" + re.sub(r"(^|/)index$", "", re.sub(r"\([^)]*\)/?", "", rel[len(ad):].rsplit(".", 1)[0])).strip("/")
                out.append(Finding("ui_route", route, rel, status="heuristic", module=mod, notes="expo-router file route", scanner=NAME))
        text = ctx.read(rel)
        for m in STACK_SCREEN_RE.finditer(text):
            out.append(Finding("ui_route", m.group(2), rel, lineno(text, m.start()), "heuristic", mod, f"{m.group(1)}.Screen (React Navigation)", NAME))
        if re.search(r"(^|/)screens?/|Screen\.(t|j)sx$", rel):
            out.append(Finding("screen", rel.rsplit("/", 1)[-1].rsplit(".", 1)[0], rel, status="heuristic", module=mod, scanner=NAME))
    return out
