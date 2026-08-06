"""Remove target folder entirely."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class RemoveStatus(str, Enum):
    REMOVED = "REMOVED"
    SKIPPED = "SKIPPED"
    FAILED = "FAILED"


@dataclass
class RemoveResult:
    status: RemoveStatus
    path: Path
    detail: str = ""


def remove_folder(target: Path) -> RemoveResult:
    """Delete the target directory tree. Missing path is SKIPPED (success)."""
    if not target.exists():
        return RemoveResult(
            status=RemoveStatus.SKIPPED,
            path=target,
            detail="target does not exist",
        )
    if not target.is_dir():
        return RemoveResult(
            status=RemoveStatus.FAILED,
            path=target,
            detail="target exists but is not a directory",
        )
    try:
        shutil.rmtree(target)
    except OSError as exc:
        return RemoveResult(
            status=RemoveStatus.FAILED,
            path=target,
            detail=str(exc),
        )
    return RemoveResult(status=RemoveStatus.REMOVED, path=target, detail="folder removed")
