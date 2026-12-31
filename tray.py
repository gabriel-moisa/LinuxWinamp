"""Use the GNOME indicator menu without starting a new desktop launch per click."""

import sys

import gi
from gi.repository import Gio, GLib
from PyQt6.QtCore import QProcess, QTimer
from PyQt6.QtWidgets import QApplication, QSystemTrayIcon

from gnome_click import legacy_click
from launcher import APP_TITLE, PREVIEW
from linux_session import desktop_name
from media import ROOT

WATCHER = "org.kde.StatusNotifierWatcher"
ITEM = "org.kde.StatusNotifierItem"
PATH = "/StatusNotifierItem"
MENU = "/MenuBar"
TRAY_GRACE_MS = 2000

# Ubuntu AppIndicators offers an activation token before *each* menu action.
# Qt's tray accepts it even for Play, Stop and Hide. Those don't activate a
# window, leaving GNOME's startup feedback running until it times out.
# Export only supported operations. GNOME cancels the first unsupported
# request on UnknownMethod and remembers that this item needs no tokens.
INTERFACE = f"""
<node>
  <interface name="{ITEM}">
    <property name="Id" type="s" access="read"/>
    <property name="Category" type="s" access="read"/>
    <property name="Status" type="s" access="read"/>
    <property name="Title" type="s" access="read"/>
    <property name="IconName" type="s" access="read"/>
    <property name="Menu" type="o" access="read"/>
    <property name="ItemIsMenu" type="b" access="read"/>
    <method name="Activate"><arg type="i"/><arg type="i"/></method>
    <method name="SecondaryActivate"><arg type="i"/><arg type="i"/></method>
    <signal name="NewTitle"/>
  </interface>
</node>
"""


class Indicator:
    def __init__(self, window, dbusmenu):
        self.window = window
        self.dbusmenu = dbusmenu
        self.owner = None
        self.visible = False
        self.request_id = 0
        self.registration_retry = QTimer(window)
        self.registration_retry.setSingleShot(True)
        self.registration_retry.timeout.connect(self.register_item)
        self.click_job = None
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        item_id = APP_TITLE.lower().replace(" ", "-")
        if not PREVIEW and legacy_click():
            item_id = "linuxwinamp"
        self.properties = {
            "Id": GLib.Variant("s", item_id),
            "Category": GLib.Variant("s", "ApplicationStatus"),
            "Status": GLib.Variant("s", "Active"),
            "Title": GLib.Variant("s", APP_TITLE),
            "IconName": GLib.Variant("s", str(ROOT / "linxamp.svg")),
            "Menu": GLib.Variant("o", MENU),
            "ItemIsMenu": GLib.Variant("b", False),
        }
        self.server = dbusmenu.Server.new(MENU)
        interface = Gio.DBusNodeInfo.new_for_xml(INTERFACE).interfaces[0]
        self.registration = self.bus.register_object(
            PATH, interface, self.activate, self.property, None
        )
        self.watch = Gio.bus_watch_name_on_connection(
            self.bus, WATCHER, Gio.BusNameWatcherFlags.NONE, self.appeared, self.vanished
        )

    def property(self, bus, sender, path, interface, key):
        return self.properties[key]

    def click_preference(self):
        from gnome_click import preference

        return preference() if not PREVIEW and self.click_job is None else None

    def configure_click(self, enabled):
        # Only run the setup helper for an explicit, saved change. Keep GNOME
        # Shell queries and settings writes away from the playback event loop.
        if PREVIEW or self.click_job is not None:
            return
        job = self.click_job = QProcess(self.window)
        job.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)

        def finish(code, status):
            self.click_job = None
            job.deleteLater()
            if self.window.shutting_down:
                return
            if code == 0 and status == QProcess.ExitStatus.NormalExit:
                self.window.show_notice(self.window.t("Sign out and back in to apply."))
            else:
                output = bytes(job.readAllStandardOutput()).decode(errors="replace").strip()
                self.window.error(output or job.errorString())

        def failed(error):
            if error == QProcess.ProcessError.FailedToStart:
                finish(-1, QProcess.ExitStatus.CrashExit)

        job.finished.connect(finish)
        job.errorOccurred.connect(failed)
        option = "--enable-tray-click" if enabled else "--disable-tray-click"
        job.start(sys.executable, ["-B", str(ROOT / "linxamp.py"), option])

    def activate(self, bus, sender, path, interface, method, params, invocation):
        invocation.return_value(None)
        # GNOME can discover the icon on its own before registration replies.
        if sender == self.owner:
            self.confirm_host()
        fn = self.window.toggle_window if method == "Activate" else self.window.toggle
        QTimer.singleShot(0, fn)

    def appeared(self, bus, name, owner):
        self.owner = owner
        self.registration_retry.stop()
        self.retry_delays = iter((150, 500, 1500))
        self.register_item()

    def register_item(self):
        self.request_id += 1
        self.bus.call(
            self.owner,
            "/StatusNotifierWatcher",
            WATCHER,
            "RegisterStatusNotifierItem",
            GLib.Variant("(s)", (PATH,)),
            None,
            Gio.DBusCallFlags.NONE,
            3000,
            None,
            self.registered,
            self.request_id,
        )

    def registered(self, bus, result, request_id):
        # Shell can release and reacquire the name on the same connection.
        if not self.owner or request_id != self.request_id:
            return
        try:
            bus.call_finish(result)
        except GLib.Error:
            # The watcher can own its name before it exports its object.
            if not self.visible and (delay := next(self.retry_delays, None)):
                self.registration_retry.start(delay)
        else:
            self.confirm_host()

    def confirm_host(self):
        self.registration_retry.stop()
        if not self.visible:
            self.visible = True
            self.window.update_caption()

    def vanished(self, bus, name):
        self.owner = None
        self.registration_retry.stop()
        if not self.visible:
            return
        self.visible = False
        if not self.window.shutting_down:
            self.window.update_caption()
            if not self.window.isVisible():
                self.window.reveal()

    def isVisible(self):
        return self.visible

    def setToolTip(self, text):
        if text != self.properties["Title"].get_string():
            self.properties["Title"] = GLib.Variant("s", text)
            self.bus.emit_signal(None, PATH, ITEM, "NewTitle", None)

    def update_menu(self, menu):
        root = self.dbusmenu.Menuitem.new()
        self.menu_open = False
        self.quit_timer = QTimer(self.window)
        self.quit_timer.setSingleShot(True)
        self.quit_timer.timeout.connect(self.window.tray_commands["Quit"].trigger)
        root.connect("event", self.menu_event)
        for action in menu.actions():
            item = self.dbusmenu.Menuitem.new()
            if action.isSeparator():
                item.property_set("type", "separator")
            else:
                item.property_set("label", action.text())
                item.connect("item-activated", self.clicked, action)
                action.changed.connect(lambda a=action, i=item: i.property_set("label", a.text()))
            root.child_append(item)
        self.server.set_root(root)

    def menu_event(self, item, name, data, timestamp):
        if name == "opened":
            self.menu_open = True
        elif name == "closed":
            self.menu_open = False
            if self.quit_timer.isActive():
                self.quit_timer.start(0)
        return False

    def clicked(self, item, timestamp, action):
        # Some AppIndicator versions report the final 'closed' event after
        # Quit. Keep the menu exported for that reply. A disappearing host
        # must not prevent exit.
        if self.menu_open and action is self.window.tray_commands["Quit"]:
            self.quit_timer.start(150)
            return
        QTimer.singleShot(0, action.trigger)

    def hide(self):
        if self.click_job is not None:
            self.click_job.waitForFinished()
        if not self.watch:
            return
        self.registration_retry.stop()
        self.visible = False
        self.owner = None
        Gio.bus_unwatch_name(self.watch)
        self.watch = None
        self.bus.unregister_object(self.registration)
        self.server = None


def watch_native_tray(window, tray):
    """Recheck the actual tray after a panel change, including an XEmbed fallback."""
    check = QTimer(tray)
    check.setSingleShot(True)

    def refresh():
        if window.shutting_down:
            return
        window.update_caption()
        if window.in_tray and not window.has_tray():
            window.reveal()

    check.timeout.connect(refresh)
    try:
        from PyQt6.QtDBus import QDBusConnection, QDBusServiceWatcher
    except ImportError:
        return check
    watcher = QDBusServiceWatcher(WATCHER, QDBusConnection.sessionBus(), parent=check)
    # Allow Qt to re-register the icon during a brief panel restart.
    watcher.serviceOwnerChanged.connect(
        lambda _name, _old, new: check.start(250 if new else TRAY_GRACE_MS)
    )
    return check


def create_tray(window):
    if desktop_name() == "gnome" and QApplication.platformName() in ("wayland", "xcb"):
        try:
            gi.require_version("Dbusmenu", "0.4")
            from gi.repository import Dbusmenu

            # At login the shell extension may register its watcher later.
            # Keep listening, but do not offer Hide until it accepts the item.
            return Indicator(window, Dbusmenu)
        except (ImportError, ValueError, GLib.Error):
            pass
    tray = QSystemTrayIcon(window.windowIcon(), window)
    tray.activated.connect(window.tray_activated)
    tray.setContextMenu(window.tray_menu)
    tray.show()
    return tray
