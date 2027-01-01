"""Optional per-stream DSP and player transport controls."""

import math
import re
from pathlib import Path

from PyQt6.QtWidgets import QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QInputDialog

from playlists import web

HZ = (
    20,
    25,
    31.5,
    40,
    50,
    63,
    80,
    100,
    125,
    160,
    200,
    250,
    315,
    400,
    500,
    630,
    800,
    1000,
    1250,
    1600,
    2000,
    2500,
    3150,
    4000,
    5000,
    6300,
    8000,
    10000,
    12500,
    16000,
    20000,
)
RATES = (0, 44100, 48000, 88200, 96000, 176400, 192000)
FORMATS = ("Auto", "S16LE", "S24LE", "S32LE", "F32LE")
FIELDS = {
    "tempo": ("Tempo ×", 1, 0.5, 2),
    "pitch": ("Pitch ±", 0, -12, 12),
    "width": ("Stereo ×", 1, 0, 2),
    "reverb": ("Reverb %", 0, 0, 100),
    "compression": ("Compressor %", 0, 0, 100),
    "limit": ("Limiter dB", 0, -18, 0),
    "frequency": ("PEQ Hz", 1000, 20, 20000),
    "q": ("PEQ Q", 1, 0.1, 20),
    "gain": ("PEQ dB", 0, -12, 12),
}
OPTIONS = ("genre_eq", "equal_power", "remember_position")


def validated(raw):
    if not isinstance(raw, dict):
        raw = {}
    result = {}
    for key, (_, default, low, high) in FIELDS.items():
        value = raw.get(key)
        result[key] = value if type(value) in (float, int) and low <= value <= high else default
    for key in OPTIONS:
        result[key] = raw.get(key) is True
    result["rate"] = raw.get("rate") if type(raw.get("rate")) is int and raw["rate"] in RATES else 0
    result["format"] = raw.get("format") if raw.get("format") in FORMATS else "Auto"
    gains = raw.get("bands")
    result["bands"] = (
        gains.copy()
        if isinstance(gains, list)
        and len(gains) == 31
        and all(type(g) in (int, float) and -12 <= g <= 12 for g in gains)
        else [0] * 31
    )
    return result


def effects(options):
    parts = []
    if options["tempo"] != 1 or options["pitch"]:
        parts.append(f"pitch tempo={options['tempo']} pitch={2 ** (options['pitch'] / 12)}")
    if any(options["bands"]):
        parts.append("equalizer-nbands name=thirds num-bands=31")
    if options["gain"]:
        parts.append("equalizer-nbands name=parametric num-bands=1")
    if options["width"] != 1:
        side = (1 - options["width"]) / 2
        scale = max(1, options["width"])
        a, b = f"(float){(1 - side) / scale}", f"(float){side / scale}"
        parts.append(f'audioconvert mix-matrix="<<{a},{b}>,<{b},{a}>>"')
    if options["reverb"]:
        parts.append(f"freeverb level={options['reverb'] / 100}")
    if options["compression"]:
        parts.append(f"audiodynamic threshold=0.4 ratio={1 - options['compression'] / 100}")
    return "".join(part + " ! " for part in parts)


def set_bands(audio, options, rate):
    def peak(band, hz, q, gain):
        band.props.type = "peak"
        band.props.freq = min(hz, rate * 0.49)
        band.props.bandwidth = min(hz / q, rate * 0.49)
        band.props.gain = gain if hz < rate / 2 else 0

    bank = audio.get_by_name("thirds")
    if bank:
        for i, hz in enumerate(HZ):
            peak(bank.get_child_by_index(i), hz, 4.318, options["bands"][i])
    param = audio.get_by_name("parametric")
    if param:
        peak(param.get_child_by_index(0), options["frequency"], options["q"], options["gain"])


def edit(w):
    opts = validated(w.s["dsp"])
    dialog, layout = w.dialog("DSP")
    form = QFormLayout(dialog.scrollable_fields())
    controls = {}
    for key, label, choices in (("rate", "Hz", RATES), ("format", "PCM", FORMATS)):
        field = QComboBox()
        for value in choices:
            field.addItem(str(value) if value and value != "Auto" else w.t("System default"), value)
        field.setCurrentIndex(choices.index(opts[key]))
        form.addRow(label, field)
        controls[key] = field.currentData
    for key, label in zip(OPTIONS, ("Genre → EQ", "Crossfade ≈", "Resume"), strict=True):
        check = QCheckBox(w.t(label))
        check.setChecked(opts[key])
        form.addRow(check)
        controls[key] = check.isChecked

    def spin(label, value, low, high):
        field = QDoubleSpinBox()
        field.setRange(low, high)
        field.setSingleStep(0.05 if high <= 2 else 0.5)
        field.setValue(value)
        form.addRow(w.t(label), field)
        return field

    for key, (title, _, low, high) in FIELDS.items():
        controls[key] = spin(title, opts[key], low, high).value
    bands = [
        spin(f"{hz} Hz · dB", gain, -12, 12) for hz, gain in zip(HZ, opts["bands"], strict=True)
    ]
    if w.accept_dialog(dialog, layout):
        w.s["dsp"] = {key: get() for key, get in controls.items()}
        w.s["dsp"]["bands"] = [band.value() for band in bands]
        w.dirty()
        w.show_notice(w.t("Apply to the next output stream on supported devices."))


def sleep_timer(w):
    timer = w.sleep_timer
    minutes, ok = QInputDialog.getInt(
        w,
        w.t("Sleep timer"),
        "min · 0 = " + w.t("Off"),
        max(0, math.ceil(timer.remainingTime() / 60000)),
        0,
        1440,
    )
    if ok:
        timer.stop()
        if minutes:
            timer.start(minutes * 60000)


def chapters(src):
    if not src or web(src):
        return []
    path = Path(src)
    try:
        cue = path.with_suffix(".cue")
        if not cue.is_file() or cue.stat().st_size > 1024 * 1024:
            return []
        text = cue.read_text(encoding="utf-8-sig")
    except (OSError, ValueError):
        return []
    result = []
    active = True
    title = track = ""
    for line in text.splitlines():
        key, _, arg = line.strip().partition(" ")
        key = key.upper()
        if key == "FILE":
            active = arg.rsplit(" ", 1)[0].strip('"').casefold() == path.name.casefold()
            track = ""
        elif key == "TRACK":
            track = arg.partition(" ")[0]
            title = ""
        elif key == "TITLE":
            title = arg.strip('"')
        elif key == "INDEX" and active and track:
            match = re.fullmatch(r"01\s+(\d{1,4}):([0-5]\d):(\d\d)", arg)
            if match:
                m, s, f = map(int, match.groups())
                if f < 75:
                    result.append((m * 60 + s + f / 75, (track + " " + title)[:200]))
    return result[:500]


def menu(w, parent):
    sub = parent.addMenu("DSP · A–B")
    sub.addAction("DSP · EQ 31", lambda: edit(w))
    if w.src and not web(w.src):
        from music_tools import show_lyrics

        sub.addAction("LRC", lambda: show_lyrics(w))
    sub.addAction(w.t("Sleep timer"), lambda: sleep_timer(w))
    if w.s["radio_history"]:
        history = sub.addMenu(w.t("History") + " · ICY")
        for entry in w.s["radio_history"][:30]:
            history.addAction(entry.replace("&", "&&")).setEnabled(False)
    engine = w.engine
    if not engine.current or not engine.duration or web(w.src):
        return
    sub.addAction("A", lambda: setattr(w, "loop_points", (engine.position, None)))
    start, _ = w.loop_points
    if start is not None:

        def mark():
            if engine.position > start + 0.25:
                w.loop_points = (start, engine.position)
                engine.seek(start)

        sub.addAction("B", mark)
        sub.addAction("A–B · " + w.t("Off"), lambda: setattr(w, "loop_points", (None, None)))
    entries = chapters(w.src)
    if entries:
        cue = sub.addMenu("CUE")
        for pos, title in entries:
            cue.addAction(title.replace("&", "&&"), lambda checked=False, t=pos: engine.seek(t))


def direct_pcm(args):
    """Send an existing PCM WAV to an explicit hardware device at native volume."""
    import os
    import wave

    if len(args) != 2 or not re.fullmatch(r"hw:\d{1,3},\d{1,3}", args[0]):
        raise ValueError("Usage: linxamp --direct-pcm hw:CARD,DEVICE FILE.wav")
    path = Path(args[1]).resolve(strict=True)
    if not path.is_file():
        raise ValueError("Expected a regular WAV file")
    try:
        with wave.open(str(path), "rb") as wav:
            if wav.getcomptype() != "NONE" or wav.getsampwidth() not in (2, 3, 4):
                raise ValueError("Unsupported WAV encoding")
    except (wave.Error, EOFError) as error:
        raise ValueError("Expected a PCM WAV file") from error
    command = [
        "aplay",
        "--fatal-errors",
        "--disable-resample",
        "--disable-channels",
        "--disable-format",
        "--disable-softvol",
        "-D",
        args[0],
        "-t",
        "wav",
        str(path),
    ]
    os.execvp(command[0], command)
