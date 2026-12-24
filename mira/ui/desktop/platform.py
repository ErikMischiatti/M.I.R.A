"""Choose a positionable Qt backend before QApplication starts."""
from __future__ import annotations

import os
import sys
from collections.abc import MutableMapping
from pathlib import Path


def configure_desktop_platform(
    *, environment: MutableMapping[str, str] | None = None,
    wslg: bool | None = None,
) -> bool:
    """Request X11 for absolute placement without overriding user or CI choices."""
    env = os.environ if environment is None else environment
    if "QT_QPA_PLATFORM" in env:
        return False
    if wslg is None:
        wslg = sys.platform == "linux" and Path("/mnt/wslg").is_dir()
    if wslg:
        if not env.get("DISPLAY"):
            return False
        env["QT_QPA_PLATFORM"] = "xcb"
        print("[display] WSLg: using X11 for notch screen positioning")
        return True

    if sys.platform != "linux" or env.get("WSL_INTEROP") or env.get("WSL_DISTRO_NAME"):
        return False
    session = env.get("XDG_SESSION_TYPE", "").lower()
    if session != "wayland" and (session or not env.get("WAYLAND_DISPLAY")):
        return False
    if not env.get("DISPLAY"):
        print("[display] No X display. Wayland controls notch placement.", file=sys.stderr)
        return False

    # DISPLAY is only a hint. Let Qt try the actual plugin and connection,
    # then use native Wayland if XWayland or an xcb dependency is unavailable.
    env["QT_QPA_PLATFORM"] = "xcb;wayland"
    print("[display] Trying X11 for notch positioning. Wayland fallback controls placement.")
    return True
