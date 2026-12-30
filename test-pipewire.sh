#!/bin/bash
# Exercise the default output path with no connection to the user's sound server.
set -euo pipefail
cd "$(dirname "$0")"
bwrap --clearenv --unshare-all --die-with-parent \
    --ro-bind /usr /usr --ro-bind /etc /etc --ro-bind "$PWD" /app \
    --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 --symlink usr/sbin /sbin \
    --dev /dev --proc /proc --tmpfs /tmp --tmpfs /home --tmpfs /sys --tmpfs /var --tmpfs /run \
    --dir /home/test --perms 0700 --dir /run/test --chdir /app \
    --setenv XDG_RUNTIME_DIR /run/test --setenv HOME /home/test --setenv USER test \
    --setenv LANG C.UTF-8 --setenv PATH /usr/bin:/usr/sbin --setenv GIO_USE_VFS local \
    --setenv GSETTINGS_BACKEND memory --setenv QT_QPA_PLATFORM offscreen \
    --setenv PULSE_SERVER unix:/run/test/pulse/native -- bash -eu <<'SANDBOX'
test ! -e /dev/snd && test ! -e /run/test/pipewire-0 && test ! -e /run/test/pulse/native || exit 1
# Keep D-Bus service activation out of this session.
cat > /tmp/bus.conf <<'BUS'
<busconfig>
  <type>session</type><listen>unix:tmpdir=/tmp</listen><auth>EXTERNAL</auth>
  <policy context="default"><allow send_destination="*"/><allow receive_sender="*"/><allow own="*"/></policy>
</busconfig>
BUS
dbus-run-session --config-file=/tmp/bus.conf -- bash -eu <<'SOUND'
# WirePlumber 0.4 watches these directories even in a headless session.
mkdir -p /run/systemd/{machines,seats,sessions,users}
pipewire >/tmp/pipewire.log 2>&1 &
server=$!
# WirePlumber exits on an initial connection failure. Let the private
# server finish opening its socket even on a busy test machine.
for i in {1..100}; do
    if [[ -S "$XDG_RUNTIME_DIR/pipewire-0" ]]; then break; fi
    if ! kill -0 "$server" 2>/dev/null; then break; fi
    sleep 0.05
done
if [[ ! -S "$XDG_RUNTIME_DIR/pipewire-0" ]]; then
    tail -n 8 /tmp/pipewire.log >&2
    exit 1
fi
wireplumber >/tmp/session.log 2>&1 &
session=$!
pipewire-pulse >/tmp/pulse.log 2>&1 &
pulse=$!
cleanup() {
    if (( $? != 0 )); then tail -n 8 /tmp/*.log >&2 || true; fi
    kill "$session" "$pulse" "$server" 2>/dev/null || true
}
trap cleanup EXIT
for i in {1..100}; do
    if pactl get-default-sink 2>/dev/null | grep -qx auto_null; then break; fi
    sleep 0.05
done
pactl get-default-sink | grep -x auto_null
pactl load-module module-null-sink sink_name=Silent rate=48000 channels=2 >/dev/null
for i in {1..100}; do
    if pactl list short sinks | grep -qw Silent; then break; fi
    sleep 0.05
done
pactl set-default-sink Silent
pactl set-sink-volume Silent 100%
pactl set-sink-mute Silent 0
pactl get-default-sink | grep -x Silent
pactl list short sources | grep -F Silent.monitor
python3 -B -u - <<'PY'
import math
import os
import subprocess
import sys
import time
import wave
from array import array
from pathlib import Path
from tempfile import TemporaryFile

from PyQt6 import sip
from PyQt6.QtCore import QTimer
from PyQt6.QtTest import QTest
from linuxwinamp import Window, application, run_player
from state import StateStore, config_path, defaults

assert not Path("/dev/snd").exists() and os.environ["PULSE_SERVER"] == "unix:/run/test/pulse/native"
RATE, AMP = 48000, 8192
FRAMES = RATE // 20
BLOCK = 2 * FRAMES * 4  # 50 ms of stereo, float32


def tone(freq):
    path = f"/tmp/{freq}.wav"
    samples = array("h")
    for i in range(RATE):
        value = round(AMP * math.sin(math.tau * freq * i / RATE))
        samples.extend((value, value))
    if sys.byteorder == "big":
        samples.byteswap()
    with wave.open(path, "wb") as stream:
        stream.setparams((2, 2, RATE, 0, "NONE", ""))
        stream.writeframes(samples.tobytes() * 40)
    return path


def rms(channel):
    return math.sqrt(2 * sum(x * x for x in channel) / FRAMES) * 32768 / AMP


def component(channel, freq):
    # Both tones have an integer number of periods per measurement.
    phase = math.tau * freq / RATE

    def project(f):
        return sum(x * f(i * phase) for i, x in enumerate(channel))

    return math.hypot(project(math.cos), project(math.sin)) * 2 * 32768 / (AMP * FRAMES)


def expect(name, left, right, *, tones=None, tolerance=0.03):
    # Ignore older data and require fresh, consecutive blocks after the action.
    offset = os.fstat(fd).st_size
    deadline = time.monotonic() + 2.5
    streak = 0
    values = ()
    while time.monotonic() < deadline:
        QTest.qWait(20)
        assert capture.poll() is None and not errors, (capture.returncode, errors)
        data = os.pread(fd, BLOCK, offset)
        if len(data) < BLOCK:
            continue
        offset += BLOCK
        samples = array("f", data)
        if sys.byteorder == "big":
            samples.byteswap()
        a, b = samples[::2], samples[1::2]
        values = (rms(a), rms(b))
        goals = (left, right)
        if tones:
            values += (component(a, 500), component(a, 900))
            goals += tones
        streak = streak + 1 if all(abs(x - y) < tolerance for x, y in zip(values, goals)) else 0
        if streak >= 3:
            print(name, *(round(x, 3) for x in values))
            return
    raise AssertionError((name, values, left, right, tones))


settings = defaults()
settings.update(queue=[tone(500), tone(900)], volume=100, enabled=False, fade=0)
StateStore(config_path()).write(settings)
app = application()
w = Window()
errors = []
w.error = errors.append
w.show()
with TemporaryFile() as output:
    fd = output.fileno()
    capture = subprocess.Popen(
        [
            "parec",
            "--device=Silent.monitor",
            "--rate=48000",
            "--channels=2",
            "--format=float32le",
            "--raw",
            "--latency-msec=20",
            "--process-time-msec=10",
        ],
        stdout=output,
    )
    try:
        w.play()
        expect("start", 1, 1, tones=(1, 0))
        w.set_volume(50)
        expect("half", 0.5, 0.5)
        w.option("mute", True)
        expect("mute", 0, 0)
        w.option("mute", False)
        expect("unmute", 0.5, 0.5)
        for pos, left, right in [(100, 0, 0.5), (-100, 0.5, 0), (0, 0.5, 0.5)]:
            w.option("balance", pos)
            expect(f"balance {pos}", left, right)
        w.toggle()
        expect("pause", 0, 0)
        w.toggle()
        expect("resume", 0.5, 0.5)
        w.set_volume(100)
        w.hide()
        QTest.qWait(250)
        expect("hidden", 1, 1)
        w.reveal()
        expect("shown", 1, 1)
        w.start(1, fade=2)
        expect("overlap", math.sqrt(0.5), math.sqrt(0.5), tones=(0.5, 0.5), tolerance=0.09)
        expect("next", 1, 1, tones=(0, 1))
        w.engine.fade_stop(1.5)
        expect("fade midpoint", 0.5, 0.5, tolerance=0.1)
        expect("fade to silence", 0, 0)
        assert w.engine.state == "Stopped" and not errors
        # A selected device must survive shutdown without keeping the monitor alive.
        assert w.engine.set_output("Silent")
        monitor = w.engine.outputs
        assert monitor.provider is not None
    finally:
        capture.terminate()
        capture.wait(timeout=3)
        # Use the same teardown as the desktop player. The independent video
        # window and the engine must be gone before Python releases Qt.
        QTimer.singleShot(0, app.quit)
        status = run_player(app, w)
        assert status == 0 and sip.isdeleted(w) and sip.isdeleted(w.video) and sip.isdeleted(w.engine)
    assert monitor.provider is None
    assert StateStore(config_path()).load()["audio_output"] == "Silent"
PY
echo "Private PipeWire output, stereo levels, pause, crossfade and stop passed"
LINUXWINAMP_PRIVATE_OUTPUT=1 python3 -B -u -m unittest -v test_audio_output.TestLiveOutput
SOUND
SANDBOX
