"""Native proctoring guards for the desktop kiosk shell."""

from __future__ import annotations

import logging
import os
import sys
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.desktop_shell.guard.reporter import Reporter

LOGGER = logging.getLogger(__name__)


def capability() -> str:
    """Return ``hard``, ``focus`` or ``off`` for the current session."""
    if os.name == "nt":
        return "hard"
    if sys.platform.startswith("linux"):
        if os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland" or os.environ.get(
            "WAYLAND_DISPLAY"
        ):
            return "focus"
        try:
            import Xlib.display  # noqa: F401
        except Exception:  # noqa: BLE001
            return "focus"
        if not os.environ.get("DISPLAY"):
            return "focus"
        return "hard"
    return "focus"


def notice(level: str) -> str:
    if level == "hard":
        return "Аппаратная блокировка клавиатуры и указателя активна."
    if level == "off":
        return "Аппаратная защита отключена в режиме отладки."
    return (
        "Аппаратная блокировка клавиш недоступна в этой сессии (Wayland или нет X11). "
        "Alt+Tab и потеря фокуса приводят к бану, но не блокируются на уровне ОС."
    )


class BaseGuard:
    level = "focus"

    def start(self) -> None:
        raise NotImplementedError

    def stop(self) -> None:
        raise NotImplementedError

    def wait_for_window(self, timeout: float = 20.0) -> bool:
        return True

    def window_alive(self) -> bool:
        return True


class NullGuard(BaseGuard):
    level = "off"

    def start(self) -> None:
        LOGGER.warning("native guard disabled (--no-guard)")

    def stop(self) -> None:
        return


class FallbackGuard(BaseGuard):
    level = "focus"

    def __init__(self, browser_pid: int) -> None:
        self.browser_pid = browser_pid

    def start(self) -> None:
        LOGGER.warning(
            "native keyboard/pointer grab unavailable; relying on focus-loss bans"
        )

    def stop(self) -> None:
        return


def create_guard(
    browser_pid: int,
    reporter: Reporter,
    *,
    enabled: bool = True,
    logger: logging.Logger | None = None,
) -> BaseGuard:
    logger = logger or LOGGER
    if not enabled:
        return NullGuard()
    level = capability()
    if os.name == "nt":
        from app.desktop_shell.guard.windows import WindowsGuard

        return WindowsGuard(browser_pid, reporter, logger=logger)
    if sys.platform.startswith("linux") and level == "hard":
        try:
            from app.desktop_shell.guard.x11 import X11Guard

            return X11Guard(browser_pid, reporter, logger=logger)
        except Exception:
            logger.exception("cannot initialise the X11 guard, falling back to focus-only")
    return FallbackGuard(browser_pid)


__all__ = [
    "BaseGuard",
    "FallbackGuard",
    "NullGuard",
    "capability",
    "create_guard",
    "notice",
]
