"""AutoRm2 — remove target folder after prolonged input idle."""

from __future__ import annotations

import argparse
import sys
import traceback
from pathlib import Path

# Allow running as `python src/main.py` without installing a package.
_SRC_DIR = Path(__file__).resolve().parent
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from app_log import AppLogger
from config import AppConfig, ConfigError, load_config
from idle import IdleError, evaluate_idle
from remove import RemoveStatus, remove_folder
from task_sched import uninstall_task
from version import print_app_banner


EXIT_OK = 0
EXIT_PARTIAL = 1
EXIT_CONFIG = 2


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Remove a folder after prolonged keyboard/mouse inactivity."
    )
    parser.add_argument(
        "-c",
        "--config",
        default="config.ini",
        help="Path to config file (default: config.ini)",
    )
    parser.add_argument(
        "--no-wait",
        action="store_true",
        help="Do not wait for Enter at exit",
    )
    return parser.parse_args(argv)


def _wait_if_needed(no_wait: bool) -> None:
    if no_wait:
        return
    try:
        input("Press Enter to exit...")
    except EOFError:
        pass


def run(cfg: AppConfig, log: AppLogger) -> int:
    try:
        state, should_remove, activity_detected, session = evaluate_idle(
            state_path=cfg.state_path,
            idle_days=cfg.idle_days,
            boot_grace_seconds=cfg.boot_grace_seconds,
        )
    except IdleError as exc:
        log.write(f"ERROR: idle evaluation failed: {exc}")
        return EXIT_PARTIAL

    idle_days = state.idle_for().total_seconds() / 86400.0
    log.write(
        f"session_idle_ms={session.idle_ms} uptime_ms={session.uptime_ms} "
        f"meaningful={'yes' if session.meaningful else 'no'} "
        f"activity={'yes' if activity_detected else 'no'} "
        f"last_activity={state.last_activity_at.isoformat(timespec='seconds')} "
        f"idle_days={idle_days:.2f} threshold={cfg.idle_days}"
    )

    if not should_remove:
        targets = ", ".join(str(p) for p in cfg.target_paths)
        log.write(f"SKIPPED idle below threshold; targets={targets}")
        return EXIT_OK

    any_failed = False
    for target in cfg.target_paths:
        result = remove_folder(target)
        log.write(f"{result.status.value} {result.path} {result.detail}".strip())
        if result.status == RemoveStatus.FAILED:
            any_failed = True

    if any_failed:
        return EXIT_PARTIAL

    # All targets handled — stop monitoring by removing the scheduled task.
    log.write("Idle threshold met; uninstalling scheduled task")
    uninstall_code = uninstall_task(cfg, write=log.write)
    if uninstall_code != EXIT_OK:
        return EXIT_PARTIAL
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    print_app_banner()
    args = parse_args(argv)
    try:
        cfg = load_config(args.config)
    except ConfigError as exc:
        print(f"CONFIG ERROR: {exc}", file=sys.stderr)
        _wait_if_needed(args.no_wait)
        return EXIT_CONFIG

    log = AppLogger(enabled=cfg.log_enabled, log_dir=cfg.log_dir)
    log.write(f"Config: {cfg.config_path}")
    log.write(f"Targets: {', '.join(str(p) for p in cfg.target_paths)}")
    log.write(f"State: {cfg.state_path}")
    try:
        code = run(cfg, log)
    except Exception as exc:  # noqa: BLE001 — top-level guard
        log.write(f"ERROR: unexpected failure: {exc}")
        log.write(traceback.format_exc())
        code = EXIT_PARTIAL
    log.write(f"Exit code: {code}")
    _wait_if_needed(args.no_wait)
    return code


if __name__ == "__main__":
    sys.exit(main())
