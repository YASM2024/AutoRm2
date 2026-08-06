"""Install / uninstall Windows scheduled task from config."""

from __future__ import annotations

import argparse
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

_SRC_DIR = Path(__file__).resolve().parent
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from config import AppConfig, ConfigError, load_config
from paths import get_project_root


EXIT_OK = 0
EXIT_PARTIAL = 1
EXIT_CONFIG = 2

WriteFn = Callable[[str], None]


def _emit(message: str, write: WriteFn | None) -> None:
    if write is not None:
        write(message)
    else:
        print(message)


def _run_schtasks(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["schtasks", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def _task_exists(task_name: str) -> bool:
    completed = _run_schtasks(["/Query", "/TN", task_name])
    return completed.returncode == 0


def install_task(cfg: AppConfig, *, write: WriteFn | None = None) -> int:
    root = get_project_root()
    run_bat = root / "run.bat"
    if not run_bat.is_file():
        _emit(f"FAILED: run.bat not found: {run_bat}", write)
        return EXIT_PARTIAL

    # Quote path so spaces work; run.bat cds to its own directory.
    tr = f'"{run_bat}" --no-wait'
    _emit(
        f'Creating scheduled task "{cfg.schedule_task_name}" '
        f"(daily {cfg.schedule_time})...",
        write,
    )
    completed = _run_schtasks(
        [
            "/Create",
            "/TN",
            cfg.schedule_task_name,
            "/SC",
            "DAILY",
            "/ST",
            cfg.schedule_time,
            "/IT",
            "/F",
            "/RL",
            "LIMITED",
            "/TR",
            tr,
        ]
    )
    if completed.returncode != 0:
        err = (completed.stderr or completed.stdout or "").strip()
        _emit(f'FAILED: could not create task "{cfg.schedule_task_name}"', write)
        if err:
            _emit(err, write)
        return EXIT_PARTIAL

    _emit(f'OK: task "{cfg.schedule_task_name}" registered.', write)
    _emit(f"  Trigger : daily at {cfg.schedule_time}", write)
    _emit(f"  Action  : {tr}", write)
    _emit("  Note    : runs only when you are logged on (/IT)", write)
    return EXIT_OK


def uninstall_task(cfg: AppConfig, *, write: WriteFn | None = None) -> int:
    name = cfg.schedule_task_name
    _emit(f'Deleting scheduled task "{name}"...', write)
    if not _task_exists(name):
        _emit(f'SKIPPED: task "{name}" does not exist.', write)
        return EXIT_OK

    completed = _run_schtasks(["/Delete", "/TN", name, "/F"])
    if completed.returncode != 0:
        err = (completed.stderr or completed.stdout or "").strip()
        _emit(f'FAILED: could not delete task "{name}"', write)
        if err:
            _emit(err, write)
        return EXIT_PARTIAL

    _emit(f'OK: task "{name}" deleted.', write)
    return EXIT_OK


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Install or uninstall the AutoRm2 scheduled task."
    )
    parser.add_argument(
        "action",
        choices=("install", "uninstall"),
        help="install or uninstall the scheduled task",
    )
    parser.add_argument(
        "-c",
        "--config",
        default="config.ini",
        help="Path to config file (default: config.ini)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        cfg = load_config(args.config)
    except ConfigError as exc:
        print(f"CONFIG ERROR: {exc}", file=sys.stderr)
        return EXIT_CONFIG

    if args.action == "install":
        return install_task(cfg)
    return uninstall_task(cfg)


if __name__ == "__main__":
    sys.exit(main())
