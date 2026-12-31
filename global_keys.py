"""Opt-in desktop shortcuts, via the Wayland portal or individual X11 key grabs."""

import ctypes as C
import os
from uuid import uuid4

import dbus
from PyQt6.QtCore import QSignalBlocker, QSocketNotifier, Qt, QTimer
from PyQt6.QtGui import QKeySequence
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFormLayout,
    QKeySequenceEdit,
    QLabel,
    QPushButton,
)

ACTIONS = {
    "toggle": "Play / Pause",
    "previous": "Previous",
    "next": "Next",
    "stop": "Stop",
    "up": "Volume up",
    "down": "Volume down",
    "mute": "Mute",
    "show": "Show player",
}
MEDIA = {
    "XF86AudioPlay": "toggle",
    "XF86AudioPause": "toggle",
    "XF86AudioPrev": "previous",
    "XF86AudioNext": "next",
    "XF86AudioStop": "stop",
}
MODIFIERS = {"Ctrl": ("CTRL", 4), "Shift": ("SHIFT", 1), "Alt": ("ALT", 8), "Meta": ("LOGO", 64)}
KEY_NAMES = {
    "Space": "space",
    "Left": "Left",
    "Right": "Right",
    "Up": "Up",
    "Down": "Down",
    "Home": "Home",
    "End": "End",
    "PgUp": "Prior",
    "PgDown": "Next",
    "Ins": "Insert",
    "Del": "Delete",
    "Return": "Return",
    "Enter": "KP_Enter",
}


def parse(text):
    """Only allow single chords. Avoid capturing plain typing outside LinxAmp."""
    if not isinstance(text, str) or len(text) > 64:
        return None
    sequence = QKeySequence.fromString(text)
    if sequence.count() != 1:
        return None
    *mods, key = sequence.toString().split("+")
    if key == "F11" or any(m not in MODIFIERS for m in mods):
        return None
    if key in {f"F{i}" for i in range(1, 36)}:
        name = key
    elif not {"Ctrl", "Alt", "Meta"}.intersection(mods):
        return None
    elif len(key) == 1 and key.isascii() and key.isalnum():
        name = key.lower()
    elif key in KEY_NAMES:
        name = KEY_NAMES[key]
    else:
        return None
    mask = sum(MODIFIERS[m][1] for m in mods)
    trigger = "+".join([*(MODIFIERS[m][0] for m in mods), name])
    return mask, name, trigger


def valid_bindings(value):
    checked = {}
    if isinstance(value, dict):
        for key, text in value.items():
            if key in ACTIONS and parse(text):
                chord = QKeySequence.fromString(text).toString()
                if chord not in checked.values():
                    checked[key] = chord
    return checked


def bindings(s):
    result = {}
    if s["global_keys"]:
        for action, chord in valid_bindings(s["bindings"]).items():
            result[action] = (action, *parse(chord))
    if s["media_keys"]:
        for key, action in MEDIA.items():
            result["media_" + key] = (action, 0, key, key)
    return result


class _Roots(C.Structure):
    _fields_ = [("data", C.POINTER(C.c_uint32)), ("rem", C.c_int), ("index", C.c_int)]


class X11:
    """A private XCB connection registers just the selected combinations."""

    def __init__(self, parent, dispatch):
        self.parent = parent
        self.dispatch = dispatch
        self.notifier = None
        self.keys = {}
        x = C.CDLL("libxcb.so.1")
        symbols = C.CDLL("libxcb-keysyms.so.1")
        xlib = C.CDLL("libX11.so.6")
        ptr, number, byte, word = C.c_void_p, C.c_uint32, C.c_uint8, C.c_uint16

        def signature(fn, returns, *args):
            fn.restype = returns
            fn.argtypes = args
            return fn

        self.free = signature(C.CDLL(None).free, None, ptr)
        self.disconnect = signature(x.xcb_disconnect, None, ptr)
        self.poll = signature(x.xcb_poll_for_event, ptr, ptr)
        self.grab = signature(
            x.xcb_grab_key_checked, number, ptr, byte, number, word, byte, byte, byte
        )
        self.ungrab = signature(x.xcb_ungrab_key_checked, number, ptr, byte, number, word)
        self.check = signature(x.xcb_request_check, ptr, ptr, number)
        self.codes = signature(symbols.xcb_key_symbols_get_keycode, ptr, ptr, number)
        self.symbol = signature(xlib.XStringToKeysym, C.c_ulong, C.c_char_p)
        self.free_symbols = signature(symbols.xcb_key_symbols_free, None, ptr)
        self.keymap = None
        screen = C.c_int()
        self.connection = signature(x.xcb_connect, ptr, C.c_char_p, C.POINTER(C.c_int))(
            None, C.byref(screen)
        )
        try:
            if not self.connection or signature(x.xcb_connection_has_error, C.c_int, ptr)(
                self.connection
            ):
                raise OSError("X11")
            setup = signature(x.xcb_get_setup, ptr, ptr)(self.connection)
            roots = signature(x.xcb_setup_roots_iterator, _Roots, ptr)(setup)
            advance = signature(x.xcb_screen_next, None, C.POINTER(_Roots))
            for _ in range(screen.value):
                advance(C.byref(roots))
            if roots.rem <= 0:
                raise OSError("X11 screen")
            self.root = roots.data[0]
            self.keymap = signature(symbols.xcb_key_symbols_alloc, ptr, ptr)(self.connection)
            if not self.keymap:
                raise OSError("X11 keyboard")
            fd = signature(x.xcb_get_file_descriptor, C.c_int, ptr)(self.connection)
            self.notifier = QSocketNotifier(fd, QSocketNotifier.Type.Read, parent)
            self.notifier.activated.connect(self.read)
        except Exception:
            self.close()
            raise

    def bind(self, rows):
        rejected = []
        for action, mask, key, trigger in rows.values():
            codes = self.codes(self.keymap, self.symbol(key.encode("ascii")))
            code = C.c_uint8.from_address(codes).value if codes else 0
            self.free(codes)
            if not code or (code, mask) in self.keys:
                rejected.append(trigger)
                continue
            grabbed = []
            for locks in (0, 2, 16, 18):
                cookie = self.grab(self.connection, 0, self.root, mask | locks, code, 1, 1)
                error = self.check(self.connection, cookie)
                if error:
                    self.free(error)
                    # Roll back only this chord's Caps/Num Lock variants.
                    for modifiers in grabbed:
                        undo = self.ungrab(self.connection, code, self.root, modifiers)
                        self.free(self.check(self.connection, undo))
                    rejected.append(trigger)
                    break
                grabbed.append(mask | locks)
            else:
                self.keys[code, mask] = action
        return rejected

    def read(self):
        while self.connection and (event := self.poll(self.connection)):
            data = C.string_at(event, 32)
            self.free(event)
            if data[0] & 127 == 2:
                import sys

                modifiers = int.from_bytes(data[28:30], sys.byteorder) & ~18
                key = self.keys.get((data[1], modifiers))
                if key:
                    self.dispatch(key)

    def close(self):
        if self.notifier:
            self.notifier.setEnabled(False)
            self.notifier.deleteLater()
            self.notifier = None
        if self.keymap:
            self.free_symbols(self.keymap)
            self.keymap = None
        if self.connection:
            self.disconnect(self.connection)
            self.connection = None


SERVICE = "org.freedesktop.portal.Desktop"
PORTAL = "org.freedesktop.portal.GlobalShortcuts"
DESKTOP = "/org/freedesktop/portal/desktop"


class Portal:
    def __init__(self, window, dispatch, failure):
        self.window = window
        self.dispatch = dispatch
        self.failure = failure
        self.session = None
        self.pending = None
        self.closed = False
        self.bus = dbus.SessionBus()
        self.api = dbus.Interface(self.bus.get_object(SERVICE, DESKTOP, introspect=False), PORTAL)
        self.signal = self.bus.add_signal_receiver(
            self.activated,
            signal_name="Activated",
            dbus_interface=PORTAL,
            bus_name=SERVICE,
            path=DESKTOP,
        )

    def activated(self, session, identifier, timestamp, options):
        if not self.closed and self.session == session and identifier in self.rows:
            self.dispatch(self.rows[identifier][0])

    def fail(self, *args):
        if not self.closed:
            self.close()
            self.failure("Desktop shortcut permission unavailable or declined")

    def request(self, method, args, options, done):
        token = "linxamp" + uuid4().hex
        sender = self.bus.get_unique_name()[1:].replace(".", "_")
        path = f"/org/freedesktop/portal/desktop/request/{sender}/{token}"

        def response(status, results):
            if self.closed:
                return
            self.pending[0].remove()
            self.pending = None
            if int(status) != 0:
                self.fail()
            else:
                done(results)

        signal = self.bus.add_signal_receiver(
            response,
            signal_name="Response",
            dbus_interface="org.freedesktop.portal.Request",
            bus_name=SERVICE,
            path=path,
        )
        self.pending = (signal, path)
        opts = dbus.Dictionary(dict(options, handle_token=token), signature="sv")
        method(*args, opts, reply_handler=lambda handle: None, error_handler=self.fail)

    def bind(self, rows):
        self.rows = rows
        self.request(
            self.api.CreateSession,
            (),
            {"session_handle_token": "linxamp" + uuid4().hex},
            self.created,
        )

    def created(self, reply):
        if not reply.get("session_handle"):
            return self.fail()
        self.session = dbus.ObjectPath(reply["session_handle"])
        fields = dbus.Array(signature="(sa{sv})")
        for identifier, (action, _, _, trigger) in self.rows.items():
            fields.append(
                (
                    identifier,
                    dbus.Dictionary(
                        {
                            "description": self.window.t(ACTIONS[action]),
                            "preferred_trigger": trigger,
                        },
                        signature="sv",
                    ),
                )
            )
        self.request(self.api.BindShortcuts, (self.session, fields, ""), {}, self.bound)

    def bound(self, reply):
        assigned = {
            str(key): str(props.get("trigger_description", ""))
            for key, props in reply.get("shortcuts", ())
        }
        if not assigned:
            self.fail()
        elif self.rows.keys() - assigned.keys():
            self.failure("Some shortcuts were not assigned by the desktop")

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.signal.remove()
        if self.pending:
            self.pending[0].remove()
        for path, kind in (
            (self.pending[1] if self.pending else None, "Request"),
            (self.session, "Session"),
        ):
            if path:
                try:
                    self.bus.get_object(SERVICE, path, introspect=False).Close(
                        dbus_interface="org.freedesktop.portal." + kind,
                        reply_handler=lambda: None,
                        error_handler=lambda error: None,
                    )
                except dbus.DBusException:
                    pass


class GlobalKeys:
    def __init__(self, w):
        self.w = w
        self.backend = None
        self.problem = ""
        if bindings(w.s):
            QTimer.singleShot(0, self.apply)

    def dispatch(self, action):
        w = self.w
        if w.shutting_down:
            return
        commands = {
            "toggle": w.toggle,
            "previous": lambda: w.step(-1),
            "next": lambda: w.step(1),
            "stop": w.engine.stop,
            "up": lambda: w.set_volume(w.s["volume"] + 5),
            "down": lambda: w.set_volume(w.s["volume"] - 5),
            "mute": lambda: w.option("mute", not w.s["mute"]),
            "show": w.toggle_window,
        }
        commands[action]()

    def failure(self, key):
        self.problem = self.w.t(key)
        self.w.show_notice(self.problem)

    def apply(self):
        self.close()
        self.problem = ""
        rows = bindings(self.w.s)
        if not rows or self.w.shutting_down:
            return
        try:
            if QApplication.platformName() == "xcb" and os.getenv("XDG_SESSION_TYPE") != "wayland":
                self.backend = X11(self.w, self.dispatch)
                rejected = self.backend.bind(rows)
                if rejected:
                    if not self.backend.keys:
                        self.close()
                    self.failure(self.w.t("Shortcut unavailable") + " · " + ", ".join(rejected))
            else:
                self.backend = Portal(self.w, self.dispatch, self.failure)
                self.backend.bind(rows)
        except (OSError, ValueError, AttributeError, dbus.DBusException) as exc:
            self.close()
            self.failure(self.w.t("Shortcut unavailable") + " · " + str(exc))

    def close(self):
        if self.backend:
            self.backend.close()
            self.backend = None

    def edit(self):
        w = self.w
        dlg, layout = w.dialog("Global shortcuts")
        dlg.setProperty("settingsFields", True)
        form = QFormLayout(dlg.scrollable_fields())
        custom = QCheckBox(w.t("Enable custom shortcuts"))
        media = QCheckBox(w.t("Register media keys"))
        custom.setChecked(w.s["global_keys"])
        media.setChecked(w.s["media_keys"])
        form.addRow(custom)
        form.addRow(media)
        instructions = QLabel(
            w.t("Use Ctrl, Alt, Meta or a function key. Backspace clears a shortcut.")
        )
        instructions.setWordWrap(True)
        form.addRow(instructions)
        controls = {}
        for key, caption in ACTIONS.items():
            field = QKeySequenceEdit(QKeySequence(w.s["bindings"].get(key, "")))
            if hasattr(field, "setMaximumSequenceLength"):
                field.setMaximumSequenceLength(1)
            if hasattr(field, "setClearButtonEnabled"):
                field.setClearButtonEnabled(True)
            field.setAccessibleName(w.t(caption))
            form.addRow(w.t(caption), field)
            controls[key] = field
        status = QLabel(self.problem)
        status.setWordWrap(True)
        status.setTextFormat(Qt.TextFormat.PlainText)
        form.addRow(status)

        def update():
            assigned = {}
            issue = ""
            for key, field in controls.items():
                text = field.keySequence().toString()
                if text == "Backspace":
                    with QSignalBlocker(field):
                        field.clear()
                    text = ""
                if not text:
                    continue
                if not parse(text) or text in assigned.values() or text in w.keys:
                    issue = w.t("Shortcut unavailable") + " · " + text
                    break
                assigned[key] = text
            status.setText(issue)
            save = dlg.findChild(QPushButton, "primary")
            if save:
                save.setEnabled(not issue)
            return assigned

        for field in controls.values():
            field.keySequenceChanged.connect(update)
        if w.accept_dialog(dlg, layout):
            w.s.update(
                global_keys=custom.isChecked(), media_keys=media.isChecked(), bindings=update()
            )
            w.dirty()
            self.apply()
        dlg.deleteLater()
