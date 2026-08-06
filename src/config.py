"""Load and validate config.ini."""

from __future__ import annotations

import configparser
import re
from dataclasses import dataclass, field
from pathlib import Path

from paths import get_project_root, resolve_path


class ConfigError(Exception):
    """Invalid or incomplete configuration."""


def _strip_value(raw: str) -> str:
    value = raw.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        return value[1:-1].strip()
    return value


def _split_csv(raw: str) -> list[str]:
    if not raw.strip():
        return []
    return [_strip_value(part) for part in raw.split(",") if _strip_value(part)]


def _parse_bool(raw: str, default: bool = False) -> bool:
    value = _strip_value(raw).lower()
    if not value:
        return default
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    raise ConfigError(f"Invalid boolean value: {raw!r}")


def _parse_hhmm(raw: str) -> str:
    """Return normalized HH:MM for schtasks /ST."""
    text = _strip_value(raw)
    match = re.fullmatch(r"(\d{1,2}):(\d{2})", text)
    if not match:
        raise ConfigError(f"Invalid time (expected HH:MM): {raw!r}")
    hour, minute = int(match.group(1)), int(match.group(2))
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ConfigError(f"Invalid time range: {raw!r}")
    return f"{hour:02d}:{minute:02d}"


@dataclass
class AppConfig:
    idle_days: int = 7
    boot_grace_seconds: int = 120
    target_paths: list[Path] = field(
        default_factory=lambda: [Path(r"C:\Users\PC-MIYA-BYOD\Desktop\trash")]
    )
    state_path: Path = field(default_factory=lambda: resolve_path("data/idle_state.json"))
    schedule_task_name: str = "AutoRm2"
    schedule_time: str = "09:30"
    log_enabled: bool = True
    log_dir: Path = field(default_factory=lambda: resolve_path("logs"))
    config_path: Path | None = None


def load_config(config_path: str | Path | None = None) -> AppConfig:
    root = get_project_root()
    path = resolve_path(config_path or "config.ini", base=root)
    if not path.is_file():
        raise ConfigError(f"Config file not found: {path}")

    parser = configparser.ConfigParser()
    try:
        parser.read(path, encoding="utf-8")
    except configparser.Error as exc:
        raise ConfigError(f"Failed to parse config: {exc}") from exc

    def get(section: str, key: str, fallback: str = "") -> str:
        if not parser.has_section(section):
            return fallback
        raw = parser.get(section, key, fallback=fallback)
        return _strip_value(raw)

    def get_int(section: str, key: str, fallback: int) -> int:
        raw = get(section, key, str(fallback))
        if not raw:
            return fallback
        try:
            return int(raw)
        except ValueError as exc:
            raise ConfigError(f"[{section}] {key} must be an integer: {raw!r}") from exc

    cfg = AppConfig(config_path=path)

    cfg.idle_days = get_int("idle", "days", 7)
    if cfg.idle_days <= 0:
        raise ConfigError("[idle] days must be > 0")

    cfg.boot_grace_seconds = get_int("idle", "boot_grace_seconds", 120)
    if cfg.boot_grace_seconds < 0:
        raise ConfigError("[idle] boot_grace_seconds must be >= 0")

    # Prefer paths= (comma-separated). Legacy single path= is also accepted.
    targets_raw = get("target", "paths", "")
    if not targets_raw:
        targets_raw = get("target", "path", "")
    entries = _split_csv(targets_raw)
    if not entries:
        raise ConfigError("[target] paths is required (comma-separated directories)")
    cfg.target_paths = [resolve_path(entry) for entry in entries]

    state = get("state", "path", "data/idle_state.json") or "data/idle_state.json"
    cfg.state_path = resolve_path(state)

    task_name = get("schedule", "task_name", "AutoRm2") or "AutoRm2"
    cfg.schedule_task_name = task_name
    cfg.schedule_time = _parse_hhmm(get("schedule", "time", "09:30") or "09:30")

    if parser.has_section("log"):
        cfg.log_enabled = _parse_bool(get("log", "enabled", "true"), True)
        log_dir = get("log", "log_dir", "logs")
        if cfg.log_enabled and not log_dir:
            raise ConfigError("[log] log_dir is required when enabled = true")
        cfg.log_dir = resolve_path(log_dir or "logs")
    else:
        cfg.log_enabled = False
        cfg.log_dir = resolve_path("logs")

    return cfg
