"""Spring Boot / Java / Kotlin: pom.xml and Gradle, versions, application.properties/YAML (placeholders and profiles,
never values), controllers with their class prefix, DTOs and validations, JPA entities and repositories,
Flyway/Liquibase migrations, security configuration and tests."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from common import security

from .base import Context, Finding, is_test_path, lineno

NAME = "spring_boot"
PLACEHOLDER_RE = re.compile(r"\$\{([A-Za-z_][\w.\-]*)(?::[^}]*)?\}")
CLASS_RE = re.compile(r"^\s*(?:@\w+(?:\([^)]*\))?\s*)*(?:public\s+|internal\s+|open\s+|abstract\s+|final\s+|data\s+)*(?:class|interface|record|enum)\s+(\w+)", re.M)
MAPPING_RE = re.compile(r"@(Get|Post|Put|Patch|Delete|Request)Mapping\b(\s*\((?:[^()]|\([^()]*\))*\))?")
PATH_IN_ARGS_RE = re.compile(r"\"([^\"]*)\"")
METHOD_IN_ARGS_RE = re.compile(r"RequestMethod\.(GET|POST|PUT|PATCH|DELETE)")
VALIDATION_RE = re.compile(r"@(NotNull|NotBlank|NotEmpty|Size|Email|Pattern|Min|Max|Positive|PositiveOrZero|Negative|Past|Future|Valid|Validated|Digits|DecimalMin|DecimalMax)\b")
REPO_RE = re.compile(r"interface\s+(\w+)\s*(?:<[^>]*>)?\s*(?:extends|:)\s*(JpaRepository|CrudRepository|PagingAndSortingRepository|ReactiveCrudRepository|MongoRepository|R2dbcRepository)\b")
ENTITY_RE = re.compile(r"@Entity\b(?:\([^)]*\))?[\s\S]{0,300}?(?:class|record)\s+(\w+)")
TABLE_RE = re.compile(r"@Table\(\s*(?:name\s*=\s*)?\"([^\"]+)\"")
SECURITY_RE = re.compile(r"@EnableWebSecurity|@EnableMethodSecurity|@EnableGlobalMethodSecurity|SecurityFilterChain|@PreAuthorize|@Secured|@RolesAllowed|\.hasRole\(|\.hasAuthority\(|\.hasAnyRole\(|\.permitAll\(\)|\.authenticated\(\)")
SENSITIVE_KEY_RE = re.compile(r"(password|secret|token|api[-_.]?key|private[-_.]?key|credential)", re.I)


def applies(ctx: Context) -> bool:
    for b in ctx.by_name("pom.xml", "build.gradle", "build.gradle.kts"):
        t = ctx.read(b)
        if "spring-boot" in t or "org.springframework.boot" in t:
            return True
    return False


def _xml_text(el, tag, ns):
    x = el.find(f"{ns}{tag}")
    return x.text.strip() if x is not None and x.text else ""


def scan(ctx: Context) -> list[Finding]:
    out: list[Finding] = []
    ctx.flags["spring"] = True
    for pom in ctx.by_name("pom.xml"):
        mod = ctx.module_of(pom)
        text = ctx.read(pom)
        try:
            root = ET.fromstring(text)
        except ET.ParseError:
            out.append(Finding("stack", "Maven (pom.xml not parsed)", pom, status="unsupported", module=mod, scanner=NAME))
            continue
        ns = root.tag[: root.tag.index("}") + 1] if root.tag.startswith("{") else ""
        parent = root.find(f"{ns}parent")
        props = {c.tag.replace(ns, ""): (c.text or "").strip() for c in (root.find(f"{ns}properties") or [])}
        boot = _xml_text(parent, "version", ns) if parent is not None and "spring-boot" in _xml_text(parent, "artifactId", ns) else ""
        out.append(Finding("stack", "Spring Boot", pom, status="confirmed", module=mod,
                           notes=f"artifact {_xml_text(root, 'groupId', ns)}:{_xml_text(root, 'artifactId', ns)} {_xml_text(root, 'version', ns)}"
                           + (f"; Spring Boot {boot}" if boot else "") + (f"; Java {props['java.version']}" if props.get("java.version") else ""),
                           scanner=NAME))
        for mods in root.iter(f"{ns}module"):
            out.append(Finding("workspace", mods.text or "", pom, status="confirmed", module=mod, notes="Maven module", scanner=NAME))
        for dep in root.iter(f"{ns}dependency"):
            g, a, v = _xml_text(dep, "groupId", ns), _xml_text(dep, "artifactId", ns), _xml_text(dep, "version", ns)
            scope = _xml_text(dep, "scope", ns)
            out.append(Finding("dependency", a, pom, status="confirmed", module=mod, notes=f"{g}:{a} {v} {scope}".strip(), scanner=NAME))
    for gr in ctx.by_name("build.gradle", "build.gradle.kts"):
        mod = ctx.module_of(gr)
        text = ctx.read(gr)
        boot = re.search(r"org\.springframework\.boot['\"]?\)?\s*version\s*['\"]([^'\"]+)", text)
        java = re.search(r"(?:sourceCompatibility|languageVersion)\s*[=(]\s*(?:JavaVersion\.VERSION_|JavaLanguageVersion\.of\()?['\"]?([\d_.]+)", text)
        out.append(Finding("stack", "Spring Boot (Gradle)", gr, status="heuristic", module=mod,
                           notes=(f"Spring Boot {boot.group(1)}" if boot else "plugin version not found") + (f"; Java {java.group(1)}" if java else ""),
                           scanner=NAME))
        for m in re.finditer(r"^\s*(implementation|api|compileOnly|runtimeOnly|testImplementation|developmentOnly|annotationProcessor)\s*\(?\s*['\"]([\w.\-]+):([\w.\-]+)(?::([^'\"]+))?['\"]", text, re.M):
            out.append(Finding("dependency", m.group(3), gr, lineno(text, m.start()), "heuristic", mod,
                               f"{m.group(2)}:{m.group(3)} {m.group(4) or ''} ({m.group(1)})".strip(), NAME))
    for cfg in [f for f in ctx.files if re.search(r"(^|/)application(-[\w]+)?\.(properties|ya?ml)$", f)]:
        mod = ctx.module_of(cfg)
        prof = re.search(r"application-([\w]+)\.", cfg)
        if prof:
            out.append(Finding("config", f"profile {prof.group(1)}", cfg, status="confirmed", module=mod, notes="profile-specific file", scanner=NAME))
        text = ctx.read(cfg)
        for i, line in enumerate(text.splitlines(), 1):
            for m in PLACEHOLDER_RE.finditer(line):
                out.append(Finding("env", m.group(1), cfg, i, "confirmed", mod, "placeholder in Spring config (default value not shown)", NAME))
            if cfg.endswith(".properties"):
                km = re.match(r"\s*([\w.\-\[\]]+)\s*[=:]\s*(.*)$", line)
                if not km or line.lstrip().startswith(("#", "!")):
                    continue
                key, val = km.group(1), km.group(2).strip()
                if key == "spring.profiles.active" and re.fullmatch(r"[\w,\- ]+", val):
                    out.append(Finding("config", f"active profiles: {val}", cfg, i, "confirmed", mod, "", NAME))
                if SENSITIVE_KEY_RE.search(key) and val and not PLACEHOLDER_RE.fullmatch(val):
                    out.append(Finding("config", f"literal value in sensitive key {key}", cfg, i, "confirmed", mod,
                                       "value not shown: move it to an environment variable or a secret store", NAME))
            else:
                km = re.match(r"\s*(on-profile|active)\s*:\s*([\w,\- ]+)\s*$", line)
                if km:
                    out.append(Finding("config", f"profile {km.group(2).strip()}", cfg, i, "heuristic", mod, f"YAML {km.group(1)}", NAME))
                km = re.match(r"\s*([\w\-]+)\s*:\s*(\S.*)$", line)
                if km and SENSITIVE_KEY_RE.search(km.group(1)) and not PLACEHOLDER_RE.search(km.group(2)) and security.has_secret(f"{km.group(1)}={km.group(2)}"):
                    out.append(Finding("config", f"literal value in sensitive key {km.group(1)}", cfg, i, "heuristic", mod, "value not shown", NAME))
        if cfg.endswith((".yml", ".yaml")):
            out.append(Finding("config", "YAML keys", cfg, status="unsupported", module=mod,
                               notes="only ${placeholders}, profiles and sensitive literal values are extracted from YAML", scanner=NAME))
    for mig in [f for f in ctx.files if re.search(r"(^|/)db/migration/V[\d_.]+__[\w\-]+\.sql$", f)]:
        out.append(Finding("migration", mig.rsplit("/", 1)[-1], mig, status="confirmed", module=ctx.module_of(mig), notes="Flyway", scanner=NAME))
    for mig in [f for f in ctx.files if re.search(r"(^|/)db/changelog/.*\.(xml|ya?ml|sql|json)$", f)]:
        n = len(re.findall(r"<changeSet\b|changeSet:", ctx.read(mig)))
        out.append(Finding("migration", mig.rsplit("/", 1)[-1], mig, status="heuristic", module=ctx.module_of(mig),
                           notes=f"Liquibase, {n} changeSet(s)", scanner=NAME))
    for rel in ctx.by_ext(".java", ".kt"):
        text = ctx.read(rel)
        if not text:
            continue
        mod = ctx.module_of(rel)
        if is_test_path(rel):
            n = len(re.findall(r"@(Test|ParameterizedTest)\b", text))
            out.append(Finding("test", rel, rel, status="confirmed", module=mod, notes=f"{n} test method(s)", scanner=NAME))
            continue
        classes = list(CLASS_RE.finditer(text))
        if "@RestController" in text or "@Controller" in text:
            for idx, cm in enumerate(classes):
                cname, decl = cm.group(1), cm.group(0)          # decl = the class's annotations + declaration
                end = classes[idx + 1].start() if idx + 1 < len(classes) else len(text)
                pm = re.search(r"@RequestMapping\s*\(((?:[^()]|\([^()]*\))*)\)", decl)
                prefixes = PATH_IN_ARGS_RE.findall(pm.group(1)) if pm else [""]
                body = text[cm.end():end]
                start = cm.end()
                for m in MAPPING_RE.finditer(body):
                    args = m.group(2) or ""
                    method = m.group(1).upper() if m.group(1) != "Request" else (METHOD_IN_ARGS_RE.search(args).group(1) if METHOD_IN_ARGS_RE.search(args) else "ANY")
                    subpaths = PATH_IN_ARGS_RE.findall(re.sub(r"(produces|consumes|params|headers)\s*=\s*(\{[^}]*\}|\"[^\"]*\")", "", args)) or [""]
                    for pre in prefixes or [""]:
                        for sp in subpaths:
                            full = "/" + "/".join(x.strip("/") for x in (pre, sp) if x.strip("/"))
                            out.append(Finding("route", f"{method} {full}", rel, lineno(text, start + m.start()), "heuristic", mod,
                                               f"{cname}", NAME))
        for m in ENTITY_RE.finditer(text):
            t = TABLE_RE.search(text)
            out.append(Finding("model", m.group(1), rel, lineno(text, m.start()), "heuristic", mod,
                               "JPA entity" + (f", table {t.group(1)}" if t else ""), NAME))
        for m in REPO_RE.finditer(text):
            out.append(Finding("other", f"repository {m.group(1)}", rel, lineno(text, m.start()), "heuristic", mod, m.group(2), NAME))
        if re.search(r"(^|/)(dto|dtos|request|response|payload)s?/", rel, re.I) or re.search(r"(Dto|DTO|Request|Response)\b", rel):
            out.append(Finding("other", f"DTO {rel.rsplit('/', 1)[-1].rsplit('.', 1)[0]}", rel, status="heuristic", module=mod,
                               notes=f"{len(VALIDATION_RE.findall(text))} validation annotation(s)", scanner=NAME))
        elif VALIDATION_RE.search(text):
            out.append(Finding("other", "validations", rel, status="heuristic", module=mod,
                               notes=", ".join(sorted(set(VALIDATION_RE.findall(text)))), scanner=NAME))
        for i, line in enumerate(text.splitlines(), 1):
            if SECURITY_RE.search(line):
                out.append(Finding("permission", security.redact(line.strip()[:140]), rel, i, "heuristic", mod, "Spring Security", NAME))
    return out
