"""Application name and release banner."""

from __future__ import annotations

APP_NAME = "AutoRm2 - Idle Folder Remover"
RELEASE_DATE = "2026-08-06"
BANNER_BORDER_WIDTH = 38


def print_app_banner() -> None:
    border = "=" * BANNER_BORDER_WIDTH
    print(border)
    print(f"===　{APP_NAME}")
    print(f"===　release: {RELEASE_DATE}")
    print(border)
