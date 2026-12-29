"""Equalizer layouts and Winamp 1.1 presets. Gains are in dB, preamp first."""

from pathlib import Path

from PyQt6.QtCore import QIODevice, QSaveFile

BANDS = [70, 180, 320, 600, 1000, 3000, 6000, 12000, 14000, 16000]
# A preset stores slider positions, just like EQF. Changing the frequency
# layout never rewrites those values. The first value is preamp gain in dB.
PRESET_GROUPS = {
    "Bass and treble": {
        "Bass +": [-5, 7, 5, 3, 1, 0, 0, 0, 0, 0, 0],
        "Full Bass": [-9.5, 8, 4, 1, -1, -1, 0, 0, 0, 0, 0],
        "Full Bass & Treble": [-7, 6, 3, 0, -1, -2, 0, 2, 3, 2, 3],
        "Full Treble": [-6.5, -1, -1, 0, 0, 1, 2, 3, 4, 3, 4],
        "Bass Cut": [0, -6, -4, -1, 0, 0, 0, 0, 0, 0, 0],
        "Treble Cut": [0, 0, 0, 0, 0, 0, -1, -3, -4, -4, -5],
        "Warm": [-3, 2, 2, 1, 0, 0, -0.5, -1, -1, -1, -1.5],
        "Soft": [-1, 0, 0.5, 0.5, 0, -1, -2, -2.5, -1, -1, -1],
    },
    "Rock and blues": {
        "Rock": [-3, 5, 3, -2, -3, -1, 2, 4, 5, 4, 3],
        "Classic Rock": [-4, 3, 2, -1, -1, 1, 2, 2, 1.5, 1, 0.5],
        "Soft Rock": [-3, 2, 1, 0, 0, 1, 1.5, 0, -0.5, -1, -1],
        "Alternative": [-3, 2, 0, -1, 0.5, 2, 1, -0.5, 1, 0.5, 1],
        "Metal": [-5, 4, 2, -2, -3, 0, 3, 2, 0.5, 1, 1],
        "Acoustic": [-3.5, -1, 0, 1, -0.5, 1, 2.5, 1, 1, 0.5, 0.5],
        "Blues": [-3, 1, 2, 1, -1, 0.5, 2, -0.5, 0, -0.5, -1],
    },
    "Dance and electronic": {
        "Electronic": [-4, 6, 4, 2, 0, -2, 1, 1, 4, 4, 5],
        "Club": [-5.5, 3, 4, 1, -1, -1, 1, 1, 1, 1, 0],
        "Dance": [-5, 4, 2, 0, -1, 0, 1, 2, 2, 1, 1],
        "Deep House": [-6, 5, 3, -1, -1, 0, 0.5, 0.5, 1, 0, 0],
        "Techno": [-5, 4, 3, -2, -1, -1, 1, 2, 1.5, 0.5, 1],
        "Trance": [-4, 3, 1, -1, -1, 0, 1, 2, 2, 1.5, 2],
        "Drum & Bass": [-7, 6, 2, -2, -1, 0, 2, 2, 1, -0.5, 1],
        "Dubstep": [-7, 6, 1, 1, -2, -1, 2, -1, 0.5, 0, 1],
        "Synthwave": [-4, 3, 2, 1, -0.5, -1, 0, 1, -0.5, -1, 0],
    },
    "Pop and rhythm": {
        "Pop": [-2, -1, 2, 4, 5, 3, 0, -1, -1, 0, 1],
        "R&B": [-4.5, 3.5, 2, 0, -0.5, 1, 1, 0, 1, 1, 0],
        "Hip-Hop": [-6, 5, 3, 0, -2, 0, 2, 1, 0, 0, 0],
        "Soul": [-3, 1.5, 2, 0, 1, 1, 0.5, -1, 0, 0, 0],
        "Funk": [-4, 2, 3, -1, -1, 0.5, 2, 1, 1, 0, 0],
        "Reggae": [-5, 4, 3, 0, -1, 0, 1, -0.5, 0.5, 0, -1],
        "Ska": [-3, 1, 2, 0, -1, 1.5, 2, 1, 0, -1, -1],
        "Latin": [-3, 2, 1, -1, 0, 0, 2, 1.5, 1, 0.5, 0],
    },
    "Jazz and live music": {
        "Jazz": [-2, 3, 2, 1, 2, -1, -1, 0, 2, 3, 4],
        "Classical": [-2, 3, 2, 1, 0, 0, 0, -1, -3, -3, -4],
        "Piano": [-2.5, -1, 1, 0.5, 0, 1, 1.5, 0, -0.5, 0, -1],
        "Large Hall": [-4, 3, 2, 0, -1.5, -1.5, -1, 0, 0, -1, -1],
        "Live": [-3, 0, 0.5, -1, 1, 2, 2, 0.5, 0, 0, 1],
        "Party": [-5, 4, 3, 1, 0, -1, 0, 1, 2, 1, 1],
    },
    "Voice and film": {
        "Podcast": [-3, -5, -3, 1, 3, 4, 4, 2, 0, -2, -3],
        "Clear Vocals": [-4, -2, -1, -1, 1, 2, 3, 0.5, 0.5, 0, 0],
        "Audiobook": [-3, -4, -2, 0, 1, 2, 1.5, -1, -2, -2, -3],
        "Dialogue": [-4.5, -5, -3, -1, 0, 1, 3.5, 2, -1, -2, -2],
        "Cinema": [-4, 3, 1, -1, -1, 1, 2, 1, 0, 1, 1],
    },
    "Speakers and headphones": {
        "Headphones": [-2, 1.5, 0, -1, 0, 0, 0.5, -1.5, 0, 0, 1],
        "Laptop Speakers": [-3, -4, 2, 2, -1, -1, 1.5, 1, 0, 0, 0],
        "Small Speakers": [-3.5, -2, 3, 1, 0, 0, 0, -1, 1, 0.5, 0],
        "Car": [-3.5, -2, -2, -1, 0, 1.5, 2, 2, 1, 0, 0],
        "Late Night": [-2, -4, -2, 0, 0, 1, 1, -1.5, -3, -3, -4],
        "Low Volume": [-5.5, 4.5, 2, 0, 0, 0, 0, 1, 2, 1, 2],
    },
}
PRESETS = {"Flat": [0] * 11}
for group in PRESET_GROUPS.values():
    PRESETS.update(group)

ISO_BANDS = [31.5, 63, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]


def frequencies(layout):
    return ISO_BANDS if layout == "ISO" else BANDS


def current_preset(settings, preferred=None):
    """Preserve the chosen name when two presets have identical slider values."""
    gains, saved = settings["eq"], settings["presets"]
    if preferred and PRESETS.get(preferred, saved.get(preferred)) == gains:
        return preferred
    for bank in (PRESETS, saved):
        for name, values in bank.items():
            if values == gains:
                return name
    return None


def valid_gains(values):
    return (
        isinstance(values, list)
        and len(values) == 11
        and all(type(value) in (int, float) and -12 <= value <= 12 for value in values)
    )


EQF_HEADER = b"Winamp EQ library file v1.1\x1a!--"
NAME_SIZE = 257
RECORD_SIZE = NAME_SIZE + 11


def decode_gain(byte):
    # The zero point is asymmetric: 31 steps above it and 32 below.
    if byte > 63:
        raise ValueError("Invalid EQF preset")
    return round((31 - byte) * 12 / (31 if byte < 31 else 32), 1)


def encode_gain(gain):
    return round(31 - gain * (31 if gain > 0 else 32) / 12)


def read_presets(path):
    path = Path(path)
    presets = []
    with path.open("rb") as file:
        if file.read(len(EQF_HEADER)) != EQF_HEADER:
            raise ValueError("Invalid EQF preset")
        while record := file.read(RECORD_SIZE):
            if len(record) != RECORD_SIZE:
                raise ValueError("Invalid EQF preset")
            name = record[:NAME_SIZE].split(b"\x00", 1)[0]
            try:
                text = name.decode("utf-8")
            except UnicodeDecodeError:
                text = name.decode("cp1252", errors="replace")
            gains = [decode_gain(b) for b in record[NAME_SIZE:]]
            presets.append((text.strip() or path.stem, [gains[-1], *gains[:-1]]))
    if not presets:
        raise ValueError("Invalid EQF preset")
    return presets


def import_presets(target, entries, custom):
    """Keep both versions of a name collision, including built-in presets."""
    occupied = {name.casefold() for name in (*PRESETS, *target, custom)}
    suffixes = {}
    imported = []
    for name, gains in entries:
        base = name.casefold()
        candidate = name
        number = suffixes.get(base, 1)
        while candidate.casefold() in occupied:
            number += 1
            candidate = f"{name} ({number})"
        occupied.add(candidate.casefold())
        suffixes[base] = number
        target[candidate] = list(gains)
        imported.append(candidate)
    return imported


def export_preset(path, name, gains):
    encoded = name.encode("utf-8")
    if len(encoded) >= NAME_SIZE or b"\x00" in encoded or not valid_gains(gains):
        raise ValueError("Invalid EQF preset")
    data = EQF_HEADER + encoded.ljust(NAME_SIZE, b"\x00")
    data += bytes(encode_gain(g) for g in [*gains[1:], gains[0]])
    file = QSaveFile(str(path))
    if not file.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError(file.errorString())
    if file.write(data) != len(data) or not file.commit():
        raise OSError(file.errorString())
