"""X11 guard: best-effort root key grabs plus a foreground watchdog.

An active XGrabKeyboard would deliver *all* keys to this Python client and make
the browser unusable.  Instead we grab only the forbidden combinations on the
root window.  Normal typing reaches the browser; a grabbed shortcut is
swallowed.  If the window manager already owns a grab, that shortcut is not
intercepted and the foreground watchdog bans the attempt instead.
"""

from __future__ import annotations

import logging
import os
import threading
import time

import psutil

from app.desktop_shell.guard import BaseGuard
from app.desktop_shell.guard.reporter import Reporter

X11_ATOMS = (
    "_NET_CLIENT_LIST",
    "_NET_ACTIVE_WINDOW",
    "_NET_WM_PID",
)

ALT_KEYS = ("Tab", "F4", "space", "Return", "Left", "Right", "Escape", "Home")
CTRL_KEYS = (
    "w",
    "t",
    "n",
    "r",
    "s",
    "p",
    "u",
    "o",
    "l",
    "j",
    "h",
    "d",
    "e",
    "m",
    "k",
    "Tab",
    "Escape",
    "F5",
    "Delete",
    "Home",
    "End",
    "Page_Up",
    "Page_Down",
    "BackSpace",
)
FUNCTION_KEYS = tuple(f"F{number}" for number in range(1, 13))


class X11Guard(BaseGuard):
    level = "hard"

    def __init__(
        self,
        browser_pid: int,
        reporter: Reporter,
        *,
        logger: logging.Logger | None = None,
    ) -> None:
        if not os.environ.get("DISPLAY"):
            raise RuntimeError("DISPLAY is not set")
        from Xlib import X, display

        self._X = X
        self.display = display.Display()
        self.screen = self.display.screen()
        self.root = self.screen.root
        self.atoms = {name: self.display.intern_atom(name) for name in X11_ATOMS}
        self.browser_pid = browser_pid
        self.reporter = reporter
        self.logger = logger or logging.getLogger(__name__)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._window = None
        self._window_id = 0
        self._window_seen = False
        self._grabs: set[tuple[int, int]] = set()
        self._grabbed = False
        self._pids: set[int] = {browser_pid}
        self._pids_at = 0.0
        self._pids_lock = threading.Lock()
        self._armed = False
        self._last_force = 0.0
        self._last_check = 0.0
        self._num_mask = self._num_lock_mask()

    # ------------------------------------------------------------------ public
    def start(self) -> None:
        self._thread = threading.Thread(
            target=self._loop, name="exam-x11", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5.0)
        if self._thread is not None and self._thread.is_alive():
            self.logger.error("X11 guard thread did not stop; leaving display open")
            return
        self._ungrab()
        try:
            self.display.close()
        except Exception:
            self.logger.debug("X11 display close failed", exc_info=True)

    def wait_for_window(self, timeout: float = 20.0) -> bool:
        # The loop thread owns the display connection. The launcher should not
        # touch it concurrently; the browser window is normally already mapped.
        time.sleep(min(timeout, 2.0))
        return True

    def window_alive(self) -> bool:
        # Before the first successful lookup we cannot distinguish "not mapped
        # yet" from "lost"; the page's focus watchdog remains active.
        return (not self._window_seen) or self._window is not None

    # ------------------------------------------------------------------ windows
    def _process_ids(self) -> set[int]:
        now = time.monotonic()
        with self._pids_lock:
            if now - self._pids_at < 2.0 and self._pids:
                return self._pids
        ids = {self.browser_pid}
        try:
            process = psutil.Process(self.browser_pid)
            ids.update(child.pid for child in process.children(recursive=True))
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
        with self._pids_lock:
            self._pids = ids
            self._pids_at = now
        return ids

    def _find_window(self):
        from Xlib import X

        try:
            prop = self.root.get_full_property(
                self.atoms["_NET_CLIENT_LIST"], X.AnyPropertyType
            )
        except Exception:  # noqa: BLE001
            return None
        if prop is None or not prop.value:
            return None
        pids = self._process_ids()
        for window_id in reversed(list(prop.value)):
            try:
                window = self.display.create_resource_object("window", window_id)
                attrs = window.get_attributes()
                if attrs.map_state != X.IsViewable:
                    continue
                pid_prop = window.get_full_property(
                    self.atoms["_NET_WM_PID"], X.AnyPropertyType
                )
                if pid_prop is None or not pid_prop.value:
                    continue
                if int(pid_prop.value[0]) in pids:
                    return window
            except Exception:
                self.logger.debug("X11 window probe failed", exc_info=True)
                continue
        return None

    def _active_window_id(self) -> int:
        from Xlib import X

        try:
            prop = self.root.get_full_property(
                self.atoms["_NET_ACTIVE_WINDOW"], X.AnyPropertyType
            )
            if prop is not None and prop.value:
                return int(prop.value[0])
        except Exception:
            self.logger.debug("X11 active window probe failed", exc_info=True)
        return 0

    def _num_lock_mask(self) -> int:
        try:
            from Xlib import XK

            keycode = self.display.keysym_to_keycode(
                XK.string_to_keysym("Num_Lock")
            )
            if not keycode:
                return 0
            for index, codes in enumerate(self.display.get_modifier_mapping()):
                if keycode in codes:
                    return 1 << index
        except Exception:
            self.logger.debug("could not detect NumLock mask", exc_info=True)
        return 0

    # ------------------------------------------------------------------ grabs
    def _keycodes(self, names: tuple[str, ...]) -> list[int]:
        from Xlib import XK

        result = []
        for name in names:
            keycode = self.display.keysym_to_keycode(XK.string_to_keysym(name))
            if keycode:
                result.append(keycode)
        return result

    def _install_grabs(self) -> None:
        from Xlib import X

        if self._grabbed:
            return
        combos: list[tuple[int, int]] = []
        alt = X.Mod1Mask
        ctrl = X.ControlMask
        shift = X.ShiftMask
        meta = X.Mod4Mask

        for keycode in self._keycodes(ALT_KEYS):
            combos.append((keycode, alt))
        for keycode in self._keycodes(CTRL_KEYS):
            combos.append((keycode, ctrl))
            combos.append((keycode, ctrl | shift))
        for keycode in self._keycodes(FUNCTION_KEYS + ("Print", "PrintScreen")):
            combos.append((keycode, 0))
        for keycode in self._keycodes(tuple("0123456789")):
            combos.append((keycode, ctrl))
            combos.append((keycode, ctrl | shift))
        for keycode in self._keycodes(("Tab", "Escape", "F4", "space", "Return",
                                       "Left", "Right", "Delete")):
            combos.append((keycode, ctrl | alt))
            combos.append((keycode, ctrl | alt | shift))
        for keycode in self._keycodes(("Tab", "space", "Left", "Right")):
            combos.append((keycode, meta))
        for keycode in self._keycodes(("Super_L", "Super_R")):
            combos.append((keycode, 0))

        masks = (0, X.LockMask, self._num_mask, X.LockMask | self._num_mask)
        installed = 0
        for keycode, modifiers in combos:
            for extra in masks:
                full = modifiers | extra
                if (keycode, full) in self._grabs:
                    continue
                try:
                    self.root.grab_key(
                        keycode,
                        full,
                        False,
                        X.GrabModeAsync,
                        X.GrabModeAsync,
                    )
                    self._grabs.add((keycode, full))
                    installed += 1
                except Exception:
                    # BadAccess means the window manager already owns this
                    # shortcut; the focus watchdog still covers it.
                    self.logger.debug("X11 key grab unavailable", exc_info=True)
                    continue
        try:
            self.display.sync()
        except Exception:
            self.logger.debug("X11 key grab sync failed", exc_info=True)
        self._grabbed = True
        self.logger.info("X11 key grabs installed: %d", installed)

    def _ungrab(self) -> None:
        if not self._grabs:
            self._grabbed = False
            return
        for keycode, modifiers in list(self._grabs):
            try:
                self.root.ungrab_key(keycode, modifiers)
            except Exception:
                self.logger.debug("X11 ungrab failed", exc_info=True)
        self._grabs.clear()
        self._grabbed = False
        try:
            self.display.sync()
        except Exception:
            self.logger.debug("X11 ungrab sync failed", exc_info=True)

    def _force_active(self) -> None:
        from Xlib import X, protocol

        if self._window is None:
            return
        try:
            event = protocol.event.ClientMessage(
                window=self._window,
                client_type=self.atoms["_NET_ACTIVE_WINDOW"],
                data=(32, [2, X.CurrentTime, 0, 0, 0]),
            )
            self.root.send_event(
                event,
                event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask,
            )
            self._window.configure(stack_mode=X.Above)
            self._window.set_input_focus(X.RevertToParent, X.CurrentTime)
            self.display.flush()
        except Exception:
            self.logger.debug("could not re-activate the kiosk window", exc_info=True)

    # ------------------------------------------------------------------ loop
    def _loop(self) -> None:
        from Xlib import X

        started = time.monotonic()
        focus_since: float | None = None
        try:
            while not self._stop.is_set():
                try:
                    while self.display.pending_events():
                        self.display.next_event()
                except Exception:
                    self.logger.exception("X11 event queue failed")
                    break
                try:
                    if self._window is None:
                        self._window = self._find_window()
                        if self._window is not None:
                            self._window_seen = True
                        self._window_id = (
                            self._window.id if self._window is not None else 0
                        )
                    elif not self._window_id:
                        self._window_id = self._window.id
                    now = time.monotonic()
                    if self._window is not None and now - self._last_check >= 1.0:
                        self._last_check = now
                        attrs = self._window.get_attributes()
                        if attrs.map_state != X.IsViewable:
                            self._ungrab()
                            self._window = None
                            self._window_id = 0
                            self._armed = False
                    if self._window is None:
                        self._ungrab()
                        time.sleep(0.3)
                        continue
                    if not self._grabbed:
                        self._install_grabs()
                    active = self._active_window_id()
                    if not self._armed:
                        if active == self._window_id:
                            if focus_since is None:
                                focus_since = now
                            elif now - focus_since >= 0.9:
                                self._armed = True
                                self.logger.info("X11 focus armed")
                        else:
                            focus_since = None
                            if now - started > 1.5 and now - self._last_force > 1.0:
                                self._force_active()
                                self._last_force = now
                    elif active != self._window_id and now - self._last_force > 0.7:
                        self.reporter.report("focus_lost")
                        self._force_active()
                        self._last_force = now
                except Exception:
                    self.logger.exception("X11 guard iteration failed")
                    self._ungrab()
                    self._window = None
                    self._window_id = 0
                    time.sleep(0.5)
                time.sleep(0.1)
        finally:
            self._ungrab()
