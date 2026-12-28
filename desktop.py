"""Linux desktop integration. D-Bus is optional on minimal desktops."""

import math
from contextlib import suppress
from pathlib import Path

import dbus
from dbus import service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import Gio

from linux_session import desktop_name
from media import web

ROOT = "org.mpris.MediaPlayer2"
PLAYER = ROOT + ".Player"
PROPS = "org.freedesktop.DBus.Properties"
PATH = "/org/mpris/MediaPlayer2"
NAME = ROOT + ".linuxwinamp"
REMOTE = "org.linuxwinamp.Player"
MIME_TYPES = (
    "audio/mpeg",
    "audio/mp2",
    "audio/flac",
    "audio/ogg",
    "audio/opus",
    "audio/x-opus+ogg",
    "audio/x-flac+ogg",
    "audio/x-speex+ogg",
    "audio/x-wav",
    "audio/vnd.wave",
    "audio/x-wavpack",
    "audio/x-ape",
    "audio/x-aiff",
    "audio/basic",
    "audio/mp4",
    "audio/x-m4b",
    "audio/x-matroska",
    "audio/aac",
    "audio/ac3",
    "audio/x-ms-wma",
    "audio/x-mod",
    "audio/x-xm",
    "audio/x-s3m",
    "audio/x-it",
    "audio/x-vorbis+ogg",
    "audio/x-mpegurl",
    "application/x-mpegurl",
    "application/vnd.apple.mpegurl",
    "audio/x-scpls",
    "application/xspf+xml",
    "application/vnd.ms-wpl",
    "audio/x-ms-asx",
    "video/mp4",
    "video/webm",
    "video/x-matroska",
    "video/x-msvideo",
    "video/vnd.avi",
    "video/x-flv",
    "video/ogg",
    "video/x-theora+ogg",
    "video/quicktime",
    "video/x-ms-wmv",
    "video/mpeg",
    "video/mp2t",
)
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


def notify_import():
    # Older instances and offline sessions will pick up the lists on next start.
    try:
        bus = dbus.SessionBus()
        if bus.name_has_owner(NAME):
            obj = bus.get_object(NAME, PATH, introspect=False)
            dbus.Interface(obj, REMOTE).ImportPlaylists()
            return True
    except dbus.DBusException:
        pass
    return False


def connect(items):
    try:
        bus = dbus.SessionBus()
    except dbus.DBusException:
        return None
    # Claim the name atomically. Two concurrent launches can both observe
    # a free name if they check ownership before requesting it.
    for attempt in range(2):
        try:
            return service.BusName(NAME, bus=bus, do_not_queue=True)
        except dbus.exceptions.NameExistsException:
            try:
                obj = bus.get_object(NAME, PATH, introspect=False)
                dbus.Interface(obj, REMOTE).Activate(dbus.Array(items, signature="s"))
                return True
            except dbus.DBusException:
                # The owner may have exited between the request and activation.
                # Never start a second writer while it still owns the name.
                if attempt or bus.name_has_owner(NAME):
                    raise
        except dbus.DBusException:
            return None


class Mpris(service.Object):
    def __init__(self, name, window):
        super().__init__(name, PATH)
        self.w = window
        self.last = {}
        self.w.engine.seeked.connect(lambda pos: self.Seeked(int(pos * 1000000)))

    def track_id(self):
        return dbus.ObjectPath("/org/linuxwinamp/track/" + str(self.w.serial))

    @service.method(REMOTE, in_signature="as")
    def Activate(self, items):
        self.w.reveal()
        if items:
            self.w.open_items(list(map(str, items)))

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
                "Identity": "LinuxWinamp",
                "DesktopEntry": "linuxwinamp",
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
            meta.update(
                {
                    "mpris:trackid": self.track_id(),
                    "xesam:title": info["title"],
                    "xesam:artist": dbus.Array([info["artist"]], signature="s"),
                    "xesam:album": info["album"],
                    "xesam:url": w.src if web(w.src) else Path(w.src).as_uri(),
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
