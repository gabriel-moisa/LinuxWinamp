"""Desktop and Qt platform selection shared by setup and the running player.

Keep this module usable before any GUI packages have been installed.
"""

import os


def desktop_name(env=None):
    env = os.environ if env is None else env
    # Derivatives also advertise their base desktop, e.g. ubuntu:GNOME.
    for key in ("XDG_CURRENT_DESKTOP", "XDG_SESSION_DESKTOP", "DESKTOP_SESSION"):
        names = env.get(key, "").lower().split(":")
        for desktop, variants in (
            ("xfce", ("xfce", "xfce4", "xubuntu")),
            ("kde", ("kde", "plasma", "plasmawayland", "plasmax11")),
            ("gnome", ("gnome", "gnome-classic", "ubuntu")),
            ("cinnamon", ("x-cinnamon", "cinnamon")),
            ("mate", ("mate",)),
            ("lxqt", ("lxqt",)),
        ):
            if any(name in variants for name in names):
                return desktop
    return "generic"


def platforms(env, classic=False):
    """Choose from the session's actual display connections, never a saved desktop."""
    explicit = env.get("QT_QPA_PLATFORM")
    if explicit:
        return tuple(v.split(":")[0] for v in explicit.split(";") if v)
    x11 = env.get("DISPLAY", "")
    wayland = env.get("WAYLAND_DISPLAY") or env.get("WAYLAND_SOCKET")
    if wayland and x11.startswith(":"):
        if classic or env.get("XDG_SESSION_TYPE") == "x11":
            return ("xcb", "wayland")
        return ("wayland", "xcb")
    if wayland:
        return ("wayland",)
    if x11:
        return ("xcb",)
    return ()
