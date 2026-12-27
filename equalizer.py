"""Equalizer layouts and Winamp 1.1 presets. Gains are in dB, preamp first."""

from pathlib import Path

from PyQt6.QtCore import QIODevice, QSaveFile

BANDS = [70, 180, 320, 600, 1000, 3000, 6000, 12000, 14000, 16000]
PRESETS = {
    "Flat": [0] * 11,
    "Rock": [-3, 5, 3, -2, -3, -1, 2, 4, 5, 4, 3],
    "Pop": [-2, -1, 2, 4, 5, 3, 0, -1, -1, 0, 1],
    "Jazz": [-2, 3, 2, 1, 2, -1, -1, 0, 2, 3, 4],
    "Electronic": [-4, 6, 4, 2, 0, -2, 1, 1, 4, 4, 5],
    "Classical": [-2, 3, 2, 1, 0, 0, 0, -1, -3, -3, -4],
    "Bass +": [-5, 7, 5, 3, 1, 0, 0, 0, 0, 0, 0],
    "Podcast": [-3, -5, -3, 1, 3, 4, 4, 2, 0, -2, -3],
}

ISO_BANDS = [31.5, 63, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]


def frequencies(layout):
    return ISO_BANDS if layout == "ISO" else BANDS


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
