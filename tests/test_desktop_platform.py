"""Backend policy: desktop placement without overriding user or CI choices."""
import pytest
from mira.ui.desktop.platform import configure_desktop_platform


def test_wslg_uses_x11_when_a_display_is_available():
    env = {'DISPLAY': ':0', 'WAYLAND_DISPLAY': 'wayland-0'}
    assert configure_desktop_platform(environment=env, wslg=True)
    assert env['QT_QPA_PLATFORM'] == 'xcb'


@pytest.mark.parametrize('platform', ['offscreen', 'wayland', 'xcb', ''])
def test_explicit_platform_is_preserved(platform):
    env = {'DISPLAY': ':0', 'QT_QPA_PLATFORM': platform}
    assert not configure_desktop_platform(environment=env, wslg=True)
    assert env['QT_QPA_PLATFORM'] == platform


@pytest.mark.parametrize('wslg,env', [(False, {'DISPLAY': ':0'}), (True, {})])
def test_other_desktops_and_displayless_processes_are_unchanged(wslg, env):
    original = env.copy()
    assert not configure_desktop_platform(environment=env, wslg=wslg)
    assert env == original


@pytest.mark.parametrize("variables, expected", [
    ({"XDG_SESSION_TYPE": "wayland", "DISPLAY": ":0"}, True),
    ({"WAYLAND_DISPLAY": "wayland-0", "DISPLAY": ":1"}, True),
    ({"XDG_SESSION_TYPE": "x11", "WAYLAND_DISPLAY": "stale", "DISPLAY": ":0"}, False),
    ({"XDG_SESSION_TYPE": "wayland", "DISPLAY": ""}, False),
    ({"WAYLAND_DISPLAY": "wayland-0"}, False),
    ({"WAYLAND_DISPLAY": "wayland-0", "DISPLAY": ":0", "WSL_INTEROP": "1"}, False),
    ({}, False),
])
def test_linux_backend_candidates(monkeypatch, variables, expected):
    monkeypatch.setattr("sys.platform", "linux")
    env = variables.copy()
    assert configure_desktop_platform(environment=env, wslg=False) is expected
    if expected:
        assert env.pop("QT_QPA_PLATFORM") == "xcb;wayland"
    assert env == variables


@pytest.mark.parametrize("host, override", [
    ("win32", None), ("linux", "offscreen"), ("linux", "wayland"),
    ("linux", "xcb"), ("linux", ""), ("linux", "minimal"),
])
def test_native_wayland_hints_do_not_override_host_or_user(monkeypatch, host, override):
    monkeypatch.setattr("sys.platform", host)
    env = {"XDG_SESSION_TYPE": "wayland", "DISPLAY": ":0"}
    if override is not None:
        env["QT_QPA_PLATFORM"] = override
    original = env.copy()
    assert not configure_desktop_platform(environment=env, wslg=False)
    assert env == original


def test_qt_can_continue_when_xcb_cannot_connect():
    """Exercise Qt's candidate list without requiring a Wayland compositor."""
    import os
    import subprocess
    import sys

    if sys.platform != "linux":
        pytest.skip("Linux Qt plugins only")
    env = dict(os.environ, QT_QPA_PLATFORM="xcb;offscreen")
    env.pop("DISPLAY", None)
    result = subprocess.run(
        [sys.executable, "-c",
         "from PySide6.QtGui import QGuiApplication; "
         "app = QGuiApplication([]); print(app.platformName())"],
        env=env, capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "offscreen"
