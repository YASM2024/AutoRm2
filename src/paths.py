"""Project root and path resolution helpers."""

from __future__ import annotations

import sys
from pathlib import Path


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def get_project_root() -> Path:
    """
    Return the application root for relative paths (config, data, logs).

    - Development: repository root (parent of src/)
    - Frozen exe: directory that contains the .exe
    """
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def resolve_path(path: str | Path, *, base: Path | None = None) -> Path:
    """Resolve relative paths against the project root."""
    p = Path(path)
    if p.is_absolute():
        return p
    root = base if base is not None else get_project_root()
    return (root / p).resolve()
