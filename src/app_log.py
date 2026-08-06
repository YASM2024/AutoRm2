"""Simple daily file logger for remove runs."""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path


class AppLogger:
    def __init__(self, *, enabled: bool, log_dir: Path) -> None:
        self.enabled = enabled
        self.log_dir = log_dir
        self._path: Path | None = None
        if enabled:
            self.log_dir.mkdir(parents=True, exist_ok=True)
            day = datetime.now().strftime("%Y%m%d")
            self._path = self.log_dir / f"remove_{day}.log"

    def write(self, message: str) -> None:
        line = f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} {message}"
        try:
            print(message)
        except UnicodeEncodeError:
            encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
            safe = message.encode(encoding, errors="replace").decode(encoding, errors="replace")
            print(safe)
        if not self.enabled or self._path is None:
            return
        with self._path.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
