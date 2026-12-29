#!/bin/bash
# Keep the panel, theme changes and compositor settings off the user's desktop.
set -euo pipefail
if (( $# > 1 )); then echo "Usage: $0 [skin.wsz]" >&2; exit 2; fi
export TEST_SKIN=""
if (( $# )); then TEST_SKIN=$(realpath -e -- "$1"); fi
cd "$(dirname "$0")"
home=$(mktemp -d)
trap 'rm -rf -- "$home"' EXIT
export HOME="$home" XDG_RUNTIME_DIR="$home/run" XDG_CONFIG_HOME="$home/.config"
export XDG_DATA_HOME="$home/.local/share" XDG_CACHE_HOME="$home/.cache" XDG_STATE_HOME="$home/.local/state"
export LC_ALL=C.UTF-8 GDK_SCALE=1 QT_SCALE_FACTOR=1
export XDG_CURRENT_DESKTOP=XFCE XDG_SESSION_TYPE=x11 QT_QPA_PLATFORM=xcb
export LINUXWINAMP_TEST_SINK=1 GIO_USE_VFS=local GSETTINGS_BACKEND=memory
unset PYTHONOPTIMIZE WAYLAND_DISPLAY WAYLAND_SOCKET SESSION_MANAGER DBUS_SESSION_BUS_ADDRESS
mkdir -m 700 "$XDG_RUNTIME_DIR"
conf="$XDG_CONFIG_HOME/xfce4/xfconf/xfce-perchannel-xml"
mkdir -p "$conf"
cat > "$conf/xfce4-panel.xml" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<channel name="xfce4-panel" version="1.0">
 <property name="configver" type="int" value="2"/>
 <property name="panels" type="array">
  <value type="int" value="1"/>
  <property name="panel-1" type="empty">
   <property name="position" type="string" value="p=6;x=0;y=0"/>
   <property name="length" type="uint" value="100"/>
   <property name="size" type="uint" value="30"/>
   <property name="plugin-ids" type="array"><value type="int" value="1"/></property>
  </property>
 </property>
 <property name="plugins" type="empty">
  <property name="plugin-1" type="string" value="systray"/>
 </property>
</channel>
EOF
xvfb-run -a -s '-screen 0 1600x900x24' dbus-run-session -- bash -eu <<'SESSION'
xfconf-query -c xsettings -p /Net/ThemeName --create -t string -s Adwaita-dark
xfwm4 --compositor=on --vblank=off &
wm=$!
trap 'kill "$wm" 2>/dev/null || true' EXIT

LINUXWINAMP_TEST_PLATFORM=xcb ./test-install.sh
kill -0 "$wm"
python3 - <<'PY'
import os
import signal
import subprocess
from PyQt6.QtCore import QT_VERSION_STR, QTimer
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QSystemTrayIcon
from linuxwinamp import application, Window
from media import Gst


def click_tray(button=1):
    # The only item on this 30px panel sits beside the left handle.
    # Qt may report an empty icon geometry for StatusNotifier items.
    QTest.qWait(550)
    subprocess.run(["xdotool", "mousemove", "24", "15", "click", str(button)], check=True, timeout=3)


def keys(*names):
    subprocess.run(["xdotool", "key", *names], check=True, timeout=3)


def click_play_pause():
    # XEmbed uses a Qt menu. A StatusNotifier panel can render it itself.
    # Run inside the event loop so a modal menu can also receive the keys.
    def choose():
        if w.tray_menu.isVisible():
            menu = w.tray_menu
            point = menu.mapToGlobal(menu.actionGeometry(w.tray_play).center())
            command = ["mousemove", str(point.x()), str(point.y()), "click", "1"]
        else:
            command = ["key", "Home", "Down", "Return"]
        subprocess.run(["xdotool", *command], check=True, timeout=3)

    click_tray(3)
    QTimer.singleShot(500, choose)


def start_panel():
    return subprocess.Popen(["xfce4-panel", "--disable-wm-check"], start_new_session=True)


def stop_panel(panel):
    # The test panel and its tray plugin have their own process group.
    os.killpg(panel.pid, signal.SIGKILL)
    assert panel.wait(timeout=5) == -signal.SIGKILL


def wait_for(predicate, message):
    for _ in range(250):
        QTest.qWait(20)
        if predicate():
            return
    raise AssertionError(message)


app = application()
print("Xfce", app.platformName(), "Qt", QT_VERSION_STR, Gst.version_string())
assert app.platformName() == "xcb"
panel = start_panel()
w = None
try:
    wait_for(QSystemTrayIcon.isSystemTrayAvailable, "Xfce tray did not start")
    w = Window()
    w.show()
    wait_for(lambda: w.has_tray() and w.group_visible(), "No Xfce tray or visible player")
    assert w.centralWidget().dark
    w.play()
    wait_for(lambda: w.engine.position > 0.1, "Playback never started")
    deck = w.engine.current
    subprocess.run(["xfconf-query", "-c", "xsettings", "-p", "/Net/ThemeName",
                    "-s", "Adwaita"], check=True)
    wait_for(lambda: not w.centralWidget().dark, "Missed Xfce theme change")
    w.set_transparency(36)
    for value, expected in (("false", 0), ("true", 36)):
        subprocess.run(["xfconf-query", "-c", "xfwm4", "-p", "/general/use_compositing",
                        "--create", "-t", "bool", "-s", value], check=True)
        wait_for(lambda: w.effective_transparency == expected, "Wrong opacity after Xfwm change")
        assert w.s["transparency"] == 36

    windows = [w]
    if os.environ["TEST_SKIN"]:
        w.set_skin(os.environ["TEST_SKIN"], startup=True)
        assert w.desk
        for key in ("eq", "playlist"):
            w.desk.detach(key)
            windows.append(w.desk.panels[key])
        wait_for(lambda: w.group_visible() and all(v.isVisible() for v in windows),
                 "Classic panels did not open")
    click_tray(2)
    wait_for(lambda: w.engine.state == "Paused", "Middle click did not pause playback")
    click_tray(2)
    wait_for(lambda: w.engine.state == "Playing", "Middle click did not resume playback")
    click_play_pause()
    wait_for(lambda: w.engine.state == "Paused", "Right-click menu did not pause playback")
    click_play_pause()
    wait_for(lambda: w.engine.state == "Playing", "Right-click menu did not resume playback")
    assert all(v.isVisible() for v in windows)
    before = w.engine.position
    click_tray()
    wait_for(lambda: w.in_tray and not any(v.isVisible() for v in windows),
             "Tray activation did not hide all windows")
    wait_for(lambda: w.engine.position > before, "Playback stalled while hidden")
    click_tray()
    wait_for(lambda: w.group_visible() and not w.in_tray and all(v.isVisible() for v in windows),
             "Tray activation did not restore all windows")
    wait_for(lambda: app.activeWindow() in windows, "Player did not regain keyboard focus")
    keys("j")
    if w.desk:
        wait_for(lambda: w.jump_dialog is not None, "Classic search did not open")
    query = w.jump_dialog.query if w.desk else w.search
    wait_for(query.hasFocus, "Search did not gain keyboard focus")
    keys("m", "i", "d")
    wait_for(lambda: query.text() == "mid", "Cannot type into search")
    click_tray()
    wait_for(lambda: w.in_tray and not query.isVisible(), "Search stayed open")
    click_tray()
    wait_for(query.hasFocus, "Search lost keyboard focus on restore")
    keys("n", "i", "g", "h", "t")
    wait_for(lambda: query.text() == "midnight", "Restore lost the text or cursor")
    keys("Escape")
    wait_for(lambda: w.jump_dialog is None and not w.search.text(), "Search did not close")
    click_tray()
    wait_for(lambda: w.in_tray and not w.isVisible(), "Failed to hide before panel loss")
    stop_panel(panel)
    wait_for(lambda: not w.has_tray(), "Old panel did not release its tray")
    panel = start_panel()
    wait_for(w.has_tray, "Replacement panel did not provide a tray")
    QTest.qWait(2200)
    assert w.in_tray and not any(v.isVisible() for v in windows)
    click_tray()
    wait_for(lambda: all(v.isVisible() for v in windows), "New panel did not restore windows")
    click_tray()
    wait_for(lambda: w.in_tray and not w.isVisible(), "New panel did not hide the player")
    stop_panel(panel)
    wait_for(lambda: not w.has_tray() and not w.in_tray and w.group_visible(),
             "Player stayed hidden after the panel quit")
    assert all(v.isVisible() for v in windows)
    assert w.engine.current is deck and w.engine.state == "Playing"
finally:
    if panel.poll() is None:
        panel.kill()
        panel.wait()
    if w is not None:
        w.shutdown()
PY
kill -0 "$wm"
echo "Xfce theme, compositing, tray menu and clicks, search, panel restart, loss and playback passed"
SESSION
