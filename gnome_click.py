"""Opt-in integration for GNOME Shell hosts that reserve primary clicks for menus."""

import json
import os
from pathlib import Path

from linux_session import desktop_name

# Keep the existing opt-in and disabled lists intact across the rename.
UUID = "linuxwinamp-click@gabriel-moisa.github.io"
SHELL = "org.gnome.Shell"
SOURCE = Path(__file__).resolve().with_name("gnome")
LEGACY_PACKAGE = Path("/usr/share/linuxwinamp/gnome")


def link_path():
    data = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share")
    if not data.is_absolute():
        raise ValueError("XDG_DATA_HOME must be an absolute path")
    return data / "gnome-shell" / "extensions" / UUID


def _owns_link(path):
    if not path.is_symlink():
        return False
    target = path.readlink()
    if target == SOURCE:
        return True
    # Package upgrades preserve the old directory and link the two files.
    # Leave unrelated checkouts and broken links alone.
    if target == LEGACY_PACKAGE:
        try:
            return all(
                (target / file).samefile(SOURCE / file)
                for file in ("metadata.json", "extension.js")
            )
        except OSError:
            pass
    return False


def preference():
    """Return the requested setting for the next login, or None for a foreign link."""
    try:
        path = link_path()
        if not path.is_symlink():
            return None if path.exists() else False
        if not _owns_link(path):
            return None
        from gi.repository import Gio

        schema = Gio.SettingsSchemaSource.get_default()
        if not schema or not schema.lookup("org.gnome.shell", True):
            return None
        settings = Gio.Settings.new("org.gnome.shell")
        return UUID in settings.get_strv("enabled-extensions") and UUID not in settings.get_strv(
            "disabled-extensions"
        )
    except (ImportError, OSError, ValueError):
        return None


def _extension_info(timeout):
    import dbus

    bus = dbus.SessionBus()
    shell = bus.get_object(bus.get_name_owner(SHELL), "/org/gnome/Shell", introspect=False)
    return dbus.Interface(shell, SHELL + ".Extensions").GetExtensionInfo(UUID, timeout=timeout)


def legacy_click():
    """A running Shell can still have v1 loaded after an in-place upgrade."""
    import dbus

    try:
        path = link_path()
        if not path.is_symlink() and not path.exists():
            return False
        try:
            info = _extension_info(0.25)
        except dbus.DBusException:
            info = None
        if info:
            return info.get("state") == 1 and info.get("version") == 1
        # At login the player can start before Shell has loaded extensions.
        metadata = json.loads((path / "metadata.json").read_text())
        return metadata["uuid"] == UUID and metadata["version"] == 1
    except (OSError, KeyError, TypeError, ValueError):
        return False


def status():
    if desktop_name() != "gnome":
        return ""
    try:
        path = link_path()
        if not path.is_symlink() and not path.exists():
            return "optional · linxamp --enable-tray-click"
        if path.is_symlink() and not path.exists():
            return f"broken link · {path} -> {path.readlink()}"
        import dbus
    except (ImportError, OSError, ValueError):
        return "unavailable"
    try:
        info = _extension_info(1)
    except dbus.DBusException:
        return "could not query GNOME Shell"
    if not info:
        return "installed · sign out and back in to load"
    mode = "active" if info.get("state") == 1 else "inactive"
    return f"{mode} · {path.resolve()}"


def configure_link(path, settings, enable):
    """Change only this checkout's link and the matching extension ID."""
    ours = _owns_link(path)
    if not ours and (path.is_symlink() or path.exists()):
        raise ValueError(f"Another installation owns {path}. No changes made.")
    if enable:
        if settings.get_boolean("disable-user-extensions"):
            raise ValueError("User extensions are turned off in GNOME Extensions.")
        if not (SOURCE / "extension.js").is_file():
            raise ValueError(f"Missing GNOME integration in {SOURCE}")
    updates = {}
    for key in ("enabled-extensions", "disabled-extensions"):
        ids = settings.get_strv(key)
        if key == "enabled-extensions" and enable:
            if UUID not in ids:
                updates[key] = [*ids, UUID]
        elif UUID in ids and (key == "enabled-extensions" or enable):
            updates[key] = [item for item in ids if item != UUID]
    if not all(settings.is_writable(key) for key in updates):
        raise ValueError("GNOME extension settings are locked.")
    settings.delay()
    try:
        for key, ids in updates.items():
            if not settings.set_strv(key, ids):
                raise ValueError(f"Could not change {key}")
        if enable and not ours:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.symlink_to(SOURCE, target_is_directory=True)
        elif not enable and ours:
            path.unlink()
        settings.apply()
    except Exception:
        settings.revert()
        raise


def configure(enable):
    if desktop_name() != "gnome":
        print("This option is for GNOME AppIndicators. Other tray hosts use native clicks.")
        return 1
    try:
        import dbus
        import gi
        from gi.repository import Gio, GLib
    except ImportError as error:
        print(f"GNOME integration is unavailable. {error}")
        return 1
    try:
        schema = Gio.SettingsSchemaSource.get_default()
        if not schema or not schema.lookup("org.gnome.shell", True):
            raise ValueError("GNOME Shell settings are unavailable.")
        if enable:
            try:
                gi.require_version("Dbusmenu", "0.4")
            except ValueError as error:
                raise ValueError("Install gir1.2-dbusmenu-glib-0.4 for AppIndicators.") from error
            metadata = json.loads((SOURCE / "metadata.json").read_text())
            if metadata["uuid"] != UUID:
                raise ValueError("Unexpected GNOME extension identifier.")
            bus = dbus.SessionBus()
            if not bus.name_has_owner(SHELL):
                raise ValueError("Run this command inside your GNOME desktop session.")
            watcher = "org.kde.StatusNotifierWatcher"
            if not bus.name_has_owner(watcher) or bus.get_name_owner(watcher) != bus.get_name_owner(
                SHELL
            ):
                raise ValueError("Enable AppIndicator support in GNOME Extensions first.")
            shell = bus.get_object(SHELL, "/org/gnome/Shell", introspect=False)
            version = dbus.Interface(shell, dbus.PROPERTIES_IFACE).Get(
                SHELL, "ShellVersion", timeout=2
            )
            if version.split(".")[0] not in metadata["shell-version"]:
                raise ValueError(f"GNOME Shell {version} is not supported by this extension.")
        path = link_path()
        settings = Gio.Settings.new("org.gnome.shell")
        configure_link(path, settings, enable)
        Gio.Settings.sync()
    except (OSError, ValueError, KeyError, GLib.Error, dbus.DBusException) as error:
        print(f"GNOME tray click setup failed. {error}")
        return 1
    if enable:
        print(f"LinxAmp Tray Click enabled for this user · {path}")
        print(status())
    else:
        print("LinxAmp Tray Click disabled for this user.")
    return 0
