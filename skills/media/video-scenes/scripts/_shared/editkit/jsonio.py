"""Read / write workspace JSON atomically, optionally validating against a schema."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from . import schemas


def read_json(path: str | os.PathLike, schema: str | None = None) -> Any:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if schema:
        schemas.validate(data, schema)
    return data


def write_json(path: str | os.PathLike, data: Any, schema: str | None = None) -> Path:
    """Validate (if a schema name is given), then write via temp file + rename.

    A crash mid-write never leaves a half-written contract file behind, which
    matters because every other skill trusts these files.
    """
    if schema:
        schemas.validate(data, schema)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return path
