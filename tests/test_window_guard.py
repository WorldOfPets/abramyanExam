"""Exercise native notifications without grabbing the user's keyboard or mouse."""

from __future__ import annotations

import sys
import threading
import time
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.desktop_shell.guard.reporter import Reporter
from app.desktop_shell.guard.x11 import X11Guard


def test_local_report_does_not_depend_on_http_or_previous_student(monkeypatch) -> None:
    report = Reporter("http://127.0.0.1:1", "test-token")
    monkeypatch.setattr(report, "_post_violation", Mock(side_effect=AssertionError))
    notices = []
    report.local_report = notices.append
    report.report("window_minimized")
    report.report("window_minimized")
    assert notices == ["window_minimized", "window_minimized"]


@pytest.fixture
def xguard() -> X11Guard:
    # Drive just the event/state handlers, even on CI machines without Xlib.
    guard = X11Guard.__new__(X11Guard)
    guard._X = SimpleNamespace(
        UnmapNotify=18, DestroyNotify=17, FocusOut=10, NotifyNormal=0,
        NotifyInferior=2, IsViewable=2, AnyPropertyType=0,
        VisibilityNotify=15, VisibilityFullyObscured=2,
    )
    guard._armed = True
    guard._obscured = False
    guard._resize_since = None
    guard._monitors = []
    guard._monitors_at = 0.0
    guard.root = Mock()
    guard.root.translate_coords.return_value = SimpleNamespace(same_screen=True, x=0, y=0)
    guard.root.xrandr_get_monitors.return_value.monitors = [
        SimpleNamespace(x=0, y=0, width_in_pixels=1280, height_in_pixels=720)
    ]
    guard._stop = threading.Event()
    guard._fullscreen_seen = False
    guard._window_id = 123
    guard._window = Mock(id=guard._window_id)
    guard._window.get_geometry.return_value = SimpleNamespace(width=1280, height=720)
    guard._window.get_attributes.return_value.map_state = guard._X.IsViewable
    guard.atoms = {
        "_NET_WM_STATE": 1, "_NET_WM_STATE_FULLSCREEN": 2,
        "_NET_WM_STATE_HIDDEN": 3, "WM_STATE": 4,
    }
    guard._window.get_full_property.return_value.value = ()
    guard.logger = Mock()
    guard.reporter = Mock()
    return guard


def test_unmap_does_not_require_a_second_poll(xguard) -> None:
    event = SimpleNamespace(type=xguard._X.UnmapNotify, window=xguard._window)
    xguard._handle_event(event)
    xguard.reporter.report.assert_called_once_with("window_hidden")
    xguard._handle_event(SimpleNamespace(type=xguard._X.DestroyNotify, window=xguard._window))
    xguard.reporter.report.assert_called_with("window_closed")
    assert xguard._stop.is_set()


def test_no_ban_for_other_windows_startup_grabs_or_child_focus(xguard) -> None:
    event = SimpleNamespace(type=xguard._X.UnmapNotify, window=SimpleNamespace(id=456))
    xguard._handle_event(event)
    xguard._armed = False
    event.window = xguard._window
    xguard._handle_event(event)
    xguard._armed = True
    event.type = xguard._X.FocusOut
    event.mode = xguard._X.NotifyNormal
    event.detail = xguard._X.NotifyInferior
    xguard._handle_event(event)
    event.mode, event.detail = 1, 0
    xguard._handle_event(event)
    xguard.reporter.report.assert_not_called()
    event.mode = xguard._X.NotifyNormal
    xguard._handle_event(event)
    xguard.reporter.report.assert_called_once_with("focus_lost")


def test_x11_hidden_fullscreen_and_map_state(xguard) -> None:
    state = xguard._window.get_full_property.return_value
    state.value = ()
    assert xguard._window_violation() is None
    state.value = (2,)
    assert xguard._window_violation() is None
    state.value = (2, 3)
    assert xguard._window_violation() == "window_minimized"
    state.value = ()
    assert xguard._window_violation() == "kiosk_exit"
    xguard._window.get_attributes.return_value.map_state = 0
    assert xguard._window_violation() == "window_hidden"


@pytest.mark.skipif(sys.platform != "win32", reason="Requires user32")
def test_win_event_filter() -> None:
    from app.desktop_shell.guard.windows import (
        EVENT_OBJECT_CLOAKED,
        EVENT_OBJECT_HIDE,
        WindowEvents,
    )

    reporter = Mock()
    events = WindowEvents(123, reporter)
    for hwnd, obj, child in ((456, 0, 0), (123, -4, 0), (123, 0, 1)):
        events._event(None, EVENT_OBJECT_HIDE, hwnd, obj, child, 0, 0)
    reporter.report.assert_not_called()
    events._event(None, EVENT_OBJECT_CLOAKED, 123, 0, 0, 0, 0)
    reporter.report.assert_called_once_with("window_hidden")


@pytest.mark.skipif(sys.platform != "win32", reason="Requires user32")
def test_native_minimize_restore_before_pumping_messages(tmp_path, monkeypatch) -> None:
    """Only our own non-activating tool window is observed. No global input hooks."""
    import ctypes
    from ctypes import wintypes

    from app.config import Settings
    from app.db import Repository, now
    from app.desktop_shell.guard import windows
    from app.desktop_shell.guard.windows import WindowEvents, WindowsGuard, user32, window_violation
    from app.exam import start_exam

    user32.CreateWindowExW.argtypes = [
        wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND,
        wintypes.HMENU, wintypes.HINSTANCE, ctypes.c_void_p,
    ]
    user32.CreateWindowExW.restype = wintypes.HWND
    user32.DestroyWindow.argtypes = [wintypes.HWND]
    user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
    user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
    notices = []
    settings = Settings(data_dir=tmp_path, desktop_mode=True, teacher_token="test")
    repo = Repository(settings.db_path)
    reporter = Reporter("http://127.0.0.1:1", "test-token")

    def report(reason: str) -> None:
        notices.append(reason)
        repo.report_window_violation(reason)

    reporter.local_report = report

    def wait_for_notice(reason: str) -> None:
        end = time.monotonic() + 2.0
        message = wintypes.MSG()
        while reason not in notices and time.monotonic() < end:
            while user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 1):
                user32.TranslateMessage(ctypes.byref(message))
                user32.DispatchMessageW(ctypes.byref(message))
            time.sleep(0.005)
        assert reason in notices

    hwnd = user32.CreateWindowExW(
        0x08000080, "STATIC", "exam guard test", 0x80CA0000,
        -18000, -18000, 50, 50, None, None, None, None,
    )
    assert hwnd
    events = WindowEvents(hwnd, reporter)
    try:
        user32.ShowWindow(hwnd, 4)  # SW_SHOWNOACTIVATE
        events.install()
        first_id, _ = start_exam(repo, settings, "First", None, at=now())
        user32.ShowWindow(hwnd, 7)  # SW_SHOWMINNOACTIVE
        assert window_violation(hwnd) == "window_minimized"
        user32.ShowWindow(hwnd, 4)
        assert not user32.IsIconic(hwnd)
        wait_for_notice("window_minimized")
        repo.finish_session(first_id, "submitted")
        assert repo.get_session(first_id)["ban_reason"] == "window_minimized"
        notices.clear()
        second_id, _ = start_exam(repo, settings, "Second", None, at=now())
        user32.ShowWindow(hwnd, 0)
        assert window_violation(hwnd) == "window_hidden"
        user32.ShowWindow(hwnd, 4)
        wait_for_notice("window_hidden")
        repo.sweep(now(), settings.heartbeat_grace_seconds)
        assert repo.get_session(second_id)["ban_reason"] == "window_hidden"
        events.close()

        # The real WinEvent subscription runs on the guard message thread.
        # Keep input hooks disabled and simulate a healthy final sample, so
        # only an event delivered before confirmation can invalidate the exam.
        monkeypatch.setattr(user32, "SetWindowsHookExW", Mock(return_value=1))
        monkeypatch.setattr(user32, "UnhookWindowsHookEx", Mock())
        monkeypatch.setattr(windows, "window_violation", lambda _: None)
        guard = WindowsGuard(1, reporter)
        guard._window = hwnd
        guard._armed = True
        guard._focus_thread = Mock()
        guard._last_probe = time.monotonic()
        monkeypatch.setattr(guard, "_foreground_is_browser", lambda: True)
        try:
            guard._install_hooks()
            assert guard.confirm_window() is None
            third_id, _ = start_exam(repo, settings, "Third", None, at=now())
            user32.ShowWindow(hwnd, 7)
            user32.ShowWindow(hwnd, 4)
            assert guard.confirm_window() is None
            repo.finish_session(third_id, "submitted")
            assert repo.get_session(third_id)["ban_reason"] == "window_minimized"
        finally:
            guard.stop()
    finally:
        events.close()
        user32.DestroyWindow(hwnd)


def test_only_full_x11_occlusion_is_a_violation(xguard) -> None:
    event = SimpleNamespace(type=xguard._X.VisibilityNotify, window=xguard._window, state=1)
    xguard._handle_event(event)
    xguard.reporter.report.assert_not_called()
    event.state = xguard._X.VisibilityFullyObscured
    xguard._handle_event(event)
    xguard.reporter.report.assert_called_once_with("window_hidden")


def test_stalled_x11_probe_is_not_considered_healthy(xguard) -> None:
    xguard._thread = threading.current_thread()
    xguard._last_probe = time.monotonic()
    assert xguard.window_alive()
    xguard._last_probe -= 60
    assert not xguard.window_alive()
    xguard.reporter.report.assert_called_once_with("guard_lost")


@pytest.mark.skipif(sys.platform != "win32", reason="Requires user32")
def test_hook_thread_must_reply_to_health_probe(monkeypatch) -> None:
    from app.desktop_shell.guard import windows
    from app.desktop_shell.guard.windows import WindowEvents, WindowsGuard, user32

    # Exercise the actual message pump without installing system input hooks.
    monkeypatch.setattr(WindowEvents, "install", lambda self: None)
    monkeypatch.setattr(user32, "SetWindowsHookExW", Mock(return_value=1))
    monkeypatch.setattr(user32, "UnhookWindowsHookEx", Mock())
    monkeypatch.setattr(user32, "IsWindow", Mock(return_value=True))
    guard = WindowsGuard(1, Mock())
    guard._window = 42
    guard._focus_thread = Mock()
    guard._last_probe = time.monotonic()
    guard._armed = True
    monkeypatch.setattr(guard, "_foreground_is_browser", lambda: True)
    sample = Mock(return_value=None)
    monkeypatch.setattr(windows, "window_violation", sample)
    try:
        guard._install_hooks()
        # A reply may arrive within the same Windows monotonic clock tick.
        guard._last_hook_ack -= 0.1
        previous = guard._last_hook_ack
        assert guard.window_alive()
        deadline = time.monotonic() + 2.0
        while guard._last_hook_ack == previous and time.monotonic() < deadline:
            time.sleep(0.005)
        assert guard._last_hook_ack > previous
        assert guard.confirm_window() is None
        sample.return_value = "window_minimized"
        assert guard.confirm_window() == "window_minimized"
        assert sample.call_count == 2
        guard._last_hook_ack -= 60
        assert not guard.window_alive()
        guard.reporter.report.assert_called_once_with("guard_lost")
    finally:
        guard.stop()
    assert not guard._hook_thread.is_alive()


def test_x11_minimized_classification_survives_focus_change(xguard) -> None:
    def get_state(atom, _):
        return SimpleNamespace(value=(3, 0) if atom == xguard.atoms["WM_STATE"] else ())

    xguard._window.get_full_property.side_effect = get_state
    xguard._window.get_attributes.return_value.map_state = 0
    assert xguard._window_violation() == "window_minimized"
    event = SimpleNamespace(
        type=xguard._X.FocusOut, window=xguard._window, mode=xguard._X.NotifyNormal, detail=0,
    )
    xguard._handle_event(event)
    xguard.reporter.report.assert_called_once_with("window_minimized")


def test_interrupted_server_records_notice_without_http(tmp_path) -> None:
    from app.config import Settings
    from app.db import Repository, now
    from app.desktop_shell.launcher import _report_exit
    from app.exam import start_exam

    settings = Settings(data_dir=tmp_path, desktop_mode=True, teacher_token="test")
    repo = Repository(settings.db_path)
    session_id, _ = start_exam(repo, settings, "Test", None, at=now())
    state = SimpleNamespace(repo=repo, settings=settings)
    handle = SimpleNamespace(application=SimpleNamespace(state=state))
    reporter = Mock()
    _report_exit(handle, reporter, "guard_lost")
    assert repo.get_session(session_id)["ban_reason"] == "guard_lost"
    reporter.report_now.assert_not_called()


@pytest.mark.skipif(sys.platform != "win32", reason="Requires user32")
def test_windows_filters_injected_escape_only_in_the_foreground_kiosk(monkeypatch) -> None:
    import ctypes

    from app.desktop_shell.guard import windows

    user = Mock()
    user.CallNextHookEx.return_value = 0
    monkeypatch.setattr(windows, "user32", user)
    monkeypatch.setattr(windows, "_down", lambda _vk: False)
    guard = windows.WindowsGuard(42, Mock())
    guard._foreground_is_browser = Mock(return_value=True)

    def key_pair(vk, flags):
        event = windows.KBDLLHOOKSTRUCT(vkCode=vk, flags=flags)
        return [
            guard._keyboard_proc(windows.HC_ACTION, msg, ctypes.addressof(event))
            for msg in (windows.WM_KEYDOWN, windows.WM_KEYUP)
        ]

    assert key_pair(windows.VK_ESCAPE, 0x10) == [0, 0]
    guard._armed = True
    assert key_pair(windows.VK_ESCAPE, 0x10) == [1, 1]
    assert key_pair(windows.VK_ESCAPE, 0) == [0, 0]
    assert key_pair(windows.VK_RETURN, 0x10) == [0, 0]
    guard._foreground_is_browser.return_value = False
    assert key_pair(windows.VK_ESCAPE, 0x10) == [0, 0]
    assert not guard._blocked_keys
    guard.reporter.report.assert_not_called()


@pytest.mark.skipif(sys.platform != "win32", reason="Requires user32")
def test_windows_monitor_bounds_and_cloaking(monkeypatch) -> None:
    from ctypes import wintypes

    from app.desktop_shell.guard import windows

    user = Mock()
    user.IsWindow.return_value = True
    user.IsIconic.return_value = False
    user.IsWindowVisible.return_value = True
    user.WindowFromPoint.return_value = 42
    user.MonitorFromWindow.return_value = 1
    monitor = wintypes.RECT(-1920, -180, 0, 900)
    bounds = wintypes.RECT(-1924, -182, 0, 901)

    def monitor_info(handle, pointer):
        pointer._obj.rcMonitor = monitor
        return True

    def window_rect(hwnd, pointer):
        target = pointer._obj
        target.left, target.right = bounds.left, bounds.right
        target.top, target.bottom = bounds.top, bounds.bottom
        return True

    def cloaked(hwnd, attribute, pointer, size):
        pointer._obj.value = 1
        return 0

    user.GetMonitorInfoW.side_effect = monitor_info
    user.GetWindowRect.side_effect = window_rect
    monkeypatch.setattr(windows, "user32", user)
    dwm = Mock()
    dwm.DwmGetWindowAttribute.return_value = 0
    monkeypatch.setattr(windows, "dwmapi", dwm)
    assert windows.window_violation(42) is None
    user.WindowFromPoint.return_value = 43
    user.GetAncestor.return_value = 42  # browser child
    assert windows.window_violation(42) is None
    user.GetAncestor.return_value = 99
    user.WindowFromPoint.side_effect = [99, 42]  # small popup in the middle
    assert windows.window_violation(42) is None
    user.WindowFromPoint.side_effect = None
    assert windows.window_violation(42) == "window_hidden"
    user.WindowFromPoint.return_value = 42
    bounds.bottom -= 200
    assert windows.window_violation(42) == "kiosk_exit"
    user.MonitorFromWindow.return_value = None
    assert windows.window_violation(42) == "window_hidden"
    user.MonitorFromWindow.return_value = 1
    dwm.DwmGetWindowAttribute.side_effect = cloaked
    assert windows.window_violation(42) == "window_hidden"
    user.IsWindow.return_value = False
    assert windows.window_violation(42) == "window_closed"


@pytest.mark.skipif(sys.platform != "win32", reason="Requires user32")
def test_windows_cover_check_ignores_partial_popups_and_notifications(monkeypatch) -> None:
    from ctypes import wintypes

    from app.desktop_shell.guard import windows

    user = Mock()
    monkeypatch.setattr(windows, "user32", user)
    screen = wintypes.RECT(-1280, -180, 0, 540)
    user.WindowFromPoint.return_value = 81
    user.GetAncestor.side_effect = [80, 80, 70]
    assert not windows._covered_by_window(42, screen)
    user.GetWindowRect.assert_not_called()
    user.GetAncestor.side_effect = None
    user.GetAncestor.return_value = 80

    def small_popup(hwnd, pointer):
        assert hwnd == 80
        pointer._obj.left, pointer._obj.top = -1190, -100
        pointer._obj.right, pointer._obj.bottom = -80, 460
        return True

    user.GetWindowRect.side_effect = small_popup
    assert not windows._covered_by_window(42, screen)
    assert all(-1280 < call.args[0].x < 0 and -180 < call.args[0].y < 540
               for call in user.WindowFromPoint.call_args_list)


def test_native_checkpoint_requires_an_observation_after_each_request() -> None:
    from concurrent.futures import ThreadPoolExecutor
    from queue import Queue

    from app.desktop_shell.guard import WindowChecks

    checks = WindowChecks()
    requested = Queue()

    def wake(number):
        requested.put(number)
        return True

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(checks.request, wake)
        one = requested.get(timeout=2)
        assert checks.pending() == one
        second = pool.submit(checks.request, wake)
        two = requested.get(timeout=2)
        assert two > one
        checks.complete(one, None)
        assert first.result(timeout=2) is None
        assert not second.done()
        checks.complete(two, "window_hidden")
        assert second.result(timeout=2) == "window_hidden"
        assert not checks.pending()


def test_native_checkpoint_stalls_or_stops(monkeypatch) -> None:
    from concurrent.futures import ThreadPoolExecutor

    from app.desktop_shell.guard import WindowChecks

    checks = WindowChecks()
    assert checks.request(lambda _: False) == "guard_lost"
    assert checks.pending() == 0
    ready = threading.Event()

    def on_request(_):
        ready.set()
        return True

    with ThreadPoolExecutor(max_workers=1) as pool:
        request = pool.submit(checks.request, on_request)
        assert ready.wait(2)
        checks.close()
        assert request.result(timeout=1) == "guard_lost"
    assert checks.request() == "guard_lost"
    monkeypatch.setattr("app.desktop_shell.guard.GUARD_TIMEOUT", 0.02)
    stalled = WindowChecks()
    assert stalled.request() == "guard_lost"
    assert not stalled.pending()


def test_x11_obscured_window_stays_hidden_until_visible_again(xguard) -> None:
    event = SimpleNamespace(type=xguard._X.VisibilityNotify, window=xguard._window, state=2)
    xguard._armed = False
    xguard._handle_event(event)
    assert xguard._window_violation() == "window_hidden"
    xguard.reporter.report.assert_not_called()
    event.state = 0
    xguard._handle_event(event)
    assert xguard._window_violation() is None


@pytest.mark.parametrize(("window", "allowed"), [
    ((-1280, -180, 0, 540), True),     # monitor left of and above the primary
    ((-1268, -168, -12, 528), True),   # invisible border tolerance
    ((-1060, -180, 220, 540), False),  # correct size, wrong position
    ((-1280, -180, -1280, 540), False),
    ((-1280, -180, 0, 450), False),
])
def test_native_monitor_coverage(window, allowed) -> None:
    from app.desktop_shell.guard import covers_monitor

    assert covers_monitor(window, (-1280, -180, 0, 540)) is allowed
    assert not covers_monitor(window, (0, 0, 0, 0))


def test_x11_window_must_cover_one_real_monitor(xguard) -> None:
    xguard.root.xrandr_get_monitors.return_value.monitors += [
        SimpleNamespace(x=-1280, y=-180, width_in_pixels=1280, height_in_pixels=720),
        SimpleNamespace(x=2000, y=0, width_in_pixels=0, height_in_pixels=0),
    ]
    origin = xguard.root.translate_coords.return_value
    origin.x, origin.y = -1280, -180
    assert xguard._window_violation() is None
    assert len(xguard._monitors) == 2
    origin.x += 200
    # One transient resize while switching displays gets time to settle.
    assert xguard._window_violation() is None
    assert xguard._resize_since is not None
    origin.x, origin.y = 0, 0
    assert xguard._window_violation() is None
    assert xguard._resize_since is None
    origin.y = 150
    assert xguard._window_violation() is None
    xguard._resize_since -= 1
    assert xguard._window_violation() == "kiosk_exit"
    xguard._armed = False
    xguard._resize_since = None
    assert xguard._window_violation() == "kiosk_exit"
    origin.y = 0
    origin.same_screen = False
    assert xguard._window_violation() == "kiosk_exit"


def test_x11_monitor_fallbacks(xguard) -> None:
    xguard.root.xrandr_get_monitors.side_effect = OSError("no RandR")
    xguard.display = Mock()
    xguard.display.xinerama_query_screens.return_value.screens = [
        SimpleNamespace(x=0, y=0, width=1280, height=720),
        SimpleNamespace(x=1280, y=0, width=1920, height=1080),
    ]
    assert xguard._monitor_bounds() == [(0, 0, 1280, 720), (1280, 0, 3200, 1080)]
    xguard.display.xinerama_query_screens.side_effect = OSError("no Xinerama")
    xguard.root.get_geometry.return_value = SimpleNamespace(width=1280, height=720)
    assert xguard._monitor_bounds() == [(0, 0, 1280, 720)]
