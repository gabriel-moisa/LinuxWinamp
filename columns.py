"""Playlist fields and presentation, independent of playback and disk I/O."""

import re

COLUMNS = {
    "number": "#",
    "title": "Title",
    "artist": "Artist",
    "album": "Album",
    "length": "Time",
    "genre": "Genre",
    "date": "Date",
    "albumartist": "Album artist",
    "tracknumber": "Track number",
    "discnumber": "Disc number",
    "country": "Country",
    "fmt": "Format",
    "bitrate": "Bitrate",
}
FIELDS = tuple(COLUMNS)
DEFAULT_COLUMNS = FIELDS[:5]
COUNTRY_TAG = re.compile(r"^\[([a-zA-Z]{2})\](?:\s+|$)")
RADIO_FORMAT = re.compile(r" · (MP3|AAC\+?|OGG|FLAC|OPUS)(?: (\d{1,5}) kbps)?$", re.IGNORECASE)


def field_value(info, field):
    """Use the declared format of saved stations without contacting their servers."""
    if field == "country":
        match = COUNTRY_TAG.match(info["title"]) if info.get("fmt") == "RADIO" else None
        return match[1].upper() if match else ""
    if field in ("fmt", "bitrate") and info.get("fmt") == "RADIO":
        match = RADIO_FORMAT.search(info["title"])
        if match:
            return match[1].upper() if field == "fmt" else int(match[2] or 0)
    if field in ("length", "bitrate"):
        return info.get(field) or 0
    return (info.get(field) or "").strip()


def visible_fields(settings, lookup, rows, indices, radio):
    enabled = set(settings["columns"])
    if not settings["hide_empty_columns"]:
        return enabled
    shown = enabled & {"number", "title"}
    pending = enabled - shown
    if radio:
        pending.intersection_update(("country", "fmt", "bitrate"))
    # Check only indexed tags. The scanner refreshes the model as batches
    # arrive. Never open files or expand a station catalog just to lay it out.
    if pending:
        for i in indices:
            src = rows[i]
            info = lookup.data.get(src)
            if (
                info is None
                and src in lookup.stations
                and not pending.isdisjoint(("country", "fmt", "bitrate"))
            ):
                info = lookup.get(src)
            if not info:
                continue
            found = {key for key in pending if field_value(info, key)}
            shown.update(found)
            pending.difference_update(found)
            if not pending:
                break
    if not shown - {"number"}:
        shown.add("title")
    return shown
