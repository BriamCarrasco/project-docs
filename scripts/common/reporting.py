"""Exit codes, error handling and output shared by the scripts.

Exit codes (the same in every script):
    0  the check ran and found nothing blocking
    1  the check ran and found blocking findings (documentation errors, texts not found, possible drift…)
    2  the check could not run: bad arguments, invalid root, missing file, or an internal error

An internal error is never reported as a documentation error: it exits 2 with "INTERNAL ERROR" on stderr.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from . import security

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_ERROR = 2


class UsageError(Exception):
    """Bad arguments, invalid root, missing input: the check cannot run (exit 2)."""


def setup_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass


def run(main) -> int:
    """Run a script's main() and map failures to the documented exit codes."""
    setup_stdout()
    try:
        return int(main() or 0)
    except UsageError as e:
        print(f"ERROR: {security.redact(str(e))}", file=sys.stderr)
        return EXIT_ERROR
    except KeyboardInterrupt:
        return EXIT_ERROR
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001 - an internal error must not look like a documentation finding
        print(f"INTERNAL ERROR ({type(e).__name__}): {security.redact(str(e))[:300]}", file=sys.stderr)
        return EXIT_ERROR


def resolve_root(path: str) -> Path:
    root = Path(path).expanduser()
    if not root.exists():
        raise UsageError(f"root does not exist: {path}")
    if not root.is_dir():
        raise UsageError(f"root is not a directory: {path}")
    return root.resolve()


def write_json(data, target: str) -> None:
    """target '-' = stdout; otherwise a file path (outside the analysed project, ideally)."""
    text = json.dumps(data, indent=2, ensure_ascii=False, default=lambda o: sorted(o) if isinstance(o, set) else str(o))
    if target == "-":
        print(text)
    else:
        Path(target).write_text(text + "\n", encoding="utf-8")
