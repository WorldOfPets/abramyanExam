"""Windows kiosk mouse routing without installing any global input hooks."""

import ctypes
import sys
from ctypes import wintypes
from unittest.mock import Mock

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Requires user32")


@pytest.fixture
def mouse(monkeypatch):
    from app.desktop_shell.guard import windows

    guard = windows.WindowsGuard(1, Mock())
    guard._window = 42
    user = Mock()
    dwm = Mock()
    user.CallNextHookEx.return_value = 0
    monkeypatch.setattr(windows, "user32", user)
    monkeypatch.setattr(windows, "dwmapi", dwm)

    def send(message, x, y, extra=0):
        event = windows.MSLLHOOKSTRUCT(pt=wintypes.POINT(x, y), mouseData=extra)
        return guard._mouse_proc(windows.HC_ACTION, message, ctypes.addressof(event))

    return windows, user, dwm, send


@pytest.mark.parametrize(("scale", "left", "top"), [
    (1.0, 0, 0), (1.25, 0, 0), (1.5, 0, 0), (1.75, -2560, -180), (2.0, 1920, 300),
])
def test_mouse_uses_physical_pixels_on_scaled_monitors(mouse, scale, left, top) -> None:
    win, user, dwm, send = mouse
    width, height = 2560, 1440

    def logical_rect(hwnd, pointer):
        rect = pointer._obj
        rect.left, rect.top = left, top
        rect.right, rect.bottom = left + int(width / scale), top + int(height / scale)
        return True

    def physical_rect(hwnd, attr, pointer, size):
        assert hwnd == 42 and attr == 9
        rect = pointer._obj
        rect.left, rect.top = left, top
        rect.right, rect.bottom = left + width, top + height
        return 0

    user.GetWindowRect.side_effect = logical_rect
    dwm.DwmGetWindowAttribute.side_effect = physical_rect
    for dx, dy in [(0, 0), (1890, 1300), (2290, 870), (width - 1, height - 1)]:
        for event in (win.WM_LBUTTONDOWN, win.WM_LBUTTONUP):
            assert send(event, left + dx, top + dy) == 0
    for dx, dy in [(-1, 0), (0, -1), (width, 800), (400, height)]:
        for event in (win.WM_LBUTTONDOWN, win.WM_LBUTTONUP):
            assert send(event, left + dx, top + dy) == 1
    assert user.CallNextHookEx.call_count == 8


@pytest.mark.parametrize("error", [-1, 0])
def test_unavailable_or_empty_frame_uses_physical_hit_test(mouse, error) -> None:
    win, user, dwm, send = mouse
    dwm.DwmGetWindowAttribute.return_value = error
    user.WindowFromPhysicalPoint.return_value = 55
    user.GetAncestor.return_value = 42
    assert send(win.WM_LBUTTONDOWN, 2300, 1350) == 0
    assert send(win.WM_LBUTTONUP, 2300, 1350) == 0
    user.GetAncestor.return_value = 77
    assert send(win.WM_LBUTTONDOWN, 2300, 1350) == 1
    assert send(win.WM_LBUTTONUP, 2300, 1350) == 1
    user.GetWindowRect.assert_not_called()


def test_mouse_release_follows_press_across_edges_and_buttons(mouse) -> None:
    win, user, dwm, send = mouse
    dwm.DwmGetWindowAttribute.return_value = -1
    user.WindowFromPhysicalPoint.side_effect = lambda point: 42 if point.x < 800 else 77
    user.GetAncestor.side_effect = lambda hwnd, _flag: hwnd
    assert send(win.WM_LBUTTONDOWN, 300, 100) == 0
    assert send(win.WM_RBUTTONDOWN, 900, 100) == 1
    assert send(win.WM_LBUTTONUP, 900, 100) == 0
    assert send(win.WM_RBUTTONUP, 300, 100) == 1
    assert send(win.WM_LBUTTONDOWN, 900, 100) == 1
    assert send(win.WM_LBUTTONUP, 300, 100) == 1
    assert send(win.WM_LBUTTONDOWN, 300, 100) == 0
    assert send(win.WM_LBUTTONUP, 300, 100) == 0
    assert send(win.WM_MOUSEMOVE, 300, 100) == 0
    assert send(win.WM_XBUTTONDOWN, 300, 100, 1 << 16) == 1
    assert send(win.WM_XBUTTONUP, 300, 100, 2 << 16) == 1


def test_native_frame_with_different_window_and_hook_dpi() -> None:
    """Create an invisible, DPI-aware test window and query it as an unaware caller."""
    from app.desktop_shell.guard import windows

    user = windows.user32
    change_dpi = getattr(user, "SetThreadDpiAwarenessContext", None)
    if not change_dpi:
        pytest.skip("This Windows version does not support thread DPI contexts")
    change_dpi.argtypes = [ctypes.c_void_p]
    change_dpi.restype = ctypes.c_void_p
    user.CreateWindowExW.argtypes = [
        wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND,
        wintypes.HMENU, wintypes.HINSTANCE, ctypes.c_void_p,
    ]
    user.CreateWindowExW.restype = wintypes.HWND
    user.DestroyWindow.argtypes = [wintypes.HWND]
    previous = change_dpi(-3)  # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE
    if not previous:
        pytest.skip("Per-monitor DPI is unavailable")
    hwnd = None
    try:
        hwnd = user.CreateWindowExW(
            0x08000080, "STATIC", "Mouse test", 0x80000000,
            0, 0, 1000, 600, None, None, None, None,
        )
        assert hwnd and not user.IsWindowVisible(hwnd)
        assert change_dpi(-1)  # DPI_AWARENESS_CONTEXT_UNAWARE
        frame = wintypes.RECT()
        result = windows.dwmapi.DwmGetWindowAttribute(
            hwnd, windows.DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(frame), ctypes.sizeof(frame)
        )
        if result != 0 or frame.right <= frame.left or frame.bottom <= frame.top:
            pytest.skip("The compositor has no frame for this invisible test window")
        assert windows._mouse_inside_window(hwnd, wintypes.POINT(frame.right - 1, frame.bottom - 1))
        assert not windows._mouse_inside_window(hwnd, wintypes.POINT(frame.right, frame.bottom - 1))
    finally:
        if hwnd:
            user.DestroyWindow(hwnd)
        change_dpi(previous)
