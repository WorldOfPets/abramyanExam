"""Exercise the session guard without touching a host display, logind or VT."""

from __future__ import annotations

import ctypes
import io
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.desktop_shell.guard import session


@pytest.fixture
def desktop(monkeypatch):
    env = {
        "XDG_SESSION_TYPE": "wayland",
        "WAYLAND_DISPLAY": "wayland-0",
        "XDG_SEAT": "seat0",
        "XDG_VTNR": "7",
        "XDG_SESSION_ID": "c1",
    }
    monkeypatch.setattr(session, "os", SimpleNamespace(environ=env))
    monkeypatch.setattr(session, "sys", SimpleNamespace(platform="linux"))
    console = io.BytesIO(b"tty7\n")
    path = Mock()
    path.open.return_value = console
    monkeypatch.setattr(session, "_ACTIVE", path)
    poll = Mock()
    poll.poll.return_value = []
    monkeypatch.setattr(
        session, "select", SimpleNamespace(poll=lambda: poll, POLLPRI=2)
    )
    login = Mock()
    login.sd_session_get_vt.return_value = -6
    monkeypatch.setattr(
        session,
        "ctypes",
        SimpleNamespace(
            CDLL=Mock(return_value=login),
            c_uint=ctypes.c_uint,
            byref=ctypes.byref,
        ),
    )
    return SimpleNamespace(
        env=env,
        console=console,
        path=path,
        poll=poll,
        login=login,
        monitor=session.SessionMonitor(),
    )


def test_short_switch_and_return_is_consumed_once(desktop):
    guard = desktop.monitor
    assert guard.start()
    desktop.path.open.assert_called_once_with("rb", buffering=0)
    desktop.poll.register.assert_called_once_with(desktop.console, 2)
    assert guard.sample() is None
    # POLLPRI | POLLERR is normal for a sysfs change. VT is already back.
    desktop.poll.poll.side_effect = [[(4, 10)], []]
    assert guard.sample() == "session_inactive"
    assert guard.sample() is None
    desktop.poll.poll.assert_called_with(0)
    guard.close()
    guard.close()
    assert desktop.console.closed
    assert guard.sample() is None


def test_stays_inactive_until_return_without_an_extra_violation(desktop):
    guard = desktop.monitor
    assert guard.start()
    desktop.poll.poll.side_effect = [[(4, 2)], [], [(4, 2)]]
    desktop.console.seek(0)
    desktop.console.write(b"tty2\n")
    assert guard.sample() == "session_inactive"
    assert guard.sample() == "session_inactive"
    desktop.console.seek(0)
    desktop.console.write(b"tty7\n")
    assert guard.sample() is None


def test_start_on_another_vt_does_not_adopt_it_as_the_exam_vt(desktop):
    desktop.env["XDG_VTNR"] = "2"
    assert desktop.monitor.start()
    assert desktop.monitor.sample() == "session_inactive"


def test_restart_releases_old_fd_and_invalid_sysfs_is_not_a_switch(desktop):
    session.ctypes.CDLL.side_effect = OSError
    assert desktop.monitor.start()
    invalid = io.BytesIO(b"tty0\n")
    desktop.path.open.return_value = invalid
    assert not desktop.monitor.start()
    assert desktop.console.closed and invalid.closed
    assert desktop.monitor.sample() is None


def test_non_linux_does_not_probe_the_host(desktop):
    session.sys.platform = "win32"
    assert not desktop.monitor.start()
    assert desktop.monitor.sample() is None
    desktop.path.open.assert_not_called()
    session.ctypes.CDLL.assert_not_called()


@pytest.mark.parametrize(
    "env",
    [
        {"XDG_SEAT": ""},
        {"XDG_SEAT": "seat1"},
        {"XDG_VTNR": "0"},
        {"XDG_VTNR": "tty7"},
        {"XDG_SESSION_TYPE": "tty"},
        {"WAYLAND_DISPLAY": ""},
        {"WSL_INTEROP": "/run/WSL/x"},
        {"WSL_DISTRO_NAME": "test"},
        {"SSH_CONNECTION": "x"},
    ],
)
def test_unsupported_environments_are_inert(desktop, env):
    desktop.env.update(env)
    assert not desktop.monitor.start()
    assert desktop.monitor.sample() is None
    desktop.path.open.assert_not_called()
    session.ctypes.CDLL.assert_not_called()


def test_xorg_binding_uses_its_own_display_and_ignores_nested_xvfb(
    desktop, monkeypatch
):
    monkeypatch.setitem(
        sys.modules, "Xlib", SimpleNamespace(Xatom=SimpleNamespace(INTEGER=19))
    )
    desktop.env.update(DISPLAY=":99", XDG_SESSION_TYPE="x11", XDG_VTNR="3")
    root = Mock()
    root.display.get_atom.return_value = 0
    assert not desktop.monitor.start(x11_root=root)
    root.display.get_atom.assert_called_once_with("XFree86_VT", only_if_exists=True)
    desktop.path.open.assert_not_called()
    root.display.get_atom.return_value = 42
    root.get_property.return_value = SimpleNamespace(
        format=32, bytes_after=0, value=[7]
    )
    desktop.env["DISPLAY"] = "remote:0"
    assert not desktop.monitor.start(x11_root=root)
    desktop.env["DISPLAY"] = ":0.0"
    assert desktop.monitor.start(x11_root=root)
    root.get_property.assert_called_once_with(42, 19, 0, 1)
    assert desktop.monitor.sample() is None


def test_initial_unavailability_is_distinct_from_runtime_failure(desktop):
    desktop.path.open.side_effect = PermissionError
    assert not desktop.monitor.start()
    assert desktop.monitor.sample() is None
    desktop.path.open.side_effect = None
    assert desktop.monitor.start()
    desktop.poll.poll.return_value = [(4, 8)]
    assert desktop.monitor.sample() == "guard_lost"
    desktop.poll.poll.return_value = [(4, 2)]
    desktop.console.truncate(0)
    assert desktop.monitor.sample() == "guard_lost"
    desktop.poll.poll.side_effect = OSError
    assert desktop.monitor.sample() == "guard_lost"


def test_logind_fallback_is_bound_to_local_graphical_vt(desktop):
    desktop.path.open.side_effect = FileNotFoundError
    login = desktop.login

    def get_vt(sid, result):
        assert sid == b"c1"
        ctypes.cast(result, ctypes.POINTER(ctypes.c_uint))[0] = 7
        return 0

    login.sd_session_get_vt.side_effect = get_vt
    login.sd_session_is_remote.return_value = 1
    assert not desktop.monitor.start()
    login.sd_session_is_remote.return_value = 0
    desktop.env["XDG_VTNR"] = "4"
    assert not desktop.monitor.start()
    login.sd_session_is_active.side_effect = [1, 1, 0, -6]
    desktop.env["XDG_VTNR"] = "7"
    assert desktop.monitor.start()
    assert desktop.monitor.sample() is None
    assert desktop.monitor.sample() == "session_inactive"
    assert desktop.monitor.sample() == "guard_lost"


def test_wayland_launcher_and_final_check_consume_the_same_vt_signal(desktop):
    from app.desktop_shell.guard import FallbackGuard

    reporter = Mock()
    guard = FallbackGuard(88, reporter)
    guard.start()
    assert guard.window_alive()
    reporter.report.assert_not_called()
    desktop.poll.poll.side_effect = [[(4, 10)], [], [(4, 8)]]
    assert guard.confirm_window() == "session_inactive"
    reporter.report.assert_called_once_with("session_inactive")
    assert guard.confirm_window() is None
    assert not guard.window_alive()
    reporter.report.assert_called_with("guard_lost")
    guard.stop()
    assert desktop.console.closed
    assert guard.confirm_window() == "guard_lost"


def test_no_local_session_does_not_break_browser_focus_mode(desktop):
    from app.desktop_shell.guard import FallbackGuard

    desktop.env["XDG_SEAT"] = "seat1"
    reporter = Mock()
    guard = FallbackGuard(88, reporter)
    guard.start()
    assert guard.window_alive() and guard.confirm_window() is None
    guard.stop()
    reporter.report.assert_not_called()


@pytest.mark.parametrize(("session_type", "wayland", "display", "x11"), [
    ("x11", "wayland-0", ":0", True),
    ("", "", ":0", True),
    ("wayland", "wayland-0", ":0", False),
    ("wayland", "", ":0", False),
    ("", "wayland-0", ":0", False),
    ("x11", "", "", False),
])
def test_ozone_backend_and_guard_use_the_same_display(monkeypatch, session_type, wayland, display, x11):
    from app.desktop_shell import browser, guard

    monkeypatch.setenv("XDG_SESSION_TYPE", session_type)
    monkeypatch.setenv("WAYLAND_DISPLAY", wayland)
    monkeypatch.setenv("DISPLAY", display)
    assert browser.x11_session() is x11
    assert guard.x11_session() is x11
    if sys.platform == "linux":
        assert guard.capability() == ("hard" if x11 else "focus")
