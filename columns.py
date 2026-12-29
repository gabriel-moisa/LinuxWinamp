"""Playlist fields and presentation, independent of playback and disk I/O."""

import re
import unicodedata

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
    "rating": "Rating",
    "plays": "Play count",
    "last_played": "Last played",
    "added": "Date added",
    "updated": "Last updated",
}
DATES = {"last_played", "added", "updated"}
STATISTICS = DATES | {"plays"}
FIELDS = tuple(COLUMNS)
DEFAULT_COLUMNS = FIELDS[:5]
COUNTRY_TAG = re.compile(r"^\[([a-zA-Z]{2})\](?:\s+|$)")
RADIO_FORMAT = re.compile(r" · (MP3|AAC\+?|OGG|FLAC|OPUS)(?: (\d{1,5}) kbps)?$", re.IGNORECASE)


ACCENTS = re.compile("[\u0300-\u036f]+")


def search_key(text):
    text = text.casefold()
    if text.isascii():
        return text
    return ACCENTS.sub("", unicodedata.normalize("NFD", text))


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
    if "rating" in pending:
        pending.remove("rating")
        ratings = settings["ratings"]
        if ratings and any(rows[i] in ratings for i in indices):
            shown.add("rating")
    wanted = pending & STATISTICS
    pending.difference_update(STATISTICS)
    if wanted and settings["statistics"]:
        for i in indices:
            entry = settings["statistics"].get(rows[i])
            if entry:
                found = wanted.intersection(entry)
                shown.update(found)
                wanted.difference_update(found)
                if not wanted:
                    break
    catalog = radio and lookup.large_radio_list(rows)
    if radio:
        # A saved stream has at least its generic RADIO format.
        shown.update(enabled & {"fmt"})
        pending.intersection_update(("country", "bitrate"))
    if catalog:
        pending.difference_update(lookup.empty_station_fields)
        if lookup.country_rows == rows and not lookup.countries:
            pending.discard("country")
    # Check only indexed tags. The scanner refreshes the model as batches
    # arrive. Never open files or expand a station catalog just to lay it out.
    if pending:
        station_fields = pending & {"fmt", "country", "bitrate"}
        for i in indices:
            src = rows[i]
            info = lookup.data.get(src)
            if info is None:
                # One local file can make a large radio queue a mixed list.
                # Station titles cannot fill missing artist, album or time.
                if not station_fields:
                    continue
                title = lookup.stations.get(src)
                if not title:
                    continue
                # Do not synthesize thousands of dictionaries just to see if
                # an optional field is available anywhere in a radio list.
                found = set()
                if "fmt" in pending:
                    found.add("fmt")
                if "country" in pending and COUNTRY_TAG.match(title):
                    found.add("country")
                if "bitrate" in pending:
                    match = RADIO_FORMAT.search(title)
                    if match and int(match[2] or 0):
                        found.add("bitrate")
            else:
                found = {key for key in pending if field_value(info, key)}
            if not found:
                continue
            shown.update(found)
            station_fields.difference_update(found)
            pending.difference_update(found)
            if not pending:
                break
        if catalog and len(indices) == len(rows):
            lookup.empty_station_fields.update(pending)
    if not shown - {"number"}:
        shown.add("title")
    return shown
