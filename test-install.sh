#!/bin/sh
# Exercise the launcher from a clean home without consulting the desktop session.
set -eu
cd "$(dirname "$0")"
root=$(mktemp -d)
trap 'rm -rf -- "$root"' EXIT
export HOME="$root/Acasă LinuxWinamp" XDG_RUNTIME_DIR="$root/run"
export XDG_DATA_HOME="$HOME/.local/share" XDG_CONFIG_HOME="$HOME/.config"
export XDG_CACHE_HOME="$HOME/.cache" XDG_STATE_HOME="$HOME/.local/state"
export QT_QPA_PLATFORM="${LINUXWINAMP_TEST_PLATFORM:-offscreen}" LINUXWINAMP_TEST_SINK=1 GIO_USE_VFS=local GSETTINGS_BACKEND=memory
mkdir -m 700 "$HOME" "$XDG_RUNTIME_DIR"
if [ "${1:-}" = --system ]; then
    cd /usr/share/linuxwinamp
    export launcher_data=/usr/share launcher_bin=/usr/bin/linuxwinamp
    test -x "$launcher_bin"
else
    ./install.sh --no-deps
    export launcher_data="$XDG_DATA_HOME" launcher_bin="$HOME/.local/bin/linuxwinamp"
    test "$launcher_bin" -ef linuxwinamp.py
    test "$HOME/.local/bin/lw" -ef linuxwinamp.py
fi
version=$(python3 -B -c 'from launcher import VERSION; print(VERSION)')
test "$("$launcher_bin" --version)" = "LinuxWinamp $version · $PWD/linuxwinamp.py"
"$launcher_bin" --help | grep -q -- '--import-playlist'
"$launcher_bin" --help | grep -q -- '--enable-tray-click'
test -r gnome/metadata.json
test -r gnome/extension.js
test ! -e "$XDG_DATA_HOME/gnome-shell/extensions/linuxwinamp-click@gabriel-moisa.github.io"
cmp linuxwinamp.svg "$launcher_data/icons/hicolor/scalable/apps/linuxwinamp-bolt.svg"
printf '#EXTM3U\n%s\n%s\n' "$PWD/demo.mp3" "$PWD/demo.mp3" >"$HOME/Muzică locală.m3u8"
dbus-run-session -- python3 -B - <<'PY'
import os
import subprocess
import time
from pathlib import Path

import dbus
from gi.repository import Gio
if hasattr(Gio, "DesktopAppInfo"):
    GioUnix = Gio
else:
    from gi.repository import GioUnix

import desktop
from launcher import VERSION
from media import DEMO
from state import StateStore, config_path

path = Path(os.environ["launcher_data"]) / "applications/linuxwinamp.desktop"
launcher = GioUnix.DesktopAppInfo.new_from_filename(str(path))
assert launcher.get_name()=="LinuxWinamp" and 'StartupWMClass=linuxwinamp' in path.read_text().splitlines()
assert launcher.get_icon().to_string()=="linuxwinamp-bolt"
assert launcher and set(launcher.get_supported_types()) == set(desktop.MIME_TYPES)
assert {"audio/vnd.wave", "audio/x-wavpack", "application/vnd.apple.mpegurl",
        "audio/x-aiff", "video/ogg", "video/vnd.avi"} <= set(desktop.MIME_TYPES)
bus = dbus.SessionBus()
def status():
    return subprocess.check_output([os.environ["launcher_bin"], "--status"], text=True, timeout=5)

assert "no player on this session bus" in status()
assert not bus.name_has_owner(desktop.NAME)
subprocess.run([os.environ["launcher_bin"], "--import-playlist",
                Path.home() / "Muzică locală.m3u8"], check=True, timeout=10)
assert launcher.launch([], None)
def wait_owner(expected):
    end = time.monotonic() + 10
    while bool(bus.name_has_owner(desktop.NAME)) != expected:
        assert time.monotonic() < end, "Launcher timeout"
        time.sleep(0.05)
wait_owner(True)
obj = bus.get_object(desktop.NAME, desktop.PATH, introspect=False)
try:
    props = dbus.Interface(obj, desktop.PROPS)
    assert props.Get(desktop.ROOT, "Identity") == "LinuxWinamp"
    assert props.Get(desktop.ROOT,"DesktopEntry") == "linuxwinamp"
    assert props.Get(desktop.PLAYER, "PlaybackStatus") == "Stopped"
    assert props.Get(desktop.PLAYER, "Metadata")["xesam:url"] == Path(DEMO).as_uri()
    player = dbus.Interface(obj, desktop.PLAYER)
    player.Play()
    end = time.monotonic() + 8
    while props.Get(desktop.PLAYER, "Position") <= 0:
        assert time.monotonic() < end, "Demo did not start"
        time.sleep(0.05)
    before = props.Get(desktop.PLAYER, "Position")
    report = status()
    assert f"Running    LinuxWinamp {VERSION} · {Path.cwd() / 'linuxwinamp.py'}" in report, report
    assert props.Get(desktop.PLAYER, "PlaybackStatus") == "Playing"
    assert props.Get(desktop.PLAYER, "Position") >= before
    player.Stop()
finally:
    dbus.Interface(obj, desktop.ROOT).Quit()
    wait_owner(False)
state = StateStore(config_path()).load()
assert state["playlists"] == {"Muzică locală": [DEMO, DEMO]}
assert state["queue"] == [DEMO]
print("Desktop launch, associations, command-line import, playback and clean exit passed")
PY
