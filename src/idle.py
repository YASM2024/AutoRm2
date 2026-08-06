"""Idle detection via GetLastInputInfo and persisted wall-clock state."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

try:
    import ctypes
    from ctypes import wintypes
except ImportError:  # pragma: no cover - non-Windows
    ctypes = None  # type: ignore[assignment]
    wintypes = None  # type: ignore[assignment]


class IdleError(Exception):
    """Idle state or last-input query failed."""


@dataclass
class IdleState:
    last_activity_at: datetime

    def idle_for(self, now: datetime | None = None) -> timedelta:
        now = now or datetime.now().astimezone()
        return now - self.last_activity_at


@dataclass
class SessionInput:
    idle_ms: int
    uptime_ms: int
    meaningful: bool
    last_input_at: datetime | None


def query_session_input(
    *,
    boot_grace_seconds: int,
    now: datetime | None = None,
) -> SessionInput:
    """
    Read GetLastInputInfo / tick counts.

    Input near boot/logon (idle ≈ uptime within boot_grace) is not meaningful.
    """
    if ctypes is None or wintypes is None:
        raise IdleError("ctypes/wintypes unavailable (Windows required)")

    now = now or datetime.now().astimezone()

    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]

    info = LASTINPUTINFO()
    info.cbSize = ctypes.sizeof(LASTINPUTINFO)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        raise IdleError("GetLastInputInfo failed")

    tick = int(ctypes.windll.kernel32.GetTickCount())
    idle_ms = (tick - int(info.dwTime)) & 0xFFFFFFFF
    uptime_ms = int(ctypes.windll.kernel32.GetTickCount64())
    grace_ms = max(0, boot_grace_seconds) * 1000

    # No clear post-boot user input yet (includes fresh boot / auto-logon noise).
    if idle_ms + grace_ms >= uptime_ms:
        return SessionInput(
            idle_ms=idle_ms,
            uptime_ms=uptime_ms,
            meaningful=False,
            last_input_at=None,
        )

    last_input_at = now - timedelta(milliseconds=idle_ms)
    return SessionInput(
        idle_ms=idle_ms,
        uptime_ms=uptime_ms,
        meaningful=True,
        last_input_at=last_input_at,
    )


def _parse_datetime(raw: str) -> datetime:
    dt = datetime.fromisoformat(raw)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=datetime.now().astimezone().tzinfo)
    return dt


def load_state(path: Path) -> IdleState | None:
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise IdleError(f"Failed to read state: {exc}") from exc
    if not isinstance(payload, dict):
        raise IdleError("State file root must be an object")

    activity_raw = payload.get("last_activity_at")
    if not activity_raw:
        raise IdleError("State missing last_activity_at")
    try:
        last_activity_at = _parse_datetime(str(activity_raw))
    except ValueError as exc:
        raise IdleError(f"Invalid last_activity_at: {activity_raw!r}") from exc
    return IdleState(last_activity_at=last_activity_at)


def save_state(path: Path, state: IdleState) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload: dict[str, Any] = {
        "last_activity_at": state.last_activity_at.isoformat(timespec="seconds"),
    }
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def evaluate_idle(
    *,
    state_path: Path,
    idle_days: int,
    boot_grace_seconds: int = 120,
    now: datetime | None = None,
) -> tuple[IdleState, bool, bool, SessionInput]:
    """
    Update idle state from GetLastInputInfo and decide whether to remove.

    Returns (state, should_remove, activity_detected, session).
    First run initializes last_activity_at to now and does not remove.
    """
    now = now or datetime.now().astimezone()
    session = query_session_input(boot_grace_seconds=boot_grace_seconds, now=now)
    existing = load_state(state_path)

    if existing is None:
        state = IdleState(last_activity_at=now)
        save_state(state_path, state)
        return state, False, False, session

    activity_detected = False
    last_activity_at = existing.last_activity_at
    if session.meaningful and session.last_input_at is not None:
        if session.last_input_at > last_activity_at:
            last_activity_at = session.last_input_at
            activity_detected = True

    state = IdleState(last_activity_at=last_activity_at)
    save_state(state_path, state)

    threshold = timedelta(days=idle_days)
    should_remove = state.idle_for(now) >= threshold
    return state, should_remove, activity_detected, session
