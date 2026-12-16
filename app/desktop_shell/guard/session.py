"""Observe local Linux VT switches without opening a console or changing it."""

from __future__ import annotations

import ctypes
import os
import re
import select
import sys
from collections.abc import Callable
from pathlib import Path
from typing import BinaryIO

_ACTIVE = Path("/sys/class/tty/tty0/active")


def _graphical_vt(x11_root) -> int | None:
    env = os.environ
    if sys.platform != "linux" or any(
        env.get(key) for key in ("WSL_INTEROP", "WSL_DISTRO_NAME", "SSH_CONNECTION")
    ):
        return None
    if env.get("XDG_SEAT", "seat0") != "seat0":
        return None
    if x11_root is not None:
        # A nested X server (including Xvfb) can inherit the host's XDG_VTNR.
        # Ask this X server for its own VT, without creating an atom.
        if not re.fullmatch(r"(?:unix)?:[0-9]+(?:\.[0-9]+)?", env.get("DISPLAY", "")):
            return None
        try:
            from Xlib import Xatom

            atom = x11_root.display.get_atom("XFree86_VT", only_if_exists=True)
            if not atom:
                return None
            prop = x11_root.get_property(atom, Xatom.INTEGER, 0, 1)
            if (
                not prop
                or prop.format != 32
                or prop.bytes_after
                or len(prop.value) != 1
            ):
                return None
            number = str(prop.value[0])
        except Exception:
            return None
    elif (
        env.get("XDG_SESSION_TYPE") == "wayland"
        and env.get("WAYLAND_DISPLAY")
        and env.get("XDG_SEAT") == "seat0"
    ):
        number = env.get("XDG_VTNR", "")
    else:
        return None
    return int(number) if re.fullmatch(r"[1-9][0-9]?", number) else None


def _session_probe(vt: int) -> Callable[[], int] | None:
    """Use logind only when the local session belongs to this display's VT."""
    try:
        login = ctypes.CDLL("libsystemd.so.0")
        session = os.environ.get("XDG_SESSION_ID", "").encode() or None
        number = ctypes.c_uint()
        if (
            login.sd_session_get_vt(session, ctypes.byref(number)) < 0
            or number.value != vt
            or login.sd_session_is_remote(session) != 0
            or login.sd_session_is_active(session) < 0
        ):
            return None
        return lambda: login.sd_session_is_active(session)
    except (AttributeError, OSError, UnicodeError):
        return None


def _read_vt(stream: BinaryIO) -> int:
    stream.seek(0)
    match = re.fullmatch(rb"tty([1-9][0-9]?)\n?", stream.read(16))
    if not match:
        raise ValueError("Invalid active VT")
    return int(match[1])


class SessionMonitor:
    """Serialize access. Any X11 lookup must run on the display owner."""

    def __init__(self) -> None:
        self._console: BinaryIO | None = None
        self._poll = None
        self._session: Callable[[], int] | None = None
        self._vt = 0
        self._here = False

    def start(self, *, x11_root=None) -> bool:
        """Return False if this display has no usable local session source."""
        self.close()
        vt = _graphical_vt(x11_root)
        if vt is None:
            return False
        self._vt = vt
        self._session = _session_probe(vt)
        try:
            self._console = _ACTIVE.open("rb", buffering=0)
            self._here = _read_vt(self._console) == vt
            self._poll = select.poll()
            self._poll.register(self._console, select.POLLPRI)
        except (OSError, ValueError, AttributeError):
            if self._console is not None:
                self._console.close()
            self._console = self._poll = None
        return self._console is not None or self._session is not None

    def sample(self) -> str | None:
        """Return a guard reason, or None when healthy or unsupported."""
        if self._console is not None:
            try:
                # kernfs keeps POLLPRI pending until the next read. Reading
                # only on notification preserves even a quick away-and-back.
                events = self._poll.poll(0)
                if events:
                    if not events[0][1] & select.POLLPRI:
                        return "guard_lost"
                    was_here = self._here
                    self._here = _read_vt(self._console) == self._vt
                    if was_here:
                        return "session_inactive"
                if not self._here:
                    return "session_inactive"
            except (OSError, ValueError):
                return "guard_lost"
        if self._session is not None:
            active = self._session()
            if active == 0:
                return "session_inactive"
            if active < 0 and self._console is None:
                return "guard_lost"
        return None

    def close(self) -> None:
        if self._console is not None:
            self._console.close()
        self._console = self._poll = self._session = None
