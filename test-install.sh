#!/bin/sh
# Exercise the launcher from a clean home without consulting the desktop session.
set -eu
cd "$(dirname "$0")"
root=$(mktemp -d)
trap 'rm -rf -- "$root"' EXIT
export HOME="$root/Acasă LinxAmp" XDG_RUNTIME_DIR="$root/run"
export XDG_DATA_HOME="$HOME/.local/share" XDG_CONFIG_HOME="$HOME/.config"
export XDG_CACHE_HOME="$HOME/.cache" XDG_STATE_HOME="$HOME/.local/state"
export XDG_DATA_DIRS=/usr/share XDG_CONFIG_DIRS="$root/config"
export QT_QPA_PLATFORM="${LINXAMP_TEST_PLATFORM:-offscreen}" LINXAMP_TEST_SINK=1 GIO_USE_VFS=local GSETTINGS_BACKEND=memory
mkdir -m 700 "$HOME" "$XDG_RUNTIME_DIR" "$XDG_CONFIG_DIRS"
mkdir -p "$XDG_CONFIG_HOME" "$XDG_DATA_HOME/applications"

# Installing the player must not replace an existing file manager choice.
cat >"$XDG_DATA_HOME/applications/test-owner.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Test audio player
Exec=/usr/bin/false %U
MimeType=audio/mpeg;audio/flac;
EOF
cat >"$XDG_CONFIG_HOME/mimeapps.list" <<'EOF'
[Default Applications]
audio/mpeg=test-owner.desktop;
audio/flac=test-owner.desktop;
EOF
update-desktop-database "$XDG_DATA_HOME/applications"
# Query in a fresh process each time so GIO's cache cannot hide a change
# made by the installer, the command-line importer or the running player.
export CHECK_DEFAULTS="$root/check-defaults.py"
cat >"$CHECK_DEFAULTS" <<'PY'
import sys
from gi.repository import Gio

mpeg = sys.argv[2] if len(sys.argv) > 2 else "test-owner.desktop"
for mime, expected in (("audio/mpeg", mpeg), ("audio/flac", "test-owner.desktop")):
    app = Gio.AppInfo.get_default_for_type(mime, False)
    actual = app.get_id() if app else None
    assert actual == expected, (sys.argv[1], mime, actual, expected)
PY
python3 -B "$CHECK_DEFAULTS" before-install
if [ "${1:-}" = --system ]; then
    cd /usr/share/linxamp
    export launcher_data=/usr/share launcher_bin=/usr/bin/linxamp
    test -x "$launcher_bin"
else
    ./install.sh --no-deps
    export launcher_data="$XDG_DATA_HOME" launcher_bin="$HOME/.local/bin/linxamp"
    test "$launcher_bin" -ef linxamp.py
    for alias in linuxwinamp lw unda; do
        test "$HOME/.local/bin/$alias" -ef linxamp.py
    done
fi
python3 -B "$CHECK_DEFAULTS" installed
# If there are no other players, GIO can choose the only registered handler
# even without a default. Give it just our launcher and the system MIME data.
(
    export HOME="$root/fresh"
    export XDG_DATA_HOME="$HOME/.local/share" XDG_CONFIG_HOME="$HOME/.config"
    export XDG_CACHE_HOME="$HOME/.cache" XDG_STATE_HOME="$HOME/.local/state"
    if [ "${1:-}" = --system ]; then
        mkdir -p "$XDG_DATA_HOME/applications"
        cp "$launcher_data/applications/linxamp.desktop" \
           "$launcher_data/applications/linuxwinamp.desktop" "$XDG_DATA_HOME/applications/"
        update-desktop-database "$XDG_DATA_HOME/applications"
    else
        mkdir "$HOME"
        ./install.sh --no-deps
    fi
    export XDG_DATA_DIRS="$HOME/system"
    mkdir "$XDG_DATA_DIRS"
    ln -s /usr/share/mime "$XDG_DATA_DIRS/mime"
    python3 -B - <<'PY'
from gi.repository import Gio
from launcher import MIME_TYPES

assert any(app.get_id() == "linxamp.desktop" for app in Gio.AppInfo.get_all())
for mime in MIME_TYPES:
    app = Gio.AppInfo.get_default_for_type(mime, False)
    assert app is None, ("unexpected fallback", mime, app.get_id())
PY
)
version=$(python3 -B -c 'from launcher import VERSION; print(VERSION)')
test "$("$launcher_bin" --version)" = "LinxAmp $version · $PWD/linxamp.py"
"$launcher_bin" --help | grep -q -- '--import-playlist'
"$launcher_bin" --help | grep -q -- '--enable-tray-click'
test -r gnome/metadata.json
test -r gnome/extension.js
test ! -e "$XDG_DATA_HOME/gnome-shell/extensions/linuxwinamp-click@gabriel-moisa.github.io"
cmp linxamp.svg "$launcher_data/icons/hicolor/scalable/apps/linxamp-bolt.svg"
printf '#EXTM3U\n%s\n%s\n' "$PWD/demo.mp3" "$PWD/demo.mp3" >"$HOME/Muzică locală.m3u8"
dbus-run-session -- python3 -B - <<'PY'
import os
import shutil
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import dbus
from gi.repository import Gio
try:
    from gi.repository import GioUnix
except ImportError:
    GioUnix = Gio

import desktop
from file_associations import apply_defaults
from launcher import VERSION
from media import DEMO
from state import StateStore, config_path

path = Path(os.environ["launcher_data"]) / "applications/linxamp.desktop"
launcher = GioUnix.DesktopAppInfo.new_from_filename(str(path))
assert launcher and launcher.get_name() == "LinxAmp"
assert "StartupWMClass=linxamp" in path.read_text().splitlines()
assert launcher.get_icon().to_string() == "linxamp-bolt"
assert not launcher.get_supported_types()
legacy = GioUnix.DesktopAppInfo.new("linuxwinamp.desktop")
assert legacy and legacy.get_nodisplay() and not legacy.should_show()
assert not legacy.get_supported_types()
assert launcher.get_executable() == legacy.get_executable()
assert {"audio/vnd.wave", "audio/x-wavpack", "application/vnd.apple.mpegurl",
        "audio/x-aiff", "video/ogg", "video/vnd.avi"} <= set(desktop.MIME_TYPES)
bus = dbus.SessionBus()

def check_defaults(phase, mpeg="test-owner.desktop"):
    subprocess.run([sys.executable, "-B", os.environ["CHECK_DEFAULTS"], phase, mpeg],
                   check=True, timeout=5)

def status():
    return subprocess.check_output([os.environ["launcher_bin"], "--status"], text=True, timeout=5)

assert "no player on this session bus" in status()
assert not bus.name_has_owner(desktop.NAME)
subprocess.run([os.environ["launcher_bin"], "--import-playlist",
                Path.home() / "Muzică locală.m3u8"], check=True, timeout=10)
check_defaults("playlist import")
assert not bus.name_has_owner(desktop.NAME)

def wait_owner(expected):
    end = time.monotonic() + 10
    while bool(bus.name_has_owner(desktop.NAME)) != expected:
        assert time.monotonic() < end, "Launcher timeout"
        time.sleep(0.05)

@contextmanager
def running():
    wait_owner(True)
    obj = bus.get_object(desktop.NAME, desktop.PATH, introspect=False)
    try:
        props = dbus.Interface(obj, desktop.PROPS)
        assert props.Get(desktop.ROOT, "Identity") == "LinxAmp"
        assert props.Get(desktop.ROOT, "DesktopEntry") == "linxamp"
        assert set(props.Get(desktop.ROOT, "SupportedMimeTypes")) == set(desktop.MIME_TYPES)
        yield obj, props
    finally:
        dbus.Interface(obj, desktop.ROOT).Quit()
        wait_owner(False)

assert launcher.launch([], None)
with running() as (obj, props):
    check_defaults("startup")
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
    assert f"Running    LinxAmp {VERSION} · {Path.cwd() / 'linxamp.py'}" in report, report
    assert props.Get(desktop.PLAYER, "PlaybackStatus") == "Playing"
    assert props.Get(desktop.PLAYER, "Position") >= before
    player.Stop()
check_defaults("exit")
state = StateStore(config_path()).load()
assert state["association_prompt_seen"]
assert state["playlists"] == {"Muzică locală": [DEMO, DEMO]}
assert state["queue"] == [DEMO]

# Existing MIME choices may still refer to the ID shipped before 0.6.
assert legacy.set_as_default_for_type("audio/mpeg")
check_defaults("legacy MP3 association", "linuxwinamp.desktop")
assert legacy.launch([], None)
with running():
    check_defaults("legacy launch", "linuxwinamp.desktop")

failed = apply_defaults(["audio/mpeg"])
assert not failed, failed
check_defaults("explicit MP3 association", "linxamp.desktop")

# Exercise the same default-handler route as a double-click. No Play command
# is sent here, and the URI must survive spaces and non-ASCII characters.
song = Path.home() / "Piesă de încercare 01.mp3"
shutil.copyfile(DEMO, song)
uri = song.as_uri()
handler = Gio.File.new_for_uri(uri).query_default_handler(None)
assert handler.get_id() == "linxamp.desktop", handler.get_id()
assert Gio.AppInfo.launch_default_for_uri(uri, None)
with running() as (_, props):
    end = time.monotonic() + 10
    while True:
        metadata = props.Get(desktop.PLAYER, "Metadata")
        playback = props.Get(desktop.PLAYER, "PlaybackStatus")
        if (metadata.get("xesam:url") == uri and playback == "Playing"
                and props.Get(desktop.PLAYER, "Position") > 0):
            break
        assert time.monotonic() < end, (uri, playback, metadata)
        time.sleep(0.05)
    check_defaults("file manager launch", "linxamp.desktop")
    previous = GioUnix.DesktopAppInfo.new("test-owner.desktop")
    assert previous.set_as_default_for_type("audio/mpeg")
    check_defaults("external choice while playing")
check_defaults("exit after external choice")
assert launcher.launch([], None)
with running():
    check_defaults("restart after external choice")
check_defaults("final exit")
if path.parent.parent == Path(os.environ["XDG_DATA_HOME"]):
    # A source install uses a symlink in ~/.local/bin, unlike the menu entry.
    icon = path.parent.parent / "icons/hicolor/scalable/apps/linxamp-bolt.svg"
    icon.unlink()
    process = subprocess.Popen([os.environ["launcher_bin"]])
    try:
        with running():
            assert icon.read_bytes() == Path("linxamp.svg").read_bytes()
        assert process.wait(timeout=10) == 0
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
print("Desktop launch, playlist import, explicit MP3 association, file manager playback "
      "and preservation of FLAC and restored defaults passed")
PY
