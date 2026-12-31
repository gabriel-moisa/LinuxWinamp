#!/usr/bin/python3
"""Exercise Ubuntu's tray protocol on a private session bus and X display."""

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import dbus
from dbus import service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import Gio, GLib

import gnome_click

WATCHER = "org.kde.StatusNotifierWatcher"
ITEM = "org.kde.StatusNotifierItem"
MPRIS = "org.mpris.MediaPlayer2"
PROPS = "org.freedesktop.DBus.Properties"


class Shell(service.Object):
    """A session started before the upgrade can still be running version 1."""

    version = 1

    @service.method("org.gnome.Shell.Extensions", in_signature="s", out_signature="a{sv}")
    def GetExtensionInfo(self, uuid):
        assert uuid == gnome_click.UUID
        return {"version": self.version, "state": 1}


class Watcher(service.Object):
    def __init__(self, bus):
        super().__init__(bus, "/StatusNotifierWatcher")
        self.registrations = []
        self.failures_left = 0
        self.attempts = 0

    @service.method(WATCHER, in_signature="s", sender_keyword="sender")
    def RegisterStatusNotifierItem(self, item, sender=None):
        self.attempts += 1
        if self.failures_left:
            self.failures_left -= 1
            raise dbus.DBusException(
                "The watcher object is still starting",
                name="org.freedesktop.DBus.Error.UnknownObject",
            )
        self.registrations.append((sender, item))

    @service.method(PROPS, in_signature="ss", out_signature="v")
    def Get(self, interface, key):
        return dbus.Boolean(True)


def wait_until(check):
    context = GLib.MainContext.default()
    end = time.monotonic() + 5
    while time.monotonic() < end:
        while context.pending():
            context.iteration(False)
        if check():
            return
        time.sleep(0.01)
    raise AssertionError(f"Timed out waiting for {check}")


def check_tray(bus, watcher, report_close, expected_id):
    wait_until(lambda: watcher.registrations)
    dest, path = watcher.registrations[0]
    icon = bus.get_object(dest, path)
    tray = dbus.Interface(icon, ITEM)
    props = dbus.Interface(icon, PROPS)
    assert props.Get(ITEM, "Status") == "Active"
    assert props.Get(ITEM, "Title").startswith("LinxAmp")
    assert props.Get(ITEM, "Id") == expected_id
    assert not props.Get(ITEM, "ItemIsMenu")
    assert Path(props.Get(ITEM, "IconName")).name == "linxamp.svg"
    assert Path(props.Get(ITEM, "IconName")).is_file()
    menu = dbus.Interface(bus.get_object(dest, props.Get(ITEM, "Menu")), "com.canonical.dbusmenu")
    player = bus.get_object(MPRIS + ".linxamp", "/org/mpris/MediaPlayer2")
    controls = dbus.Interface(player, PROPS)

    def state():
        return controls.Get(MPRIS + ".Player", "PlaybackStatus")

    def labels():
        _, root = menu.GetLayout(0, -1, dbus.Array([], signature="s"))
        return {entry[1].get("label"): entry[0] for entry in root[2]}

    def click(label):
        wait_until(lambda: label in labels())
        menu.Event(labels()[label], "clicked", dbus.Int32(0, variant_level=1), 0)

    # This is the reply AppIndicators uses to cancel the startup sequence
    # and stop allocating tokens before subsequent menu clicks.
    try:
        tray.ProvideXdgActivationToken("linxamp-private-test")
    except dbus.DBusException as error:
        assert error.get_dbus_name() == "org.freedesktop.DBus.Error.UnknownMethod"
    else:
        raise AssertionError("The tray accepted a launch token for a background action")
    click("Play")
    wait_until(lambda: state() == "Playing")
    for _ in range(6):
        tray.Activate(120, 10)
        wait_until(lambda: "Show player" in labels())
        assert state() == "Playing"
        tray.Activate(120, 10)
        wait_until(lambda: "Hide" in labels())
        assert state() == "Playing"
    click("Pause")
    wait_until(lambda: state() == "Paused")
    tray.SecondaryActivate(0, 0)
    wait_until(lambda: state() == "Playing")
    click("Stop")
    wait_until(lambda: state() == "Stopped")
    click("Hide")
    wait_until(lambda: "Show player" in labels())
    tray.Activate(0, 0)
    wait_until(lambda: "Hide" in labels())
    click("Hide")
    wait_until(lambda: "Show player" in labels())
    # Losing the tray should never leave the player unreachable.
    bus.release_name(WATCHER)
    wait_until(lambda: "Hide" in labels())
    # A restarting shell may already own the name while its D-Bus object
    # is not ready. It can also restart again during the first retry.
    if report_close:
        watcher.failures_left = 1
        bus.request_name(WATCHER)
        wait_until(lambda: not watcher.failures_left)
        bus.release_name(WATCHER)
        time.sleep(0.04)
    watcher.failures_left = 2
    attempts = watcher.attempts
    bus.request_name(WATCHER)
    wait_until(lambda: len(watcher.registrations) == 2)
    assert watcher.attempts == attempts + 3
    tray.Activate(0, 0)
    wait_until(lambda: "Show player" in labels())
    tray.Activate(0, 0)
    wait_until(lambda: "Hide" in labels())
    assert len(watcher.registrations) == 2
    if report_close:
        # A shell can discover the item independently even if its watcher
        # never accepts a registration. Bound the retries, and honor a real
        # host click once it found the item.
        bus.release_name(WATCHER)
        attempts = watcher.attempts
        watcher.failures_left = 5
        bus.request_name(WATCHER)
        wait_until(lambda: watcher.attempts == attempts + 4)
        tray.Activate(0, 0)
        wait_until(lambda: "Show player" in labels())
        bus.release_name(WATCHER)
        wait_until(lambda: "Hide" in labels())
        watcher.failures_left = 0
        bus.request_name(WATCHER)
        wait_until(lambda: len(watcher.registrations) == 3)
        assert watcher.attempts == attempts + 5
    menu.Event(0, "opened", dbus.Int32(0, variant_level=1), 0)
    click("Quit")
    if report_close:
        # GNOME can send the final event a few milliseconds after Quit.
        time.sleep(0.02)
        menu.Event(0, "closed", dbus.Int32(0, variant_level=1), 0)


def run():
    DBusGMainLoop(set_as_default=True)
    bus = dbus.SessionBus()
    assert not bus.name_has_owner(MPRIS + ".linxamp")
    assert not bus.name_has_owner(WATCHER)
    bus.request_name(gnome_click.SHELL)
    shell = Shell(bus, "/org/gnome/Shell")
    link = gnome_click.link_path()
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(gnome_click.SOURCE)
    watcher = Watcher(bus)
    for late in (False, True):
        shell.version = 2 if late else 1
        watcher.registrations.clear()
        if not late:
            bus.request_name(WATCHER)
        with subprocess.Popen(
            [sys.executable, str(Path(__file__).with_name("linxamp.py"))]
        ) as proc:
            try:
                if late:
                    # The indicator extension can start after the player at login.
                    wait_until(lambda: bus.name_has_owner(MPRIS + ".linxamp"))
                    player = bus.get_object(MPRIS + ".linxamp", "/org/mpris/MediaPlayer2")
                    props = dbus.Interface(player, PROPS)
                    assert props.Get(MPRIS + ".Player", "PlaybackStatus") == "Stopped"
                    bus.request_name(WATCHER)
                check_tray(
                    bus,
                    watcher,
                    report_close=not late,
                    expected_id="linxamp" if late else "linuxwinamp",
                )
                assert link.readlink() == gnome_click.SOURCE
                assert proc.wait(5) == 0
            finally:
                if proc.poll() is None:
                    proc.terminate()
                bus.release_name(WATCHER)
    print("GNOME tray, playback, startup feedback, delayed watcher and restart passed")


if __name__ == "__main__":
    if sys.argv[1:] == ["--isolated"]:
        with tempfile.TemporaryDirectory() as data:
            os.environ["XDG_DATA_HOME"] = data
            run()
    else:
        # A bus without activatable host services keeps the desktop portal
        # from mounting a document filesystem inside the disposable profile.
        sandbox = Gio.TestDBus.new(Gio.TestDBusFlags.NONE)
        sandbox.up()
        with tempfile.TemporaryDirectory() as home:
            env = dict(
                os.environ,
                DBUS_SESSION_BUS_ADDRESS=sandbox.get_bus_address(),
                HOME=home,
                XDG_CONFIG_HOME=home,
                XDG_CACHE_HOME=home,
                XDG_DATA_HOME=home,
                XDG_RUNTIME_DIR=home,
                XDG_CURRENT_DESKTOP="ubuntu:GNOME",
                GSETTINGS_BACKEND="memory",
                GIO_USE_VFS="local",
                XDG_SESSION_TYPE="x11",
                QT_QPA_PLATFORM="xcb",
                GDK_BACKEND="x11",
                NO_AT_BRIDGE="1",
                LINXAMP_TEST_SINK="1",
            )
            env.pop("WAYLAND_DISPLAY", None)
            try:
                subprocess.run(
                    ["xvfb-run", "-a", sys.executable, __file__, "--isolated"],
                    env=env,
                    check=True,
                )
            finally:
                sandbox.down()
