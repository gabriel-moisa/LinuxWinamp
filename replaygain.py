"""Playback-only ReplayGain and R128 adjustment. No source tags are changed."""

import math
from dataclasses import dataclass

FIELDS = (
    "replaygain-track-gain",
    "replaygain-track-peak",
    "replaygain-album-gain",
    "replaygain-album-peak",
    "replaygain-reference-level",
    "r128-track-gain",
    "r128-album-gain",
)
OPTIONS = ("replaygain", "rg_preamp", "rg_untagged", "rg_strict", "rg_protect")


@dataclass(frozen=True, slots=True)
class Adjustment:
    source: str
    target: float
    applied: float


def usable(key, number):
    if key not in FIELDS or type(number) not in (int, float):
        return False
    if key.endswith("-peak"):
        return 0 < number <= 100
    if key.endswith("-level"):
        return 0 < number <= 120
    return -128 <= number <= 128


def asf_tags(tag):
    """Some ASF demuxers do not forward ReplayGain comments in the audio stream."""
    result = {}
    for key in tag:
        normalized = key.lower().removeprefix("wm/").replace("_", "-")
        if normalized == "replaygain-reference-loudness":
            normalized = "replaygain-reference-level"
        if normalized not in FIELDS:
            continue
        try:
            number = float(str(tag[key][0]).strip().lower().removesuffix("db").strip())
        except (ValueError, IndexError, TypeError):
            continue
        if normalized.startswith("r128-"):
            number /= 256
        if usable(normalized, number):
            result[normalized] = number
    return result


def choose_adjustment(tags, settings):
    mode = settings["replaygain"]
    if mode == "Off":
        return Adjustment("Off", 0.0, 0.0)
    preferred = mode.lower()
    other = "track" if preferred == "album" else "album"
    choices = (preferred,) if settings["rg_strict"] else (preferred, other)
    # R128 values from GStreamer are already in dB. Match the usual
    # ReplayGain reference by adding 5 dB to the R128 adjustment.
    peak = 1.0
    source = "Untagged"
    target = settings["rg_untagged"]
    for choice in choices:
        if f"r128-{choice}-gain" in tags:
            target = tags[f"r128-{choice}-gain"] + 5
        elif f"replaygain-{choice}-gain" in tags:
            target = (
                tags[f"replaygain-{choice}-gain"] + 89 - tags.get("replaygain-reference-level", 89)
            )
        else:
            continue
        source = choice.title()
        peak = tags.get(f"replaygain-{choice}-peak", 1.0)
        break
    target = max(-60, min(60, target + settings["rg_preamp"]))
    applied = min(target, -20 * math.log10(peak)) if settings["rg_protect"] else target
    return Adjustment(source, target, 0.0 if applied == 0 else applied)
