"""Linux desktop integration. D-Bus is optional on minimal desktops."""

import math
import os
from contextlib import suppress
from pathlib import Path

import dbus
from dbus import service
from dbus.mainloop.glib import DBusGMainLoop

import launcher
import profiles
from launcher import APP_TITLE, MIME_TYPES, REMOTE, VERSION
from launcher import BUS_NAME as NAME
from launcher import BUS_PATH as PATH
from linux_session import desktop_name

ROOT = "org.mpris.MediaPlayer2"
PLAYER = ROOT + ".Player"
PROPS = "org.freedesktop.DBus.Properties"
SCRIPT = str(Path(__file__).resolve().with_name("linxamp.py"))
DBusGMainLoop(set_as_default=True)


class DesktopTheme:
    """Follow Xfce's active GTK theme or the desktop color preference."""

    def __init__(self, changed):
        self.dark = None
        self.composited = True
        self.subscription = None
        self.settings = None
        self.changed = changed
        name = desktop_name()
        if name == "xfce":
            try:
                bus = dbus.SessionBus()
                service = "org.xfce.Xfconf"
                path = "/org/xfce/Xfconf"
                if bus.name_has_owner(service):
                    obj = bus.get_object(service, path, introspect=False)
                    get = obj.get_dbus_method("GetProperty", service)
                    with suppress(dbus.DBusException):
                        self.dark = self.is_dark(get("xsettings", "/Net/ThemeName", timeout=0.25))
                    with suppress(dbus.DBusException):
                        self.composited = bool(
                            get("xfwm4", "/general/use_compositing", timeout=0.25)
                        )
                    self.subscription = bus.add_signal_receiver(
                        self.xfce_changed,
                        "PropertyChanged",
                        service,
                        service,
                        path,
                    )
                    return
            except dbus.DBusException:
                pass
        if name not in ("gnome", "cinnamon", "mate"):
            return
        from gi.repository import Gio

        source = Gio.SettingsSchemaSource.get_default()
        schema = source.lookup("org.gnome.desktop.interface", True) if source else None
        if schema and schema.has_key("color-scheme"):
            self.settings = Gio.Settings.new_full(schema, None, None)
            self.subscription = self.settings.connect("changed::color-scheme", self.gnome_changed)
            self.dark = self.settings.get_string("color-scheme") == "prefer-dark"

    @staticmethod
    def is_dark(name):
        return any(word in str(name).casefold() for word in ("dark", "black", "dusk", "night"))

    def xfce_changed(self, channel, key, value):
        if channel == "xsettings" and key == "/Net/ThemeName":
            self.update(self.is_dark(value))
        elif channel == "xfwm4" and key == "/general/use_compositing":
            self.composited = bool(value)
            self.changed()

    def gnome_changed(self, settings, key):
        self.update(settings.get_string(key) == "prefer-dark")

    def update(self, dark):
        if dark != self.dark:
            self.dark = dark
            self.changed()

    def close(self):
        if self.subscription is not None:
            if self.settings:
                self.settings.disconnect(self.subscription)
            else:
                self.subscription.remove()
            self.subscription = None


def notify_import(name=NAME, interface=REMOTE):
    # Older instances and offline sessions will pick up the lists on next start.
    try:
        bus = dbus.SessionBus()
        if bus.name_has_owner(name):
            obj = bus.get_object(name, PATH, introspect=False)
            dbus.Interface(obj, interface).ImportPlaylists()
            return True
    except dbus.DBusException:
        pass
    return False


def launch_request(args):
    """Resolve command-line work before loading the GUI and audio engine."""
    if args[:1] == ["--import-playlist"]:
        # An older player may still be writing to its original profile.
        name, interface = NAME, REMOTE
        legacy = launcher.legacy_bus_name()
        running = False
        with suppress(dbus.DBusException):
            bus = dbus.SessionBus()
            if bus.name_has_owner(legacy):
                name, interface = legacy, launcher.LEGACY_REMOTE
                running = True
            else:
                running = bus.name_has_owner(NAME)
        if not running:
            profiles.migrate()
        from state import stage_playlists

        stage_playlists(args[1:])
        if not notify_import(name, interface):
            print(f"{APP_TITLE} — Playlists saved for next launch")
        return None
    action = ""
    if args and args[0] in ("--play", "--enqueue", "--enqueue-play", "--insert"):
        action, args = args[0][2:], args[1:]
    if args[:1] == ["--"]:
        args = args[1:]
    if action and not args:
        raise ValueError(f"Usage: linxamp --{action} FILE ...")
    items = []
    if args:
        from playlists import normalize

        items = [normalize(item) for item in args]
    name = connect(items, action) if action else connect(items)
    if name is True:
        return None
    profiles.migrate()
    return (name, items, action) if action else (name, items)


def activate_owner(bus, items, name=NAME, interface=REMOTE, action=""):
    obj = bus.get_object(name, PATH, introspect=False)
    remote = dbus.Interface(obj, interface)
    paths = dbus.Array(items, signature="s")
    token = os.environ.get("XDG_ACTIVATION_TOKEN")
    if action:
        remote.OpenItems(action, paths, token or "")
        return
    if token:
        try:
            remote.ActivateWithToken(paths, token)
            return
        except dbus.DBusException as error:
            if error.get_dbus_name() != "org.freedesktop.DBus.Error.UnknownMethod":
                raise
    remote.Activate(paths)


def connect(items, action=""):
    try:
        bus = dbus.SessionBus()
    except dbus.DBusException:
        return None
    # Forward to a running pre-rename build without publishing a second
    # MPRIS player. New launches still claim their own name atomically.
    legacy = launcher.legacy_bus_name()
    for attempt in range(2):
        name, interface = legacy, launcher.LEGACY_REMOTE
        try:
            if not bus.name_has_owner(legacy):
                return service.BusName(NAME, bus=bus, do_not_queue=True)
        except dbus.exceptions.NameExistsException:
            name, interface = NAME, REMOTE
        except dbus.DBusException:
            return None
        try:
            activate_owner(bus, items, name, interface, action)
            return True
        except dbus.DBusException:
            # Retry only if the previous owner exited during activation.
            if attempt or bus.name_has_owner(name):
                raise


class Mpris(service.Object):
    def __init__(self, name, window):
        super().__init__(name, PATH)
        self.w = window
        self.last = {}
        self.w.engine.seeked.connect(lambda pos: self.Seeked(int(pos * 1000000)))

    def track_id(self):
        return dbus.ObjectPath("/org/linxamp/track/" + str(self.w.serial))

    @service.method(REMOTE, out_signature="ss")
    def GetBuild(self):
        return VERSION, SCRIPT

    @service.method(REMOTE, in_signature="as")
    def Activate(self, items):
        self.ActivateWithToken(items, "")

    @service.method(REMOTE, in_signature="ass")
    def ActivateWithToken(self, items, token):
        Mpris.OpenItems(self, "", items, token)

    @service.method(REMOTE, in_signature="sass")
    def OpenItems(self, action, items, token):
        if action not in ("", "play", "enqueue", "enqueue-play", "insert"):
            raise ValueError("Unknown playlist action")
        if token and self.w.wayland:
            # Qt Wayland reads this when the existing surface requests focus.
            # Keep the one-shot launch token out of subsequent child processes.
            os.environ["XDG_ACTIVATION_TOKEN"] = str(token)
            try:
                self.w.reveal()
            finally:
                os.environ.pop("XDG_ACTIVATION_TOKEN", None)
        else:
            self.w.reveal()
        if items:
            paths = list(map(str, items))
            if action:
                self.w.open_items(paths, action=str(action))
            else:
                self.w.open_items(paths)

    @service.method(REMOTE, async_callbacks=("reply", "error"))
    def ImportPlaylists(self, reply, error):
        self.w.request_imports(reply)

    @service.method(ROOT)
    def Raise(self):
        self.w.reveal()

    @service.method(ROOT)
    def Quit(self):
        self.w.exit_app()

    @service.method(PLAYER)
    def Next(self):
        self.w.step(1, keep=True)

    @service.method(PLAYER)
    def Previous(self):
        self.w.step(-1, keep=True)

    @service.method(PLAYER)
    def PlayPause(self):
        if self.w.queue:
            self.w.toggle()

    @service.method(PLAYER)
    def Play(self):
        if self.w.queue:
            self.w.play()

    @service.method(PLAYER)
    def Pause(self):
        self.w.engine.set_state("Paused")

    @service.method(PLAYER)
    def Stop(self):
        self.w.engine.stop()

    @service.method(PLAYER, in_signature="x")
    def Seek(self, offset):
        pos = self.w.engine.position + offset / 1000000
        if self.w.engine.duration and pos > self.w.engine.duration:
            self.Next()
        else:
            self.w.engine.seek(pos)

    @service.method(PLAYER, in_signature="ox")
    def SetPosition(self, track, position):
        if track == self.track_id() and 0 <= position <= self.w.engine.duration * 1000000:
            self.w.engine.seek(position / 1000000)

    @service.method(PLAYER, in_signature="s")
    def OpenUri(self, uri):
        if str(uri).startswith(("file:///", "https://", "http://")):
            self.w.add([str(uri)], True)

    @service.signal(PLAYER, signature="x")
    def Seeked(self, position):
        pass

    @service.signal(PROPS, signature="sa{sv}as")
    def PropertiesChanged(self, interface, changed, invalid):
        pass

    @service.method(PROPS, in_signature="ss", out_signature="v")
    def Get(self, interface, key):
        props = self.GetAll(interface)
        if key not in props:
            raise dbus.exceptions.DBusException(
                "Unknown property", name="org.freedesktop.DBus.Error.UnknownProperty"
            )
        return props[key]

    @service.method(PROPS, in_signature="ssv")
    def Set(self, interface, key, value):
        if interface == PLAYER:
            if key == "Volume" and isinstance(value, float) and math.isfinite(value):
                self.w.set_volume(round(min(1.0, max(0.0, value)) * 100))
                return
            if key == "LoopStatus" and value in ["None", "Track", "Playlist"]:
                self.w.option("repeat", str(value))
                return
            if key == "Shuffle" and isinstance(value, (bool, dbus.Boolean)):
                self.w.option("shuffle", bool(value))
                return
            if key == "Rate" and isinstance(value, float) and value == 1:
                return
        raise dbus.exceptions.DBusException(
            "Read-only or invalid property", name="org.freedesktop.DBus.Error.InvalidArgs"
        )

    @service.method(PROPS, in_signature="s", out_signature="a{sv}")
    def GetAll(self, interface):
        if interface == ROOT:
            return {
                "CanQuit": True,
                "CanRaise": True,
                "HasTrackList": False,
                "Identity": APP_TITLE,
                "DesktopEntry": launcher.desktop_id(),
                "SupportedUriSchemes": ["file", "http", "https"],
                "SupportedMimeTypes": list(MIME_TYPES),
            }
        if interface != PLAYER:
            return {}
        w = self.w
        s = w.s
        e = w.engine
        info = w.now_info()
        meta = dbus.Dictionary(signature="sv")
        if w.src:
            from playlists import web

            meta.update(
                {
                    "mpris:trackid": self.track_id(),
                    "xesam:title": info["title"],
                    "xesam:artist": dbus.Array([info["artist"]], signature="s"),
                    "xesam:album": info["album"],
                    "xesam:url": w.src if web(w.src) else Path(w.src).absolute().as_uri(),
                }
            )
            if e.duration or info["length"]:
                meta["mpris:length"] = dbus.Int64((e.duration or info["length"]) * 1000000)
            if artwork := w.art.url:
                meta["mpris:artUrl"] = artwork
        return {
            "PlaybackStatus": e.state,
            "LoopStatus": s["repeat"],
            "Shuffle": s["shuffle"],
            "Volume": 0.0 if s["mute"] else s["volume"] / 100,
            "Metadata": meta,
            "Position": dbus.Int64(e.position * 1000000),
            "Rate": 1.0,
            "MinimumRate": 1.0,
            "MaximumRate": 1.0,
            "CanGoNext": len(w.queue) > 1,
            "CanGoPrevious": len(w.queue) > 1,
            "CanPlay": bool(w.queue),
            "CanPause": bool(w.queue),
            "CanSeek": bool(e.duration),
            "CanControl": True,
        }

    def sync(self):
        props = self.GetAll(PLAYER)
        changed = {k: v for k, v in props.items() if k != "Position" and self.last.get(k) != v}
        if changed:
            self.PropertiesChanged(PLAYER, changed, [])
        self.last = props
