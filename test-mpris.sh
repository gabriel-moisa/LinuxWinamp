#!/bin/sh
# Use a private session bus so the test cannot send commands to a running player.
set -eu
cd "$(dirname "$0")"
if [ "${1:-}" != --isolated ]; then
    exec dbus-run-session -- ./test-mpris.sh --isolated
fi
export XDG_CONFIG_HOME="$(mktemp -d)"
export QT_QPA_PLATFORM=offscreen UNDA_TEST_SINK=1
./unda.py &
pid=$!
cleanup() {
    kill "$pid" 2>/dev/null || true
    rm -rf "$XDG_CONFIG_HOME"
}
trap cleanup EXIT
call(){ gdbus call --session --timeout 5 --dest org.mpris.MediaPlayer2.unda --object-path /org/mpris/MediaPlayer2 --method "$@"; }
player(){ call org.mpris.MediaPlayer2.Player."$@"; }
getprop(){ call org.freedesktop.DBus.Properties.Get org.mpris.MediaPlayer2.Player "$@"; }
gdbus wait --session -t 10 org.mpris.MediaPlayer2.unda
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
call org.freedesktop.DBus.Properties.Set org.mpris.MediaPlayer2.Player Volume '<0.32>'
getprop Volume | grep '0.32'
player Stop
getprop PlaybackStatus | grep Stopped
cp demo.mp3 "$XDG_CONFIG_HOME/remote.mp3"
./unda.py "$XDG_CONFIG_HOME/remote.mp3"
sleep .5
getprop Metadata | grep -q remote.mp3
getprop PlaybackStatus | grep Playing
call org.mpris.MediaPlayer2.Quit
wait "$pid"
echo 'MPRIS and second instance passed'
