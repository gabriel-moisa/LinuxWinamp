import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const WATCHER = 'org.kde.StatusNotifierWatcher';
// The player and Shell may be updated on different logins.
const PLAYERS = new Set(['linxamp', 'linuxwinamp']);

export default class LinxAmpClick extends Extension {
    enable() {
        this._icons = new Map();
        this._subscription = Gio.DBus.session.signal_subscribe(
            WATCHER, WATCHER, 'StatusNotifierItemRegistered', '/StatusNotifierWatcher',
            null, Gio.DBusSignalFlags.NONE, () => this._scan());
        this._scan();
    }

    _scan() {
        for (const [key, icon] of Object.entries(Main.panel.statusArea)) {
            if (!key.startsWith('appindicator-') || !icon || this._icons.has(icon))
                continue;
            const item = icon._indicator;
            if (!item?.busName || (item.id && !PLAYERS.has(item.id)))
                continue;

            // The host can publish a new icon before its D-Bus properties arrive.
            const signals = {item};
            this._icons.set(icon, signals);
            signals.destroy = icon.connect('destroy', () => this._forget(icon));
            if (!item.id) {
                signals.ready = item.connect('ready', () => this._bind(icon, item, signals));
            } else {
                this._bind(icon, item, signals);
            }
        }
    }

    _bind(icon, item, signals) {
        if (!PLAYERS.has(item.id)) {
            this._forget(icon);
            return;
        }
        if (signals.ready) {
            item.disconnect(signals.ready);
            delete signals.ready;
        }
        // Handle just the primary button on this actor. The indicator host
        // continues to own the menu, keyboard and middle-button actions.
        signals.press = icon.connect('captured-event', (_actor, event) => {
            const type = event.type();
            if ((type !== Clutter.EventType.BUTTON_PRESS &&
                type !== Clutter.EventType.BUTTON_RELEASE) ||
                event.get_button() !== Clutter.BUTTON_PRIMARY)
                return Clutter.EVENT_PROPAGATE;
            // GNOME 46 may deliver an extra activation on the second release.
            if (type === Clutter.EventType.BUTTON_RELEASE)
                return Clutter.EVENT_STOP;
            icon.menu?.close();
            // This changes an existing window. No desktop launch or startup
            // token is needed, including on the very first click.
            Gio.DBus.session.call(item.busName, '/StatusNotifierItem',
                'org.kde.StatusNotifierItem', 'Activate',
                new GLib.Variant('(ii)', event.get_coords().map(Math.round)),
                null, Gio.DBusCallFlags.NO_AUTO_START, 1000, null, null);
            return Clutter.EVENT_STOP;
        });
    }

    _forget(icon) {
        const {item, ready, press, destroy} = this._icons.get(icon);
        if (ready)
            item.disconnect(ready);
        if (press)
            icon.disconnect(press);
        icon.disconnect(destroy);
        this._icons.delete(icon);
    }

    disable() {
        Gio.DBus.session.signal_unsubscribe(this._subscription);
        for (const icon of this._icons.keys())
            this._forget(icon);
        this._icons = null;
    }
}
