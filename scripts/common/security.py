"""What must never be read or printed: sensitive files, data files and secret-looking values.

- Sensitive files (.env, keys, certificates…) are reported by NAME only; their content is never read.
- Example files (.env.example, *.sample…) are read for variable NAMES, and checked for values that look like
  real credentials (reported without the value).
- Any text a script prints that comes from the analysed project goes through `redact()` first.
"""
from __future__ import annotations

import re

SENSITIVE_PATTERNS = [
    re.compile(p, re.I) for p in [
        r"^\.env(\..*)?$", r"secret", r"credential", r"password", r"passwd", r"clave",
        r"contrase", r"token", r"\.pem$", r"\.key$", r"\.p12$", r"\.pfx$", r"\.jks$", r"\.keystore$",
        r"^id_(rsa|dsa|ecdsa|ed25519)", r"\.kdbx$", r"htpasswd", r"service[-_]?account.*\.json$",
        r"^key\.properties$", r"^google-services\.json$", r"^GoogleService-Info\.plist$", r"\.mobileprovision$",
    ]
]
EXAMPLE_SUFFIX = re.compile(r"\.(example|sample|template|dist|ejemplo|plantilla)$", re.I)
ENV_EXAMPLE = re.compile(r"^\.env\.(example|sample|template|dist|ejemplo|plantilla)$", re.I)
# Databases, dumps and backups: may hold real (personal) data. Names only, never read.
DATA_FILE = re.compile(r"\.(db|sqlite|sqlite3|db3|mdb|accdb|dump|bak|backup)$|\.(sql|csv|json)\.gz$", re.I)

# Values that look like real secrets. Each entry: (kind, regex). The value itself is never printed.
SECRET_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("aws-access-key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("github-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}")),
    ("openai-style-key", re.compile(r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_\-]{20,}")),
    ("stripe-key", re.compile(r"\b[rs]k_live_[A-Za-z0-9]{16,}")),
    ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}")),
    ("slack-token", re.compile(r"\bxox[abpr]-[A-Za-z0-9\-]{10,}")),
    ("private-key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("jwt", re.compile(r"eyJ[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{10,}")),
    ("url-with-password", re.compile(r"\b[a-z][a-z0-9+.\-]*://[^\s/:@<>{}$]+:(?P<v>(?!\$|<|\{|\*|\[)[^\s/@<>{}]{4,})@", re.I)),
    ("assigned-secret", re.compile(
        r"(?i)(?<![<\w])(password|passwd|pwd|secret|api[_-]?key|access[_-]?key|token|clave|contrase(?:ñ|n)a)\b[\w.\-]*\s*[:=]\s*['\"]?"
        r"(?P<v>(?!<|\$|\{|%|\[|TODO|your|tu_|tu-|su_|xxx|\*\*\*|changeme|cambiar|example|ejemplo|placeholder|process\b|os\b|env\b|config\b|null\b|none\b|true\b|false\b)"
        r"[A-Za-z0-9+/_\-!@#%^&*]{8,})")),
]
REDACTED = "[REDACTED]"


def _placeholder_value(v: str) -> bool:
    """Values that document a slot, not a credential: TU_CLAVE, PASSWORD, contrasena, <token>, [CLAVE]…
    Limitation (documented): a real password made only of letters (no digits or symbols, <16 chars) is missed."""
    v = v.strip("'\"")
    if re.fullmatch(r"[A-Z_\-]+", v):
        return True
    if re.fullmatch(r"[^\W\d_]+", v) and len(v) < 16:
        return True
    return bool(re.search(r"x{4,}|\.\.\.|…", v, re.I))


def _real_matches(kind: str, rx: re.Pattern, line: str):
    for m in rx.finditer(line):
        if "v" in rx.groupindex and m.group("v") is not None and _placeholder_value(m.group("v")):
            continue
        if kind == "assigned-secret" and line.rfind("<", 0, m.start()) > line.rfind(">", 0, m.start()):
            continue  # inside a <placeholder>
        yield m


def is_sensitive(name: str) -> bool:
    """A file whose content must not be read (only its name is reported)."""
    if EXAMPLE_SUFFIX.search(name):
        return False
    return any(p.search(name) for p in SENSITIVE_PATTERNS)


# Names that mean credentials whatever the context. "token" or "clave" alone are ambiguous ("tokens.dart" holds
# design tokens, "clave.ts" may be the password-change screen): a code file with only those is listed if its
# content looks like a secret.
STRONG_SENSITIVE = re.compile(r"secret|credential|password|passwd|contrase|private[-_]?key|api[-_]?key|htpasswd", re.I)


def is_strongly_sensitive(name: str) -> bool:
    return bool(STRONG_SENSITIVE.search(name))


def is_example(name: str) -> bool:
    return bool(EXAMPLE_SUFFIX.search(name))


def is_data_file(name: str) -> bool:
    return bool(DATA_FILE.search(name))


def find_secrets(text: str) -> list[tuple[int, str]]:
    """(line number, kind) for every line that looks like it holds a real secret. Never returns the value."""
    out = []
    for i, line in enumerate(text.splitlines(), 1):
        kind = has_secret(line)
        if kind:
            out.append((i, kind))
    return out


def has_secret(line: str) -> str | None:
    for kind, rx in SECRET_PATTERNS:
        if next(_real_matches(kind, rx, line), None):
            return kind
    return None


def redact(text: str) -> str:
    """Replace every secret-looking value with [REDACTED]. Use it on anything printed from the project.
    Redaction is broader than detection: placeholders that look like values are redacted too."""
    if not text:
        return text
    for kind, rx in SECRET_PATTERNS:
        if "v" in rx.groupindex:
            text = rx.sub(lambda m: m.group(0)[: m.start("v") - m.start()] + REDACTED + m.group(0)[m.end("v") - m.start():], text)
        else:
            text = rx.sub(REDACTED, text)
    return text
