#!/bin/sh
# Use a private session bus so the test cannot send commands to a running player.
set -eu
cd "$(dirname "$0")"
if [ "${1:-}" != --isolated ]; then
    exec dbus-run-session -- ./test-mpris.sh --isolated
fi
export XDG_CONFIG_HOME="$(mktemp -d)"
export XDG_RUNTIME_DIR="$XDG_CONFIG_HOME" HOME="$XDG_CONFIG_HOME"
export XDG_DATA_HOME="$XDG_CONFIG_HOME/data" XDG_CACHE_HOME="$XDG_CONFIG_HOME/cache"
export XDG_STATE_HOME="$XDG_CONFIG_HOME/state"
export QT_QPA_PLATFORM=offscreen LINUXWINAMP_TEST_SINK=1
./linuxwinamp.py &
pid=$!
regular=org.mpris.MediaPlayer2.linuxwinamp
preview="$regular.windows_preview"
owner="$regular"
preview_pid=
cleanup() {
    if [ -n "$preview_pid" ]; then kill "$preview_pid" 2>/dev/null || true; fi
    kill "$pid" 2>/dev/null || true
    rm -rf "$XDG_CONFIG_HOME"
}
trap cleanup EXIT
call(){ gdbus call --session --timeout 5 --dest "$owner" --object-path /org/mpris/MediaPlayer2 --method "$@"; }
player(){ call org.mpris.MediaPlayer2.Player."$@"; }
getprop(){ call org.freedesktop.DBus.Properties.Get org.mpris.MediaPlayer2.Player "$@"; }
setprop(){ call org.freedesktop.DBus.Properties.Set org.mpris.MediaPlayer2.Player "$@"; }
volume_is(){
    getprop Volume | LC_ALL=C awk -F '[<>]' -v expected="$1" '
        NF == 3 && ($2 + 0) == expected { ok = 1 }
        END { exit !ok }
    '
}
gdbus wait --session -t 10 "$regular"
sleep .3
getprop Metadata | grep -q 'Midnight Circuit'
getprop PlaybackStatus | grep Stopped
player Play
sleep .7
getprop PlaybackStatus | grep Playing
getprop CanSeek | grep true
player Pause
getprop PlaybackStatus | grep Paused
player Seek 5000000
getprop Position | grep -E 'int64 [5-9][0-9]{6}'
setprop Volume '<0.32>'
volume_is 0.32
setprop Volume '<0.29>'
volume_is 0.29
setprop Shuffle '<true>'
getprop Shuffle | grep true
setprop LoopStatus "<'Track'>"
getprop LoopStatus | grep Track
if setprop Shuffle "<'false'>" 2>"$XDG_CONFIG_HOME/invalid"; then exit 1; fi
grep -q 'InvalidArgs' "$XDG_CONFIG_HOME/invalid"
getprop Shuffle | grep true
if getprop Unknown 2>"$XDG_CONFIG_HOME/invalid"; then exit 1; fi
grep -q 'UnknownProperty' "$XDG_CONFIG_HOME/invalid"
call org.freedesktop.DBus.Properties.Get org.mpris.MediaPlayer2 SupportedMimeTypes | grep -q 'video/x-matroska'
# Forwarding to an existing player must not start a second GUI.
QT_QPA_PLATFORM=unavailable XDG_ACTIVATION_TOKEN=test-activation ./linuxwinamp.py
getprop PlaybackStatus | grep Paused
printf '#EXTM3U\n#EXTINF:-1,Radio test\nhttps://example.org/live\n' >"$XDG_CONFIG_HOME/RADIO.m3u8"
./linuxwinamp.py --import-playlist "$XDG_CONFIG_HOME/RADIO.m3u8"
getprop PlaybackStatus | grep Paused
getprop Metadata | grep -q 'Midnight Circuit'
player Stop
getprop PlaybackStatus | grep Stopped
cp demo.mp3 "$XDG_CONFIG_HOME/remote.mp3"
python3 - "$XDG_CONFIG_HOME/remote.png" <<'PY'
import sys
from PyQt6.QtGui import QImage

image = QImage(1200, 600, QImage.Format.Format_RGB32)
image.fill(0xFF00FF00)
assert image.save(sys.argv[1])
PY
./linuxwinamp.py "$XDG_CONFIG_HOME/remote.mp3"
sleep .5
getprop Metadata | grep -q remote.mp3
getprop PlaybackStatus | grep Playing
python3 - <<'PY'
import os
import time
from pathlib import Path
from urllib.parse import unquote, urlsplit

import dbus
from PyQt6.QtGui import QImage

player = dbus.SessionBus().get_object("org.mpris.MediaPlayer2.linuxwinamp", "/org/mpris/MediaPlayer2")
props = dbus.Interface(player, "org.freedesktop.DBus.Properties")
for _ in range(50):
    metadata = props.Get("org.mpris.MediaPlayer2.Player", "Metadata")
    if "mpris:artUrl" in metadata:
        break
    time.sleep(.05)
url = urlsplit(metadata["mpris:artUrl"])
assert url.scheme == "file"
path = Path(unquote(url.path))
assert path.parent.parent == Path(os.environ["XDG_RUNTIME_DIR"])
assert not path.parent.stat().st_mode & 0o077
image = QImage(str(path))
assert (image.width(), image.height()) == (512, 256)
assert image.pixelColor(0, 0).name() == "#00ff00"
PY
./linuxwinamp.py "$PWD/demo.mp3"
sleep .5
getprop Metadata | grep -q demo.mp3
if getprop Metadata | grep -q mpris:artUrl; then exit 1; fi
test -z "$(find "$XDG_RUNTIME_DIR" -name 'linuxwinamp-art-*' -print -quit)"
./linuxwinamp.py "$XDG_CONFIG_HOME/remote.mp3"
sleep .5
getprop Metadata | grep -q mpris:artUrl
# Two independently addressable players must coexist on the desktop bus.
player Pause
./linuxwinamp.py --preview &
preview_pid=$!
gdbus wait --session -t 10 "$preview"
sleep .3
owner="$preview"
call org.freedesktop.DBus.Properties.Get org.mpris.MediaPlayer2 Identity | grep -q 'LinuxWinamp Preview'
getprop PlaybackStatus | grep Stopped
getprop Metadata | grep -q 'Midnight Circuit'
setprop Volume '<0.17>'
cp "$XDG_CONFIG_HOME/RADIO.m3u8" "$XDG_CONFIG_HOME/Preview only.m3u8"
QT_QPA_PLATFORM=unavailable ./linuxwinamp.py --preview --import-playlist "$XDG_CONFIG_HOME/Preview only.m3u8"
QT_QPA_PLATFORM=unavailable ./linuxwinamp.py --preview "$PWD/demo.mp3"
sleep .5
getprop Metadata | grep -q demo.mp3
getprop PlaybackStatus | grep Playing
volume_is 0.17
owner="$regular"
getprop Metadata | grep -q remote.mp3
getprop PlaybackStatus | grep Paused
QT_QPA_PLATFORM=unavailable ./linuxwinamp.py
owner="$preview"
getprop PlaybackStatus | grep Playing
call org.mpris.MediaPlayer2.Quit
wait "$preview_pid"
preview_pid=
owner="$regular"
getprop PlaybackStatus | grep Paused
call org.mpris.MediaPlayer2.Quit
wait "$pid"
python3 - <<'PY'
from pathlib import Path

import launcher
from playlists import read_playlist
from state import StateStore, config_path

state = StateStore(config_path()).load()
assert state["playlists"]["RADIO"] == ["https://example.org/live"]
assert state["station_names"] == {"https://example.org/live": "Radio test"}
assert "Preview only" not in state["playlists"]
music = Path.home() / "Music"
assert list(read_playlist(music / "RADIO.m3u8")) == state["playlists"]["RADIO"]
assert not (music / "Preview only.m3u8").exists()
original = config_path()
launcher.use_preview()
assert config_path() == original.parents[1] / "linuxwinamp-windows-preview/linuxwinamp/state.json"
preview = StateStore(config_path()).load()
assert preview["playlists"]["Preview only"] == ["https://example.org/live"]
assert "RADIO" not in preview["playlists"]
assert preview["volume"] == 17
PY
test -z "$(find "$XDG_RUNTIME_DIR" -name 'linuxwinamp-art-*' -print -quit)"
echo 'MPRIS and second instance passed'
