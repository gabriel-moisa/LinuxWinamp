"""Validated, local-only Smart Views. All values in a rule are literal data."""

import operator
import os
import re
from datetime import date

from columns import COLUMNS, DATES, field_value, search_key

MAX_GROUPS = 12
MAX_RULES = 12
MAX_NAME = 80
MAX_TEXT = 512
FIELDS = {key: title for key, title in COLUMNS.items() if key != "number"}
FIELDS.update(
    path="Path",
    year="Year",
    location="Location",
    codec="Codec",
    filesize="File size (bytes)",
    lossless="Lossless",
    composer="Composer",
    podcast="Podcast",
    podcasturl="Podcast feed",
    podcastid="Episode ID",
)
NUMBERS = {"rating", "plays", "length", "bitrate", "tracknumber", "discnumber", "year", "filesize"}
MEDIA = {"": "All media", "audio": "Audio", "video": "Video", "stream": "Streams"}
MODES = {"all": "Match all", "any": "Match any"}
TEXT_OPS = {
    "contains": "Contains",
    "eq": "Equals",
    "prefix": "Starts with",
    "suffix": "Ends with",
    "empty": "Is empty",
}
NUMBER_OPS = {"eq": "=", "gt": ">", "ge": "≥", "lt": "<", "le": "≤", "empty": "Is empty"}
DATE_OPS = {
    "within": "In the last (days)",
    "older": "Older than (days)",
    "eq": "On date",
    "lt": "Before date",
    "gt": "After date",
    "empty": "Is empty",
}
COMPARE = {
    "eq": operator.eq,
    "lt": operator.lt,
    "le": operator.le,
    "gt": operator.gt,
    "ge": operator.ge,
    "contains": operator.contains,
    "prefix": str.startswith,
    "suffix": str.endswith,
}
DURATION = re.compile(r"(?:[0-9]+:)?[0-9]+:[0-5][0-9]")
DIGITS = re.compile(r"[0-9]{1,10}")


def operations(field):
    if field == "lossless":
        return {"yes": "Yes", "no": "No", "empty": "Is empty"}
    if field in DATES:
        return DATE_OPS
    if field in NUMBERS:
        return NUMBER_OPS
    return TEXT_OPS


def rule(field="rating", op="ge", value="4", negate=False):
    return {"field": field, "op": op, "value": value, "negate": negate}


def group(*rules, mode="all", negate=False):
    return {"mode": mode, "negate": negate, "rules": list(rules)}


def view(*groups, mode="all", media="", sort="", descending=False):
    return {
        "mode": mode,
        "media": media,
        "groups": list(groups),
        "sort": sort,
        "descending": descending,
    }


PRESETS = {
    "Unrated": view(group(rule("rating", "eq", "0"))),
    "Most played": view(group(rule("plays", "gt", "0")), sort="plays", descending=True),
    "Recently added": view(group(rule("added", "within", "30")), sort="added", descending=True),
    "Never played": view(group(rule("plays", "eq", "0"))),
    "Recently played": view(
        group(rule("last_played", "within", "30")), sort="last_played", descending=True
    ),
    "Liked but overlooked": view(
        group(rule()),
        group(rule("plays", "eq", "0"), rule("last_played", "older", "30"), mode="any"),
        media="audio",
        sort="last_played",
    ),
}


def valid_text(value, limit):
    if not isinstance(value, str) or not 1 <= len(value) <= limit or not value.strip():
        return False
    return value.isprintable() and value == value.strip()


def argument(field, op, text):
    """Parse once when accepting a rule or compiling it for a refresh."""
    if not isinstance(field, str) or field not in FIELDS:
        raise ValueError("Field")
    if not isinstance(op, str) or op not in operations(field):
        raise ValueError("Operator")
    if op in ("yes", "no", "empty") and text == "":
        return None
    if not valid_text(text, MAX_TEXT) or op in ("yes", "no", "empty"):
        raise ValueError("Value")
    if field in DATES and op not in ("within", "older"):
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
            raise ValueError("Date")
        return date.fromisoformat(text)
    if field not in NUMBERS and field not in DATES:
        return search_key(text)
    if field == "length" and DURATION.fullmatch(text):
        parts = text.split(":")
        if len(parts[0]) > 7 or (len(parts) == 3 and not re.fullmatch("[0-5][0-9]", parts[1])):
            raise ValueError("Duration")
        return sum(int(p) * 60**i for i, p in enumerate(reversed(parts)))
    if field == "filesize":
        size = re.fullmatch(r"([0-9]{1,18}) *(B|KiB|MiB|GiB|KB|MB|GB)?", text, re.IGNORECASE)
        if not size:
            raise ValueError("File size")
        unit = (size[2] or "B").lower()
        return int(size[1]) * (1024 if "i" in unit else 1000) ** "bkmg".index(unit[0])
    if not DIGITS.fullmatch(text):
        raise ValueError("Number")
    value = int(text)
    if field == "rating" and value > 5:
        raise ValueError("Rating")
    if field in DATES and not 1 <= value <= 365000:
        raise ValueError("Days")
    return value


def valid_view(item):
    """Reject the entire view if any part is invalid. Dropping a rule could widen removals."""
    if not isinstance(item, dict) or item.keys() != {
        "mode",
        "media",
        "groups",
        "sort",
        "descending",
    }:
        return False
    groups = item["groups"]
    if (
        item["mode"] not in tuple(MODES)
        or item["media"] not in tuple(MEDIA)
        or item["sort"] not in ("", *FIELDS)
        or type(item["descending"]) is not bool
        or not isinstance(groups, list)
        or not 1 <= len(groups) <= MAX_GROUPS
    ):
        return False
    for part in groups:
        if not isinstance(part, dict) or part.keys() != {"mode", "negate", "rules"}:
            return False
        rules = part["rules"]
        if (
            part["mode"] not in tuple(MODES)
            or type(part["negate"]) is not bool
            or not isinstance(rules, list)
            or not 1 <= len(rules) <= MAX_RULES
        ):
            return False
        for row in rules:
            if not isinstance(row, dict) or row.keys() != {"field", "op", "value", "negate"}:
                return False
            if type(row["negate"]) is not bool:
                return False
            try:
                argument(row["field"], row["op"], row["value"])
            except ValueError:
                return False
    return True


def saved_views(raw):
    views, names = {}, set()
    for name, spec in raw.items():
        if valid_text(name, MAX_NAME) and name.casefold() not in names and valid_view(spec):
            names.add(name.casefold())
            views[name] = spec
    return views


def value_reader(field, lookup, settings):
    if field == "rating":
        ratings = settings["ratings"]
        return lambda src: ratings.get(src, 0)
    if field == "plays" or field in DATES:
        stats = settings["statistics"]
        return lambda src: stats.get(src, {}).get(field, 0)
    if field == "path":
        return search_key
    if field == "location":
        return lambda src: search_key(os.path.dirname(src))
    if field == "filesize":
        return lambda src: (lookup.get(src) or {}).get("filesize", 0)
    if field == "lossless":
        # 0 = unknown, 1 = lossy and 2 = lossless. Keep unknown separate.
        return lambda src: {None: 0, False: 1, True: 2}[(lookup.get(src) or {}).get("lossless")]
    if field in ("year", "tracknumber", "discnumber"):
        tag = "date" if field == "year" else field
        numeric = re.compile(
            r"([0-9]{4})(?![0-9])" if field == "year" else r"([0-9]{1,9})(?![0-9])"
        )

        def number(src):
            match = numeric.match(field_value(lookup.get(src) or {}, tag))
            return int(match[1]) if match else 0

        return number
    if field in NUMBERS:
        return lambda src: int(field_value(lookup.get(src) or {}, field))
    return lambda src: search_key(field_value(lookup.get(src) or {}, field))


def local_day(stamp):
    try:
        return date.fromtimestamp(stamp)
    except (OSError, OverflowError, ValueError):
        return None


def predicate(row, lookup, settings, now):
    field = row["field"]
    op = row["op"]
    value = argument(field, op, row["value"])
    read = value_reader(field, lookup, settings)
    if op == "empty":
        return lambda src: not read(src)
    if field == "lossless":
        expected = 2 if op == "yes" else 1
        return lambda src: read(src) == expected
    if op in ("within", "older"):
        threshold = now - value * 86400
        if op == "within":
            return lambda src: 0 < (stamp := read(src)) <= now and stamp >= threshold
        return lambda src: 0 < read(src) < threshold
    compare = COMPARE[op]
    if field in DATES:
        return lambda src: bool(
            (stamp := read(src)) and (day := local_day(stamp)) and compare(day, value)
        )
    if field in NUMBERS and field not in ("rating", "plays"):
        # A missing track number or unknown duration has no numeric ordering.
        return lambda src: bool((number := read(src)) and compare(number, value))
    return lambda src: compare(read(src), value)


def combine(mode, tests):
    if len(tests) == 1:
        return tests[0]
    check = all if mode == "all" else any
    return lambda src: check(test(src) for test in tests)


def negate(test):
    return lambda src: not test(src)


def evaluate(spec, rows, indices, lookup, settings, now, order=None):
    """Run on media-filtered rows. Return library indices without changing library order."""
    groups = []
    for part in spec["groups"]:
        tests = []
        for row in part["rules"]:
            test = predicate(row, lookup, settings, now)
            tests.append(negate(test) if row["negate"] else test)
        test = combine(part["mode"], tests)
        groups.append(negate(test) if part["negate"] else test)
    include = combine(spec["mode"], groups)
    matches = [i for i in indices if include(rows[i])]
    field, reverse = order or (spec["sort"], spec["descending"])
    if field:
        key = value_reader(field, lookup, settings)
        matches.sort(key=lambda i: key(rows[i]), reverse=reverse)
    return matches
