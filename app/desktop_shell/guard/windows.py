"""Windows kiosk guard: low-level keyboard/mouse hooks + foreground watchdog."""

from __future__ import annotations

import ctypes
import logging
import threading
import time
from ctypes import wintypes

import psutil

from app.desktop_shell.guard import GUARD_TIMEOUT, BaseGuard, WindowChecks, covers_monitor
from app.desktop_shell.guard.reporter import Reporter
from app.desktop_shell.guard.rules import is_blocked_mouse, is_blocked_vk

WH_KEYBOARD_LL = 13
WH_MOUSE_LL = 14
LLKHF_INJECTED = 0x10
HC_ACTION = 0
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
WM_QUIT = 0x0012
WM_GUARD_PING = 0x8001  # WM_APP + 1, private to the hook thread
WM_GUARD_CHECK = 0x8002
WM_MOUSEMOVE = 0x0200
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_RBUTTONDOWN = 0x0204
WM_RBUTTONUP = 0x0205
WM_MBUTTONDOWN = 0x0207
WM_MBUTTONUP = 0x0208
WM_XBUTTONDOWN = 0x020B
WM_XBUTTONUP = 0x020C
WM_XBUTTONDBLCLK = 0x020D
MOUSE_RELEASE = {
    WM_LBUTTONDOWN: WM_LBUTTONUP,
    WM_RBUTTONDOWN: WM_RBUTTONUP,
    WM_MBUTTONDOWN: WM_MBUTTONUP,
}

EVENT_SYSTEM_MINIMIZESTART = 0x0016
EVENT_OBJECT_DESTROY = 0x8001
EVENT_OBJECT_HIDE = 0x8003
EVENT_OBJECT_CLOAKED = 0x8017
WINEVENT_OUTOFCONTEXT = 0
DWMWA_EXTENDED_FRAME_BOUNDS = 9
DWMWA_CLOAKED = 14
MONITOR_DEFAULTTONULL = 0
WINDOW_EVENTS = {
    EVENT_SYSTEM_MINIMIZESTART: "window_minimized",
    EVENT_OBJECT_HIDE: "window_hidden",
    EVENT_OBJECT_CLOAKED: "window_hidden",
    EVENT_OBJECT_DESTROY: "window_closed",
}

VK_CONTROL = 0x11
VK_MENU = 0x12
VK_SHIFT = 0x10
VK_LWIN = 0x5B
VK_RWIN = 0x5C
VK_APPS = 0x5D
VK_F4 = 0x73
VK_TAB = 0x09
VK_ESCAPE = 0x1B
VK_SPACE = 0x20
VK_RETURN = 0x0D
VK_LEFT = 0x25
VK_RIGHT = 0x27

HWND_TOPMOST = -1
SW_RESTORE = 9
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_SHOWWINDOW = 0x0040
ASFW_ANY = -1

LRESULT = ctypes.c_ssize_t
WPARAM = ctypes.c_size_t
LPARAM = ctypes.c_ssize_t
HHOOK = ctypes.c_void_p
HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, WPARAM, LPARAM)
WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
WINEVENTPROC = ctypes.WINFUNCTYPE(
    None, HHOOK, wintypes.DWORD, wintypes.HWND, wintypes.LONG, wintypes.LONG,
    wintypes.DWORD, wintypes.DWORD,
)


class MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
dwmapi = ctypes.WinDLL("dwmapi", use_last_error=True)

user32.SetWinEventHook.argtypes = [
    wintypes.DWORD, wintypes.DWORD, wintypes.HMODULE, WINEVENTPROC,
    wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
]
user32.SetWinEventHook.restype = HHOOK
user32.UnhookWinEvent.argtypes = [HHOOK]
user32.UnhookWinEvent.restype = wintypes.BOOL
user32.IsIconic.argtypes = [wintypes.HWND]
user32.IsIconic.restype = wintypes.BOOL
user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
user32.MonitorFromWindow.restype = wintypes.HANDLE
user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(MONITORINFO)]
user32.GetMonitorInfoW.restype = wintypes.BOOL
dwmapi.DwmGetWindowAttribute.argtypes = [
    wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
]
dwmapi.DwmGetWindowAttribute.restype = wintypes.LONG

user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
user32.SetWindowsHookExW.restype = HHOOK
user32.CallNextHookEx.argtypes = [HHOOK, ctypes.c_int, WPARAM, LPARAM]
user32.CallNextHookEx.restype = LRESULT
user32.UnhookWindowsHookEx.argtypes = [HHOOK]
user32.UnhookWindowsHookEx.restype = wintypes.BOOL
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.GetMessageW.restype = wintypes.BOOL
user32.PostThreadMessageW.argtypes = [
    wintypes.DWORD,
    wintypes.UINT,
    WPARAM,
    LPARAM,
]
user32.PostThreadMessageW.restype = wintypes.BOOL
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetAncestor.argtypes = [wintypes.HWND, ctypes.c_uint]
user32.GetAncestor.restype = wintypes.HWND
user32.WindowFromPoint.argtypes = [wintypes.POINT]
user32.WindowFromPoint.restype = wintypes.HWND
user32.WindowFromPhysicalPoint.argtypes = [wintypes.POINT]
user32.WindowFromPhysicalPoint.restype = wintypes.HWND
user32.PeekMessageW.argtypes = [
    ctypes.POINTER(wintypes.MSG),
    wintypes.HWND,
    wintypes.UINT,
    wintypes.UINT,
    wintypes.UINT,
]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.IsWindow.argtypes = [wintypes.HWND]
user32.IsWindow.restype = wintypes.BOOL
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetWindowRect.restype = wintypes.BOOL
user32.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
user32.EnumWindows.restype = wintypes.BOOL
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.SetWindowPos.argtypes = [
    wintypes.HWND,
    wintypes.HWND,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.UINT,
]
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.BringWindowToTop.argtypes = [wintypes.HWND]
user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
user32.SwitchToThisWindow.argtypes = [wintypes.HWND, wintypes.BOOL]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE
kernel32.GetCurrentThreadId.restype = wintypes.DWORD


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wintypes.DWORD),
        ("scanCode", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_void_p),
    ]


class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("pt", wintypes.POINT),
        ("mouseData", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_void_p),
    ]


def _down(vk: int) -> bool:
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


def _mouse_inside_window(hwnd: int, point: wintypes.POINT) -> bool:
    # MSLLHOOKSTRUCT.pt uses physical pixels. GetWindowRect can return a
    # smaller, DPI-virtualized rectangle and swallow legitimate button clicks.
    rect = wintypes.RECT()
    result = dwmapi.DwmGetWindowAttribute(
        hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(rect), ctypes.sizeof(rect)
    )
    if result == 0 and rect.left < rect.right and rect.top < rect.bottom:
        return rect.left <= point.x < rect.right and rect.top <= point.y < rect.bottom
    # Some compositors cannot supply a frame during a display change.
    hit = user32.WindowFromPhysicalPoint(point)
    return bool(hit and (hit == hwnd or user32.GetAncestor(hit, 2) == hwnd))  # GA_ROOT


def _covered_by_window(hwnd: int, screen: wintypes.RECT) -> bool:
    """Detect a full-screen window above the kiosk without capturing any pixels."""
    width = screen.right - screen.left
    height = screen.bottom - screen.top
    cover = None
    # A notification or a browser child at one point is not full occlusion.
    # The usual case takes just one hit test and a root-window lookup.
    for x, y in ((5, 5), (1, 1), (9, 1), (1, 9), (9, 9)):
        point = wintypes.POINT(screen.left + x * width // 10, screen.top + y * height // 10)
        hit = user32.WindowFromPoint(point)
        if not hit or hit == hwnd:
            return False
        root = user32.GetAncestor(hit, 2)  # GA_ROOT
        if not root or root == hwnd or (cover is not None and root != cover):
            return False
        cover = root
    rect = wintypes.RECT()
    if not user32.GetWindowRect(cover, ctypes.byref(rect)):
        return False
    return covers_monitor(
        (rect.left, rect.top, rect.right, rect.bottom),
        (screen.left, screen.top, screen.right, screen.bottom),
    )


def window_violation(hwnd: int) -> str | None:
    """Inspect the actual kiosk surface independently of foreground focus."""
    if not user32.IsWindow(hwnd):
        return "window_closed"
    if user32.IsIconic(hwnd):
        return "window_minimized"
    if not user32.IsWindowVisible(hwnd):
        return "window_hidden"
    cloaked = wintypes.DWORD()
    result = dwmapi.DwmGetWindowAttribute(
        hwnd, DWMWA_CLOAKED, ctypes.byref(cloaked), ctypes.sizeof(cloaked)
    )
    if result == 0 and cloaked.value:
        return "window_hidden"
    monitor = user32.MonitorFromWindow(hwnd, MONITOR_DEFAULTTONULL)
    if not monitor:
        return "window_hidden"
    info = MONITORINFO(cbSize=ctypes.sizeof(MONITORINFO))
    bounds = wintypes.RECT()
    if not user32.GetMonitorInfoW(monitor, ctypes.byref(info)) or not user32.GetWindowRect(
        hwnd, ctypes.byref(bounds)
    ):
        return "kiosk_exit"
    screen = info.rcMonitor
    if not covers_monitor(
        (bounds.left, bounds.top, bounds.right, bounds.bottom),
        (screen.left, screen.top, screen.right, screen.bottom),
    ):
        return "kiosk_exit"
    if _covered_by_window(hwnd, screen):
        return "window_hidden"
    return None


class WindowEvents:
    """Receive short minimize/hide cycles even between watchdog samples."""

    def __init__(self, hwnd: int, reporter: Reporter) -> None:
        self.hwnd = hwnd
        self.reporter = reporter
        self._callback = WINEVENTPROC(self._event)
        self._handles: list[int] = []

    def install(self) -> None:
        pid = wintypes.DWORD()
        thread = user32.GetWindowThreadProcessId(self.hwnd, ctypes.byref(pid))
        if not thread or not pid.value:
            raise RuntimeError("The kiosk window is no longer available")
        for event in WINDOW_EVENTS:
            handle = user32.SetWinEventHook(
                event, event, None, self._callback, pid.value, 0, WINEVENT_OUTOFCONTEXT
            )
            if not handle:
                error = ctypes.get_last_error()
                self.close()
                raise ctypes.WinError(error)
            self._handles.append(handle)

    def _event(self, hook, event, hwnd, object_id, child_id, thread, timestamp) -> None:
        if hwnd != self.hwnd or object_id != 0 or child_id != 0:
            return
        reason = WINDOW_EVENTS.get(event)
        if reason:
            self.reporter.report(reason)

    def close(self) -> None:
        for handle in self._handles:
            user32.UnhookWinEvent(handle)
        self._handles.clear()


class WindowsGuard(BaseGuard):
    level = "hard"

    def __init__(
        self,
        browser_pid: int,
        reporter: Reporter,
        *,
        logger: logging.Logger | None = None,
    ) -> None:
        self.browser_pid = browser_pid
        self.reporter = reporter
        self.logger = logger or logging.getLogger(__name__)
        self._stop = threading.Event()
        self._focus_thread: threading.Thread | None = None
        self._hook_thread: threading.Thread | None = None
        self._hook_thread_id = 0
        self._hook_ready = threading.Event()
        self._checks = WindowChecks()
        self._last_hook_ack = 0.0
        self._last_probe = 0.0
        self._keyboard_hook: int | None = None
        self._mouse_hook: int | None = None
        self._keyboard_callback = HOOKPROC(self._keyboard_proc)
        self._mouse_callback = HOOKPROC(self._mouse_proc)
        self._blocked_keys: set[int] = set()
        self._mouse_presses: dict[int, bool] = {}
        self._window: int | None = None
        self._pids: set[int] = {browser_pid}
        self._pids_at = 0.0
        self._pids_lock = threading.Lock()
        self._armed = False

    # ------------------------------------------------------------------ public
    def start(self) -> None:
        self._focus_thread = threading.Thread(
            target=self._focus_loop, name="exam-focus", daemon=True
        )
        self._focus_thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._checks.close()
        if self._hook_thread_id:
            user32.PostThreadMessageW(self._hook_thread_id, WM_QUIT, 0, 0)
        if self._hook_thread is not None:
            self._hook_thread.join(timeout=2.0)
            if self._hook_thread.is_alive():
                self.logger.error("hook thread did not stop; unhooking directly")
        if self._keyboard_hook:
            user32.UnhookWindowsHookEx(self._keyboard_hook)
            self._keyboard_hook = None
        if self._mouse_hook:
            user32.UnhookWindowsHookEx(self._mouse_hook)
            self._mouse_hook = None
        if self._focus_thread is not None:
            self._focus_thread.join(timeout=2.0)

    def wait_for_window(self, timeout: float = 20.0) -> bool:
        # The watchdog pins one HWND. Do not have a second thread select a
        # different browser window while the hooks are being installed.
        return self._hook_ready.wait(timeout) and self.window_alive()

    def window_alive(self) -> bool:
        if not (self._window and user32.IsWindow(self._window)):
            self.reporter.report("window_closed")
            return False
        now = time.monotonic()
        healthy = bool(
            self._hook_thread_id
            and self._focus_thread and self._focus_thread.is_alive()
            and self._hook_thread and self._hook_thread.is_alive()
            and self._keyboard_hook and self._mouse_hook
            and now - self._last_probe < GUARD_TIMEOUT
            and now - self._last_hook_ack < GUARD_TIMEOUT
            and user32.PostThreadMessageW(self._hook_thread_id, WM_GUARD_PING, 0, 0)
        )
        if not healthy:
            self.reporter.report("guard_lost")
        return healthy

    def confirm_window(self) -> str | None:
        if not self._armed or not self.window_alive():
            return "guard_lost"
        return self._checks.request(
            lambda number: bool(user32.PostThreadMessageW(
                self._hook_thread_id, WM_GUARD_CHECK, number, 0
            ))
        )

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

    def _find_window(self) -> int | None:
        pids = self._process_ids()
        found: list[tuple[int, int]] = []

        def callback(hwnd: int, _lparam: int) -> bool:
            if not user32.IsWindowVisible(hwnd):
                return True
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value not in pids:
                return True
            if user32.GetWindowTextLengthW(hwnd) <= 0:
                return True
            rect = wintypes.RECT()
            if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                return True
            area = max(0, rect.right - rect.left) * max(0, rect.bottom - rect.top)
            found.append((area, hwnd))
            return True

        user32.EnumWindows(WNDENUMPROC(callback), 0)
        if not found:
            return None
        found.sort(reverse=True)
        for _area, hwnd in found:
            if user32.IsWindow(hwnd):
                return hwnd
        return None

    def _foreground_pid(self) -> int:
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return 0
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return int(pid.value)

    def _foreground_is_browser(self) -> bool:
        if self._window is None:
            return False
        foreground = user32.GetForegroundWindow()
        if not foreground:
            return False
        root = user32.GetAncestor(foreground, 2)  # GA_ROOT
        return bool(root) and root == self._window

    def _force_foreground(self, hwnd: int) -> None:
        try:
            if user32.IsIconic(hwnd) or not user32.IsWindowVisible(hwnd):
                user32.ShowWindow(hwnd, SW_RESTORE)
            user32.SetWindowPos(
                hwnd,
                ctypes.c_void_p(HWND_TOPMOST),
                0,
                0,
                0,
                0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW,
            )
            user32.BringWindowToTop(hwnd)
            foreground = user32.GetForegroundWindow()
            if foreground != hwnd:
                foreground_thread = user32.GetWindowThreadProcessId(foreground, None)
                current_thread = kernel32.GetCurrentThreadId()
                attached = False
                if foreground_thread and foreground_thread != current_thread:
                    attached = bool(
                        user32.AttachThreadInput(
                            current_thread, foreground_thread, True
                        )
                    )
                user32.SetForegroundWindow(hwnd)
                if attached:
                    user32.AttachThreadInput(
                        current_thread, foreground_thread, False
                    )
            user32.SwitchToThisWindow(hwnd, True)
        except Exception:
            self.logger.exception("could not bring the kiosk window to the foreground")

    # ------------------------------------------------------------------ focus
    def _focus_loop(self) -> None:
        started = time.monotonic()
        focus_since: float | None = None
        resized_since: float | None = None
        last_forced = 0.0
        while not self._stop.is_set():
            try:
                if not psutil.pid_exists(self.browser_pid):
                    break
                hwnd = self._window
                if hwnd is None or not user32.IsWindow(hwnd):
                    if self._armed:
                        self.reporter.report("window_closed")
                        break
                    hwnd = self._find_window()
                    self._window = hwnd
                    focus_since = None
                if hwnd is None:
                    time.sleep(0.3)
                    continue
                now = time.monotonic()
                if not self._armed:
                    if self._foreground_is_browser() and window_violation(hwnd) is None:
                        if focus_since is None:
                            focus_since = now
                        elif now - focus_since >= 0.9:
                            self._armed = True
                            self._last_probe = now
                            self._install_hooks()
                    else:
                        focus_since = None
                        if now - started > 1.5 and now - last_forced > 1.0:
                            self._force_foreground(hwnd)
                            last_forced = now
                else:
                    reason = window_violation(hwnd)
                    self._last_probe = now
                    if reason == "kiosk_exit":
                        # Ignore transient resize frames during a display change.
                        if resized_since is None:
                            resized_since = now
                        if now - resized_since < 0.3:
                            reason = None
                    else:
                        resized_since = None
                    if not reason and not self._foreground_is_browser():
                        reason = "focus_lost"
                    if reason:
                        self.reporter.report(reason)
                        if now - last_forced > 0.7:
                            self._force_foreground(hwnd)
                            last_forced = now
            except Exception:
                self.logger.exception("focus watchdog iteration failed")
                if self._armed:
                    self.reporter.report("guard_lost")
                time.sleep(0.5)
            time.sleep(0.12)

    # ------------------------------------------------------------------ hooks
    def _install_hooks(self) -> None:
        if self._hook_thread is not None and self._hook_thread.is_alive():
            return
        self._hook_ready.clear()
        self._hook_thread = threading.Thread(
            target=self._hook_loop, name="exam-hooks", daemon=True
        )
        self._hook_thread.start()
        self._hook_ready.wait(timeout=3.0)

    def _hook_loop(self) -> None:
        assert self._window is not None
        events = WindowEvents(self._window, self.reporter)
        try:
            events.install()
        except (OSError, RuntimeError):
            self.logger.exception("cannot subscribe to kiosk window events")
            self._hook_ready.set()
            return
        message = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 0)
        self._hook_thread_id = int(kernel32.GetCurrentThreadId())
        module = kernel32.GetModuleHandleW(None)
        self._keyboard_hook = user32.SetWindowsHookExW(
            WH_KEYBOARD_LL, self._keyboard_callback, module, 0
        )
        self._mouse_hook = user32.SetWindowsHookExW(
            WH_MOUSE_LL, self._mouse_callback, module, 0
        )
        if not self._keyboard_hook:
            self.logger.error(
                "SetWindowsHookEx(WH_KEYBOARD_LL) failed: %s",
                ctypes.get_last_error(),
            )
        if not self._mouse_hook:
            self.logger.error(
                "SetWindowsHookEx(WH_MOUSE_LL) failed: %s",
                ctypes.get_last_error(),
            )
        if self._keyboard_hook and self._mouse_hook:
            self.logger.info("Windows keyboard and mouse hooks installed")
        self._last_hook_ack = time.monotonic()
        self._hook_ready.set()
        try:
            while not self._stop.is_set():
                result = user32.GetMessageW(ctypes.byref(message), None, 0, 0)
                if result <= 0:
                    break
                if message.message in (WM_GUARD_PING, WM_GUARD_CHECK) and not message.hWnd:
                    self._last_hook_ack = time.monotonic()
                    if message.message == WM_GUARD_CHECK:
                        # The event pump has now processed earlier queued notices.
                        reason = window_violation(self._window)
                        if not reason and not self._foreground_is_browser():
                            reason = "focus_lost"
                        self._checks.complete(message.wParam, reason)
                    continue
                user32.TranslateMessage(ctypes.byref(message))
                user32.DispatchMessageW(ctypes.byref(message))
        finally:
            self._checks.close()
            events.close()
            if not self._stop.is_set():
                self.reporter.report("guard_lost")
            if self._keyboard_hook:
                user32.UnhookWindowsHookEx(self._keyboard_hook)
                self._keyboard_hook = None
            if self._mouse_hook:
                user32.UnhookWindowsHookEx(self._mouse_hook)
                self._mouse_hook = None

    def _keyboard_proc(self, n_code: int, w_param: int, l_param: int) -> int:
        if n_code == HC_ACTION:
            try:
                event = ctypes.cast(
                    ctypes.c_void_p(l_param), ctypes.POINTER(KBDLLHOOKSTRUCT)
                ).contents
                vk = int(event.vkCode)
                # Filter only OS-marked synthetic Escape in our foreground
                # kiosk. A physical Escape still dismisses editor popups.
                if (
                    vk == VK_ESCAPE and event.flags & LLKHF_INJECTED
                    and self._armed and self._foreground_is_browser()
                ):
                    return 1
                if w_param in (WM_KEYDOWN, WM_SYSKEYDOWN):
                    ctrl = _down(VK_CONTROL)
                    alt = _down(VK_MENU)
                    shift = _down(VK_SHIFT)
                    win = _down(VK_LWIN) or _down(VK_RWIN) or vk in {
                        VK_LWIN,
                        VK_RWIN,
                        VK_APPS,
                    }
                    if is_blocked_vk(vk, ctrl, alt, shift, win):
                        self._blocked_keys.add(vk)
                        return 1
                elif w_param in (WM_KEYUP, WM_SYSKEYUP) and vk in self._blocked_keys:
                    self._blocked_keys.discard(vk)
                    return 1
            except Exception:
                self.logger.debug("keyboard hook error", exc_info=True)
        return int(
            user32.CallNextHookEx(self._keyboard_hook, n_code, w_param, l_param)
        )

    def _mouse_proc(self, n_code: int, w_param: int, l_param: int) -> int:
        if n_code == HC_ACTION and self._window is not None:
            try:
                event = ctypes.cast(
                    ctypes.c_void_p(l_param), ctypes.POINTER(MSLLHOOKSTRUCT)
                ).contents
                if w_param in (WM_XBUTTONDOWN, WM_XBUTTONUP, WM_XBUTTONDBLCLK):
                    button = (int(event.mouseData) >> 16) & 0xFFFF
                    if is_blocked_mouse(button):
                        return 1
                if w_param in MOUSE_RELEASE:
                    inside = _mouse_inside_window(self._window, event.pt)
                    self._mouse_presses[MOUSE_RELEASE[w_param]] = inside
                    if not inside:
                        return 1
                elif w_param in MOUSE_RELEASE.values():
                    # Preserve the press/release pair when a selection or drag
                    # crosses the edge. Never strand a pressed button in Chrome.
                    inside = self._mouse_presses.pop(w_param, None)
                    if inside is None:
                        inside = _mouse_inside_window(self._window, event.pt)
                    if not inside:
                        return 1
            except Exception:
                self.logger.debug("mouse hook error", exc_info=True)
        return int(user32.CallNextHookEx(self._mouse_hook, n_code, w_param, l_param))
