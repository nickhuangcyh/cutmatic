"""Schema lookup + validation.

Schemas live next to this package: in the repo at `shared/schemas/`, inside a
skill at `references/schemas/` (copied by tools/sync_shared.py). Validation uses
`jsonschema` when the calling script declares it; otherwise it is skipped with a
one-time warning so lightweight scripts still run.
"""

from __future__ import annotations

import json
import sys
from functools import cache
from pathlib import Path

_PKG = Path(__file__).resolve().parent
_CANDIDATES = [
    _PKG.parent.parent / "schemas",                    # repo: shared/py/editkit -> shared/schemas
    _PKG.parent.parent.parent / "references" / "schemas",  # skill: scripts/_shared/editkit -> references/schemas
]
_warned = False


class SchemaError(ValueError):
    pass


def schema_dir() -> Path:
    for c in _CANDIDATES:
        if c.is_dir():
            return c
    raise FileNotFoundError("schema directory not found; run tools/sync_shared.py")


@cache
def load(name: str) -> dict:
    return json.loads((schema_dir() / f"{name}.schema.json").read_text(encoding="utf-8"))


def validate(data, name: str) -> None:
    global _warned
    try:
        import jsonschema
    except ImportError:
        if not _warned:
            print(f"[editkit] jsonschema not installed; skipping validation of {name}", file=sys.stderr)
            _warned = True
        return
    validator = jsonschema.Draft202012Validator(load(name))
    errors = sorted(validator.iter_errors(data), key=lambda e: list(e.path))
    if errors:
        lines = [f"  {'/'.join(map(str, e.path)) or '<root>'}: {e.message}" for e in errors[:10]]
        raise SchemaError(f"{name} failed validation:\n" + "\n".join(lines))
