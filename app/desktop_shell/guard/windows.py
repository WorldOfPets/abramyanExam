"""Windows kiosk guard: low-level keyboard/mouse hooks + foreground watchdog."""

from __future__ import annotations

import ctypes
import logging
import threading
import time
from ctypes import wintypes

import psutil

from app.desktop_shell.guard import BaseGuard
from app.desktop_shell.guard.reporter import Reporter
from app.desktop_shell.guard.rules import is_blocked_mouse, is_blocked_vk

WH_KEYBOARD_LL = 13
WH_MOUSE_LL = 14
HC_ACTION = 0
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
WM_QUIT = 0x0012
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

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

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
        self._keyboard_hook: int | None = None
        self._mouse_hook: int | None = None
        self._keyboard_callback = HOOKPROC(self._keyboard_proc)
        self._mouse_callback = HOOKPROC(self._mouse_proc)
        self._blocked_keys: set[int] = set()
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
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline and not self._stop.is_set():
            window = self._find_window()
            if window is not None:
                self._window = window
                return True
            time.sleep(0.25)
        return False

    def window_alive(self) -> bool:
        return self._window is not None and bool(user32.IsWindow(self._window))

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
        last_forced = 0.0
        while not self._stop.is_set():
            try:
                if not psutil.pid_exists(self.browser_pid):
                    break
                hwnd = self._window
                if hwnd is None or not user32.IsWindow(hwnd):
                    hwnd = self._find_window()
                    self._window = hwnd
                if hwnd is None:
                    time.sleep(0.3)
                    continue
                now = time.monotonic()
                if not self._armed:
                    if self._foreground_is_browser():
                        if focus_since is None:
                            focus_since = now
                        elif now - focus_since >= 0.9:
                            self._armed = True
                            self._install_hooks()
                    else:
                        focus_since = None
                        if now - started > 1.5 and now - last_forced > 1.0:
                            self._force_foreground(hwnd)
                            last_forced = now
                elif not self._foreground_is_browser() and now - last_forced > 0.7:
                    self.reporter.report("focus_lost")
                    self._force_foreground(hwnd)
                    last_forced = now
            except Exception:
                self.logger.exception("focus watchdog iteration failed")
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
        # Create the thread message queue before publishing the thread ID so
        # stop() cannot race a not-yet-created queue with PostThreadMessage.
        message = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 0)
        self._hook_ready.set()
        try:
            while True:
                result = user32.GetMessageW(ctypes.byref(message), None, 0, 0)
                if result <= 0:
                    break
                user32.TranslateMessage(ctypes.byref(message))
                user32.DispatchMessageW(ctypes.byref(message))
        finally:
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
                if w_param in {
                    WM_LBUTTONDOWN,
                    WM_LBUTTONUP,
                    WM_RBUTTONDOWN,
                    WM_RBUTTONUP,
                    WM_MBUTTONDOWN,
                    WM_MBUTTONUP,
                }:
                    rect = wintypes.RECT()
                    if user32.GetWindowRect(self._window, ctypes.byref(rect)):
                        inside = (
                            rect.left <= event.pt.x < rect.right
                            and rect.top <= event.pt.y < rect.bottom
                        )
                        if not inside:
                            return 1
            except Exception:
                self.logger.debug("mouse hook error", exc_info=True)
        return int(user32.CallNextHookEx(self._mouse_hook, n_code, w_param, l_param))
