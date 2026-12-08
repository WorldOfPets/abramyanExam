"""Small native error dialogs that work without a GUI toolkit dependency."""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys

LOGGER = logging.getLogger(__name__)


def show_error(title: str, message: str) -> None:
    LOGGER.critical("%s: %s", title, message)
    if os.name == "nt":
        try:
            import ctypes

            # MB_ICONERROR | MB_TOPMOST | MB_SETFOREGROUND
            ctypes.windll.user32.MessageBoxW(0, message, title, 0x10 | 0x40000 | 0x10000)
            return
        except Exception:
            LOGGER.debug("Windows message box unavailable", exc_info=True)
    has_display = os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
    zenity = shutil.which("zenity")
    if zenity and has_display:
        try:
            subprocess.run(
                [zenity, "--error", f"--title={title}", f"--text={message}"],
                check=False,
                timeout=30,
            )
            return
        except (OSError, subprocess.TimeoutExpired):
            LOGGER.debug("zenity failed", exc_info=True)
    notify_send = shutil.which("notify-send")
    if notify_send and has_display:
        try:
            subprocess.run(
                [notify_send, "--urgency=critical", title, message],
                check=False,
                timeout=10,
            )
            return
        except (OSError, subprocess.TimeoutExpired):
            LOGGER.debug("notify-send failed", exc_info=True)
    stream = sys.stderr
    if stream is not None:
        print(f"{title}: {message}", file=stream)
