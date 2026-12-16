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
import select
import threading
import time

import psutil

from app.desktop_shell.guard import GUARD_TIMEOUT, BaseGuard, WindowChecks, covers_monitor
from app.desktop_shell.guard.reporter import Reporter
from app.desktop_shell.guard.session import SessionMonitor
from app.desktop_shell.guard.x11_input import InputSources
from app.desktop_shell.guard.x11_windows import (
    OVERLAY_GRACE,
    SCAN_INTERVAL,
    WINDOW_ATOMS,
    WindowInventory,
)

X11_ATOMS = (
    "_NET_CLIENT_LIST",
    "_NET_ACTIVE_WINDOW",
    "_NET_WM_PID",
    "_NET_WM_STATE",
    "_NET_WM_STATE_HIDDEN",
    "_NET_WM_STATE_FULLSCREEN",
    "WM_STATE",
) + WINDOW_ATOMS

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
        self._inventory = WindowInventory(self.display, self.root, self.atoms)
        self._session = SessionMonitor()
        self._sources = InputSources()
        self.browser_pid = browser_pid
        self.reporter = reporter
        self.logger = logger or logging.getLogger(__name__)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._window = None
        self._window_id = 0
        self._frame_id = 0
        self._window_pid = 0
        self._dirty = True
        self._scan_at = 0.0
        self._overlay_since: float | None = None
        self._print_keys: set[int] = set()
        self._snip_keys: set[int] = set()
        self._cover = None
        self._uncover_at = 0.0
        self._large_popups: set[int] = set()
        self._ready = threading.Event()
        self._checks = WindowChecks()
        self._obscured = False
        self._monitors: list[tuple[int, int, int, int]] = []
        self._monitors_at = 0.0
        self._resize_since: float | None = None
        self._fullscreen_seen = False
        self._grabs: set[tuple[int, int]] = set()
        self._grabbed = False
        self._pids: set[int] = {browser_pid}
        self._pids_at = 0.0
        self._pids_lock = threading.Lock()
        self._armed = False
        self._last_force = 0.0
        self._last_probe = 0.0
        self._num_mask = self._num_lock_mask()

    # ------------------------------------------------------------------ public
    def start(self) -> None:
        self._thread = threading.Thread(
            target=self._loop, name="exam-x11", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._checks.close()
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
        return self._ready.wait(timeout) and self.window_alive()

    def confirm_window(self) -> str | None:
        # Xlib remains on its owning thread even when grading runs in parallel.
        if not self._armed or not self.window_alive():
            return "guard_lost"
        return self._checks.request()

    def window_alive(self) -> bool:
        healthy = bool(
            self._thread and self._thread.is_alive() and self._window is not None
            and time.monotonic() - self._last_probe < GUARD_TIMEOUT
        )
        if not healthy:
            self.reporter.report("guard_lost")
        return healthy

    # ------------------------------------------------------------------ windows
    def _process_ids(self, *, refresh: bool = False) -> set[int]:
        now = time.monotonic()
        with self._pids_lock:
            if not refresh and now - self._pids_at < 2.0 and self._pids:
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
        return self._inventory.find(self._process_ids())

    def _pin(self, window) -> None:
        X = self._X
        self._window = window
        self._window_id = window.id
        self._frame_id = self._inventory.frame(window).id
        self._window_pid = self._inventory.owner(window)
        self._obscured = self._fullscreen_seen = False
        self._overlay_since = self._resize_since = None
        self._dirty = True
        window.change_attributes(event_mask=(
            X.StructureNotifyMask | X.FocusChangeMask
            | X.VisibilityChangeMask | X.PropertyChangeMask
        ))
        sources = self._sources.attach(self.display, window)
        self.logger.info("X11 input source detection: %s", sources)
        self.display.sync()

    def _prepare_cover(self) -> None:
        # A local opaque child is ready before the exam. Mapping it does not
        # require a round trip through HTTP or the Chromium rendering thread.
        # It never covers another application's window or takes input focus.
        X = self._X
        size = self._window.get_geometry()
        self._cover = self._window.create_window(
            0, 0, size.width, size.height, 0, X.CopyFromParent,
            X.InputOutput, X.CopyFromParent,
            background_pixel=0xFF10141B & ((1 << size.depth) - 1),
            override_redirect=True,
        )
        self.display.sync()

    def _conceal(self) -> None:
        if self._cover is not None:
            left, top, right, bottom = self._bounds
            self._cover.configure(width=right - left, height=bottom - top, stack_mode=self._X.Above)
            self._cover.map()
            self.display.flush()
            self._uncover_at = time.monotonic() + 2.0
        self.reporter.conceal()

    def _uncover(self) -> None:
        if self._uncover_at and time.monotonic() >= self._uncover_at:
            self._cover.unmap()
            self.display.flush()
            self._uncover_at = 0.0

    def _has_focus(self) -> bool:
        if self._active_window_id() != self._window_id:
            return False
        focus = self.display.get_input_focus().focus
        # The WM's advertised active window can lag behind actual keyboard
        # focus. Accept Chromium's own child tree and pointer-root focus.
        if focus == self._X.PointerRoot:
            focus = self.root.query_pointer().child
            return getattr(focus, "id", None) in (self._frame_id, self._window_id)
        for _ in range(32):
            if getattr(focus, "id", None) == self._window_id:
                return True
            if not focus or focus == self.root:
                break
            focus = focus.query_tree().parent
        return False

    def _active_window_id(self) -> int:
        from Xlib import X

        try:
            prop = self.root.get_property(
                self.atoms["_NET_ACTIVE_WINDOW"], X.AnyPropertyType, 0, 1
            )
            if prop is not None and prop.format == 32 and not prop.bytes_after and prop.value:
                return int(prop.value[0])
        except Exception:
            self.logger.debug("X11 active window probe failed", exc_info=True)
        return 0

    def _state_flags(self):
        state = self._window.get_property(
            self.atoms["_NET_WM_STATE"], self._X.AnyPropertyType, 0, 64
        )
        if state is not None and (state.format != 32 or state.bytes_after):
            raise RuntimeError("Invalid EWMH window state")
        return state.value if state is not None else ()

    def _is_minimized(self, flags) -> bool:
        if self.atoms["_NET_WM_STATE_HIDDEN"] in flags:
            return True
        # ICCCM window managers can expose IconicState before EWMH is updated.
        wm = self._window.get_property(self.atoms["WM_STATE"], self._X.AnyPropertyType, 0, 2)
        return bool(wm is not None and len(wm.value) and wm.value[0] == 3)

    def _monitor_bounds(self) -> list[tuple[int, int, int, int]]:
        # A single X root can span several physical screens.
        if hasattr(self.root, "xrandr_get_monitors"):
            try:
                monitors = [
                    (m.x, m.y, m.x + m.width_in_pixels, m.y + m.height_in_pixels)
                    for m in self.root.xrandr_get_monitors().monitors
                    if m.width_in_pixels > 0 and m.height_in_pixels > 0
                ]
                if monitors:
                    return monitors
            except Exception:
                self.logger.debug("RandR monitor layout unavailable", exc_info=True)
        if hasattr(self.display, "xinerama_query_screens"):
            try:
                screens = [
                    (m.x, m.y, m.x + m.width, m.y + m.height)
                    for m in self.display.xinerama_query_screens().screens
                    if m.width > 0 and m.height > 0
                ]
                if screens:
                    return screens
            except Exception:
                self.logger.debug("Xinerama layout unavailable", exc_info=True)
        root = self.root.get_geometry()
        return [(0, 0, root.width, root.height)]

    def _covers_monitor(self) -> bool:
        # A reparenting window manager gives client coordinates relative to
        # its frame. Translate to root coordinates before comparing monitors.
        size = self._window.get_geometry()
        origin = self.root.translate_coords(self._window, 0, 0)
        if not origin.same_screen:
            return False
        bounds = (origin.x, origin.y, origin.x + size.width, origin.y + size.height)
        self._bounds = bounds
        at = time.monotonic()
        if not self._monitors or at - self._monitors_at >= 1:
            self._monitors = self._monitor_bounds()
            self._monitors_at = at
        if any(covers_monitor(bounds, monitor) for monitor in self._monitors):
            return True
        # Re-read monitor layout on the next sample after a display change.
        self._monitors = []
        return False

    def _window_violation(self) -> str | None:
        flags = self._state_flags()
        if self._is_minimized(flags):
            return "window_minimized"
        if self._obscured or self._window.get_attributes().map_state != self._X.IsViewable:
            return "window_hidden"
        if self.atoms["_NET_WM_STATE_FULLSCREEN"] in flags:
            self._fullscreen_seen = True
        elif self._fullscreen_seen:
            return "kiosk_exit"
        if self._covers_monitor():
            self._resize_since = None
        elif not self._armed:
            return "kiosk_exit"
        elif self._resize_since is None:
            self._resize_since = time.monotonic()
        elif time.monotonic() - self._resize_since >= 0.3:
            return "kiosk_exit"
        return None

    def _inspect_windows(self, *, fresh: bool) -> str | None:
        now = time.monotonic()
        if not (fresh or self._dirty or now - self._scan_at >= SCAN_INTERVAL):
            return None
        self._dirty = False
        self._scan_at = now
        reason = self._inventory.inspect(
            self._window, self._window_pid, self._process_ids(refresh=fresh), self._bounds
        )
        if reason != "window_overlay":
            self._overlay_since = None
            return reason
        if self._overlay_since is None:
            self._overlay_since = now
            if self._armed:
                self._conceal()
        if not self._armed or now - self._overlay_since >= OVERLAY_GRACE:
            return reason
        return None

    def _handle_event(self, event) -> None:
        X = self._X
        if self._sources.synthetic(event, self._window_id) and self._armed:
            self.reporter.report("automated_input")
            return
        if event.type == X.KeyPress:
            if self._armed and (event.detail in self._print_keys or (
                event.detail in self._snip_keys and event.state & X.Mod4Mask
                and event.state & X.ShiftMask
            )):
                self._conceal()
            return
        window = getattr(event, "window", None)
        xid = getattr(window, "id", None)
        if self._armed and xid and xid != self._window_id:
            # With compositing there may be no VisibilityNotify, and a
            # short-lived layer may already be gone by the next round trip.
            # Geometry alone warrants covering the page, not a student ban.
            if event.type in (X.CreateNotify, X.ConfigureNotify) and getattr(event, "override", False):
                bounds = (event.x, event.y, event.x + event.width, event.y + event.height)
                if covers_monitor(bounds, self._bounds):
                    self._large_popups.add(xid)
                else:
                    self._large_popups.discard(xid)
            elif event.type == X.DestroyNotify:
                self._large_popups.discard(xid)
            elif event.type == X.MapNotify and xid in self._large_popups:
                self._conceal()
        if event.type in (X.MapNotify, X.UnmapNotify, X.DestroyNotify,
                          X.ConfigureNotify, X.ReparentNotify, X.CirculateNotify):
            self._dirty = True
        elif event.type == X.PropertyNotify and event.atom in self.atoms.values():
            self._dirty = True
        if xid != self._window_id:
            if self._armed and xid == self._frame_id and event.type == X.UnmapNotify:
                self.reporter.report("window_hidden")
            elif (self._armed and event.type == X.MapNotify and xid
                  and self._inventory.browser_window(window, self._process_ids())):
                self.reporter.report("extra_window")
            return
        if event.type == self._X.VisibilityNotify:
            self._obscured = event.state == self._X.VisibilityFullyObscured
        if not self._armed:
            return
        if (event.type == X.FocusOut and event.mode == X.NotifyGrab
                and event.detail != X.NotifyInferior):
            # A WM that owns PrintScreen can receive the whole shortcut.
            # Cover the page during the grab without treating a grab as a ban.
            self._conceal()
            return
        if event.type == self._X.DestroyNotify:
            self.reporter.report("window_closed")
            self._stop.set()
            return
        if event.type == self._X.UnmapNotify or (
            event.type == self._X.VisibilityNotify
            and event.state == self._X.VisibilityFullyObscured
        ):
            reason = "window_hidden"
        elif (
            event.type == self._X.FocusOut
            and event.mode == self._X.NotifyNormal
            and event.detail != self._X.NotifyInferior
        ):
            reason = "focus_lost"
        else:
            return
        # Never discard the original event, even after an immediate remap.
        try:
            if self._is_minimized(self._state_flags()):
                reason = "window_minimized"
        except Exception:
            self.logger.debug("X11 window state unavailable after event", exc_info=True)
        self.reporter.report(reason)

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
        from Xlib import X, error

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
        for keycode in self._keycodes(FUNCTION_KEYS):
            combos.append((keycode, 0))
        self._print_keys = set(self._keycodes(("Print", "PrintScreen")))
        self._snip_keys = set(self._keycodes(("s",)))
        for keycode in self._print_keys:
            for modifier in (0, ctrl, alt, meta, ctrl | alt, ctrl | meta, alt | meta, ctrl | alt | meta):
                combos.extend(((keycode, modifier), (keycode, modifier | shift)))
        for keycode in self._snip_keys:
            combos.append((keycode, meta | shift))
        for keycode in self._keycodes(tuple("0123456789")):
            combos.append((keycode, ctrl))
            combos.append((keycode, ctrl | shift))
        for keycode in self._keycodes(("Tab", "Escape", "F4", "space", "Return",
                                       "Left", "Right", "Delete")):
            combos.append((keycode, ctrl | alt))
            combos.append((keycode, ctrl | alt | shift))
        for keycode in self._keycodes(("Tab", "space", "Left", "Right", "Down", "d", "m", "h")):
            combos.append((keycode, meta))
        for keycode in self._keycodes(("Super_L", "Super_R")):
            combos.append((keycode, 0))

        masks = (0, X.LockMask, self._num_mask, X.LockMask | self._num_mask)
        requested = {}
        for keycode, modifiers in combos:
            for extra in masks:
                full = modifiers | extra
                if (keycode, full) in requested:
                    continue
                try:
                    failed = error.CatchError(error.BadAccess)
                    self.root.grab_key(
                        keycode,
                        full,
                        False,
                        X.GrabModeAsync,
                        X.GrabModeAsync,
                        onerror=failed,
                    )
                    requested[keycode, full] = failed
                except Exception:
                    # BadAccess means the window manager already owns this
                    # shortcut; the focus watchdog still covers it.
                    self.logger.debug("X11 key grab unavailable", exc_info=True)
                    continue
        # X11 reports a key already held by the WM asynchronously at sync.
        self.display.sync()
        self._grabs = {key for key, result in requested.items() if not result.get_error()}
        self._grabbed = True
        self.logger.info("X11 key grabs installed: %d/%d", len(self._grabs), len(requested))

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
        from Xlib import X, error, protocol

        if self._window is None:
            return
        try:
            if self._inventory.owner(self._window) != self._window_pid:
                return
            if self._window.get_attributes().map_state != X.IsViewable:
                self._window.map()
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
            if self._window.get_attributes().map_state == X.IsViewable:
                self._window.set_input_focus(
                    X.RevertToParent, X.CurrentTime, onerror=error.CatchError(error.BadMatch)
                )
            self.display.flush()
        except Exception:
            self.logger.debug("could not re-activate the kiosk window", exc_info=True)

    # ------------------------------------------------------------------ loop
    def _loop(self) -> None:
        from Xlib import X

        started = time.monotonic()
        focus_since: float | None = None
        try:
            self.root.change_attributes(event_mask=X.SubstructureNotifyMask | X.PropertyChangeMask)
            supported = self._session.start(x11_root=self.root)
            self.logger.info("Local VT monitoring: %s", supported)
            while not self._stop.is_set():
                try:
                    check = self._checks.pending()
                    if check:
                        # Round-trip on the connection that owns the event queue.
                        self.display.sync()
                        self._monitors = []
                    while self.display.pending_events() and not self._stop.is_set():
                        self._handle_event(self.display.next_event())
                    if self._stop.is_set():
                        break
                    self._uncover()
                    if self._window is None:
                        candidate = self._find_window()
                        if candidate is None:
                            self._stop.wait(0.25)
                            continue
                        self._pin(candidate)
                    if not self._grabbed:
                        self._install_grabs()
                    session = self._session.sample()
                    reason = session or self._window_violation()
                    if not reason and self._resize_since is None:
                        reason = self._inspect_windows(fresh=bool(check) or not self._armed)
                    if not reason and not self._has_focus():
                        reason = "focus_lost"
                    now = time.monotonic()
                    self._last_probe = now
                    settling = self._resize_since is not None or self._overlay_since is not None
                    if check and (reason or not settling):
                        # Notices arriving during an inventory scan must be
                        # latched before a submission can take the clean path.
                        self.display.sync()
                        while self.display.pending_events() and not self._stop.is_set():
                            self._handle_event(self.display.next_event())
                        if self._stop.is_set():
                            break
                        reason = reason or self._session.sample()
                        if reason or not self._dirty:
                            self._checks.complete(check, reason)
                    if not self._armed:
                        if not reason and not settling:
                            if focus_since is None:
                                focus_since = now
                            elif now - focus_since >= 0.9:
                                self._prepare_cover()
                                self._armed = True
                                self._ready.set()
                                self.logger.info("X11 focus armed")
                        else:
                            focus_since = None
                            if (not session and reason != "extra_window"
                                    and now - started > 1.5 and now - self._last_force > 1.0):
                                self._force_active()
                                self._last_force = now
                    elif reason:
                        self.reporter.report(reason)
                        if (not session and reason not in ("extra_window", "window_closed")
                                and now - self._last_force > 0.7):
                            self._force_active()
                            self._last_force = now
                except Exception:
                    self.logger.exception("X11 guard iteration failed")
                    if self._armed:
                        self.reporter.report("guard_lost")
                        break
                    self._ungrab()
                    self._window = None
                    self._window_id = self._frame_id = 0
                    focus_since = None
                    self._stop.wait(0.5)
                if not self.display.pending_events():
                    select.select([self.display], [], [], 0.1)
        except Exception:
            self.logger.exception("X11 guard connection failed")
            if self._armed:
                self.reporter.report("guard_lost")
        finally:
            self._checks.close()
            self._session.close()
            self._ungrab()
