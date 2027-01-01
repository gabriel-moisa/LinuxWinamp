"""Validated local settings, atomic snapshots and recovery of saved collections."""

import json
import os
import re
import shutil
import tempfile
import zlib
from contextlib import ExitStack, suppress
from copy import deepcopy
from functools import partial
from itertools import islice
from pathlib import Path
from uuid import uuid4

from PyQt6.QtCore import QObject, QThread, QThreadPool, pyqtSignal

import launcher
import podcasts
import sound_tools
import profiles
import themes
from columns import COLUMNS, DEFAULT_COLUMNS
from equalizer import PRESETS, import_presets, valid_gains
from languages import LANGS
from modern_effects import EFFECTS
from panel_layout import PANELS, encode, tree
from playback_order import saved_requests
from playlists import LISTS, ext, music_input, read_playlist, web, write_playlist_copy
from skin import MODERN, MODERN_WIDTH, VIS_HEIGHT
from smart import saved_views

CATALOG_MIN = 4096


def config_path():
    return profiles.directory("XDG_CONFIG_HOME") / "state.json"


def add_named_list(playlists, name, rows):
    used = {key.casefold(): key for key in playlists}
    candidate = name
    number = 1
    while candidate.casefold() in used:
        existing = used[candidate.casefold()]
        if playlists[existing] == rows:
            return existing
        number += 1
        candidate = f"{name} ({number})"
    playlists[candidate] = rows
    return candidate


def stage_playlists(files):
    """Deliver a private copy without opening streams or writing the running player's state."""
    incoming = {"playlists": {}, "station_names": {}}
    for src in files:
        path = music_input(src).absolute()
        name = path.stem.strip()
        if not name or ext(path) not in LISTS:
            raise ValueError(f"Unsupported playlist: {path.name}")
        entries = read_playlist(path, station_names=incoming["station_names"])
        rows = []
        # A long run of in-memory station rows has no blocking I/O. Hand
        # Python back to the player between batches, even during playback.
        while batch := list(islice(entries, 256)):
            rows.extend(batch)
            if len(batch) == 256:
                QThread.usleep(0)
        if not rows:
            raise ValueError(f"Empty playlist: {path.name}")
        add_named_list(incoming["playlists"], name, rows)
    if not incoming["playlists"]:
        raise ValueError("Usage: linxamp --import-playlist FILE ...")
    return stage_incoming(incoming)


def stage_incoming(incoming):
    parent = config_path().parent
    parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent, prefix=".importing-") as directory:
        tmp = Path(directory) / "lists"
        StateStore.write_json(tmp, incoming)
        target = parent / f"import-{uuid4().hex}.json"
        tmp.replace(target)
    return target, incoming


class PlaylistImport(QThread):
    """Parse and stage an entire selection without touching the playing queue."""

    def __init__(self, paths):
        super().__init__()
        self.paths = paths
        self.result = None
        self.error = ""

    def run(self):
        try:
            self.result = stage_playlists(self.paths)
        except (OSError, ValueError, OverflowError) as err:
            self.error = str(err)


def layout_defaults():
    return {
        "skin_scale": 0,
        "skin_size_version": 1,
        "skin_module_scales": {},
        "skin_keep_size": False,
        "skin_easy_move": False,
        "skin_dim_titles": False,
        "skin_show_shortcuts": True,
        "skin_show_tips": True,
        "skin_track_number": True,
        "skin_press_menus": False,
        "skin_snap_distance": 18,
        "skin_smooth": True,
        "skin_panels": ["eq", "playlist"],
        "skin_floating": [],
        "skin_shaded": [],
        "skin_wide": False,
        "modern_visual": False,
        "modern_lcd": "sync",
        "modern_beat": True,
        "modern_peaks": True,
        "modern_thin": False,
        "modern_analyzer_falloff": 3,
        "modern_peak_falloff": 2,
        "modern_vu_falloff": 2,
        "modern_scope_style": "lines",
        "modern_vu_peaks": True,
        "modern_vu_smooth": True,
        "modern_width": MODERN_WIDTH,
        "modern_library_height": 400,
        "modern_vis_height": VIS_HEIGHT,
        "skin_aligned": False,
        "skin_rows": 0,
        "skin_layout": "",
        "skin_sizes": {},
        "skin_free_sizes": {},
        "skin_positions": {},
    }


def defaults(*, fresh=True):
    # Staging playlists for another instance needs neither playback nor GStreamer.
    from media import DEMO

    return {
        "lang": "en",
        "theme": "System",
        "color_theme": "Good Ol' Winamp" if fresh else "",
        "custom_themes": {},
        "transparency": 20,
        "columns": list(DEFAULT_COLUMNS),
        "hide_empty_columns": True,
        "window_size": [],
        "skin": MODERN if fresh else "",
        "skin_folder": "",
        "skin_copies": {},
        **layout_defaults(),
        "layouts": {},
        "eq_auto": False,
        "track_eq": {},
        "maximized": False,
        "tray": True,
        "always_on_top": False,
        "volume": 55,
        "audio_output": "",
        "output_buffer": 0,
        "mono": False,
        "video_auto": True,
        "av_ms": 0,
        "brightness": 0,
        "contrast": 100,
        "saturation": 100,
        "zoom": 100,
        "crop": 0,
        "rotation": 0,
        "software_video": False,
        "video_keep": False,
        "video_stop": False,
        "video_awake": True,
        "gapless": False,
        "dsp": sound_tools.validated({}),
        "positions": {},
        "global_keys": False,
        "media_keys": False,
        "bindings": {},
        "history_days": 0,
        "radio_history": [],
        "history_dates": {},
        "remember_searches": False,
        "view_searches": {},
        "title_pattern": "",
        "podcasts": podcasts.validate({}),
        "portable": {},
        "conversion_profiles": {},
        "balance": 0,
        "mute": False,
        "enabled": True,
        "eq": [0] * 11,
        "eq_choice": "",
        "eq_layout": "Classic",
        "replaygain": "Off",
        "rg_preamp": 0.0,
        "rg_untagged": -6.0,
        "rg_protect": True,
        "rg_strict": False,
        "presets": {},
        "shuffle": False,
        "repeat": "None",
        "fade": 0,
        "remaining_time": False,
        "enqueue": False,
        "association_prompt_seen": False,
        "update_checks": False,
        "update_prompt_seen": False,
        "request_q": False,
        "request_middle": False,
        "request_keep": False,
        "request_lists": {},
        "request_favorites": [],
        "startup_requests": "",
        "entry_titles": {},
        "reconnect": True,
        "waveform": False,
        "modern_effect": "Spectrum",
        "modern_milk": "",
        "modern_avs": "",
        "modern_recent": [],
        "queue": [DEMO],
        "library": [DEMO],
        "playlists": {},
        "playlist": "",
        "history": [],
        "station_names": {},
        "favorites": [],
        "ratings": {},
        "statistics": {},
        "smart_views": {},
        "watched_folders": {},
        "watch_startup": False,
        "watch_minutes": 0,
        "remember_files": True,
        "remember_streams": True,
        "count_seconds": 30,
        "count_percent": 50,
        "index": 0,
    }


def valid_text(value):
    if not isinstance(value, str) or not value or "\x00" in value:
        return False
    try:
        value.encode("utf-8")
    except UnicodeError:
        return False
    return True


def collections(state):
    return (
        state["queue"],
        state["library"],
        state["favorites"],
        state["history"],
        *state["playlists"].values(),
    )


def saved_sources(state):
    for rows in collections(state):
        yield from rows
    for entries in state.get("request_lists", {}).values():
        for src, _, _ in entries:
            yield src


def saved_stations(state):
    names = state["station_names"]
    if not names:
        return {}
    kept = {}
    for src in saved_sources(state):
        if src in kept:
            continue
        name = names.get(src)
        if name and web(src) and valid_text(name) and len(name) <= 512:
            kept[src] = name
            if len(kept) == len(names):
                break
    return kept


def valid_layout(raw):
    state = layout_defaults()
    for key, value in state.items():
        if type(raw.get(key)) is type(value):
            state[key] = raw[key]
    state["skin_positions"] = {
        key: point
        for key, point in state["skin_positions"].items()
        if key in PANELS
        and isinstance(point, list)
        and len(point) == 2
        and all(type(n) is int and abs(n) <= 1000000 for n in point)
    }
    if not MODERN_WIDTH <= state["modern_width"] <= 4096:
        state["modern_width"] = MODERN_WIDTH
    if state["modern_library_height"] not in (349, 400):
        state["modern_library_height"] = 400
    if state["modern_lcd"] not in ("sync", "vu", "off"):
        state["modern_lcd"] = "sync"
    if state["modern_scope_style"] not in ("dots", "lines", "solid"):
        state["modern_scope_style"] = "lines"
    for key in ("modern_analyzer_falloff", "modern_peak_falloff", "modern_vu_falloff"):
        if not 0 <= state[key] <= 4:
            state[key] = 3 if key == "modern_analyzer_falloff" else 2
    if not 120 <= state["modern_vis_height"] <= 2160:
        state["modern_vis_height"] = VIS_HEIGHT
    if not 100 <= state["skin_scale"] <= 400:
        state["skin_scale"] = 0
    state["skin_module_scales"] = {
        key: percent
        for key, percent in state["skin_module_scales"].items()
        if key in PANELS and key != "main" and type(percent) is int and 100 <= percent <= 400
    }
    if not 0 <= state["skin_snap_distance"] <= 64:
        state["skin_snap_distance"] = 18
    if state["skin_layout"]:
        state["skin_layout"] = encode(tree(state["skin_layout"], state["skin_wide"]))
    for field in ("skin_sizes", "skin_free_sizes"):
        free = field == "skin_free_sizes"
        # Empty means the module had a natural size before it matched a neighbour.
        state[field] = {
            key: size
            for key, size in state[field].items()
            if key in PANELS
            and not (free and key == "main")
            and isinstance(size, list)
            and (len(size) == 2 or (free and not size))
            and all(type(n) is int and 40 <= n <= 16384 for n in size)
        }
    if raw.get("skin_size_version") != 1 and state["skin_layout"]:
        # Old releases stored a tall neighbour's height as the EQ's own
        # size. Recover only exact edge matches above the 400% zoom limit,
        # without touching ordinary resizes or a subsequent explicit size.
        sizes = state["skin_sizes"]
        for key, base in (("eq", 116), ("thinger", 60)):
            if key not in sizes or key in state["skin_module_scales"]:
                continue
            width, height = sizes[key]
            if width <= 4 * 275 or height != round(width * base / 275):
                continue
            if any(
                other in sizes and (sizes[other][0] == width or sizes[other][1] == height)
                for other in ("playlist", "library")
            ):
                original = state["skin_free_sizes"].pop(key, None)
                if original:
                    sizes[key] = original
                else:
                    del sizes[key]
    state["skin_size_version"] = 1
    state["skin_rows"] = max(0, min(64, state["skin_rows"]))
    for key in ("skin_panels", "skin_floating", "skin_shaded"):
        allowed = ("eq", "playlist", "library", "thinger")
        if key == "skin_shaded":
            allowed += ("main",)
        state[key] = [name for name in allowed if name in state[key]]
    return state


def saved_folders(roots):
    """Validate identities without touching disks that may be disconnected."""
    valid, tokens = {}, set()
    for path, identity in roots.items():
        if (
            valid_text(path)
            and path.startswith("/")
            and not path.startswith("//")
            and os.path.normpath(path) == path
            and isinstance(identity, dict)
            and identity.keys() == {"dev", "ino", "token"}
            and all(type(identity[k]) is int and identity[k] >= 0 for k in ("dev", "ino"))
            and valid_text(identity["token"])
            and re.fullmatch("[0-9a-f]{32}", identity["token"])
            and identity["token"] not in tokens
        ):
            valid[path] = identity
            tokens.add(identity["token"])
    return valid


def saved_presets(raw):
    """Keep user curves even when a new release introduces the same preset name."""
    reserved = {name.casefold() for name in PRESETS}
    saved, collisions = {}, []
    for name, gains in raw.items():
        if not valid_text(name) or not name.strip() or not valid_gains(gains):
            continue
        if name.casefold() in reserved:
            collisions.append((name, gains))
        else:
            saved[name] = gains
    # Reserve existing suffixes before assigning any new ones, in either file order.
    if collisions:
        import_presets(saved, collisions, "Custom")
    return saved


def saved_encoders(profiles):
    """Keep only validated encoder values and patterns. Never save a destination."""
    if not profiles:
        return {}
    from batch_conversion import validate_pattern, validate_profile

    valid = {}
    for name, value in profiles.items():
        if not (
            valid_text(name) and name.strip() == name and len(name) <= 80 and name.isprintable()
        ):
            continue
        if not isinstance(value, dict) or not isinstance(value.get("encoder"), dict):
            continue
        try:
            encoder = validate_profile(value["encoder"])
            pattern = validate_pattern(value.get("pattern"))
        except (ValueError, TypeError):
            continue
        valid[name] = {"encoder": encoder, "pattern": pattern}
    return valid


def validate(raw):
    # Older profiles can predate skins or color themes entirely.
    state = defaults(fresh=False)
    if not isinstance(raw, dict) or not raw.keys() & state.keys():
        raise ValueError("Unrecognized settings")
    for key, default in state.items():
        value = raw.get(key)
        if type(value) is type(default):
            state[key] = value
    for key, choices, fallback in (
        ("lang", LANGS, "en"),
        ("theme", ("System", "Light", "Dark"), "System"),
        ("eq_layout", ("Classic", "ISO"), "Classic"),
        ("replaygain", ("Off", "Track", "Album"), "Off"),
        ("repeat", ("None", "Track", "Playlist"), "None"),
        ("modern_effect", ("Spectrum", *EFFECTS, "Aurora", "MilkDrop", "AVS"), "Spectrum"),
    ):
        if state[key] not in choices:
            state[key] = fallback
    for key, low, high in (
        ("transparency", 0, 70),
        ("volume", 0, 100),
        ("av_ms", -5000, 5000),
        ("brightness", -100, 100),
        ("contrast", 0, 200),
        ("saturation", 0, 200),
        ("zoom", 100, 400),
        ("crop", 0, 40),
        ("rotation", 0, 270),
        ("balance", -100, 100),
        ("fade", 0, 12),
        ("count_seconds", 1, 3600),
        ("count_percent", 0, 100),
        ("watch_minutes", 0, 1440),
    ):
        state[key] = min(high, max(low, state[key]))
    for key, fallback in (("rg_preamp", 0.0), ("rg_untagged", -6.0)):
        value = raw.get(key)
        state[key] = (
            float(value) if type(value) in (float, int) and -12 <= value <= 12 else fallback
        )
    columns = [field for field in COLUMNS if field in state["columns"]]
    state["columns"] = columns if set(columns) - {"number"} else list(DEFAULT_COLUMNS)
    state["conversion_profiles"] = saved_encoders(state["conversion_profiles"])
    state["rotation"] = state["rotation"] // 90 * 90
    if state["output_buffer"] not in (0, 50, 100, 200, 500):
        state["output_buffer"] = 0
    output = state["audio_output"]
    if (
        not valid_text(output)
        or len(output) > 255
        or not output.isprintable()
        or not output.strip()
    ):
        state["audio_output"] = ""
    if not valid_text(state["skin"]):
        state["skin"] = ""
    for key in ("modern_milk", "modern_avs"):
        if not valid_text(state[key]) or len(state[key]) > 4096:
            state[key] = ""
    state["modern_recent"] = list(
        dict.fromkeys(
            name
            for name in state["modern_recent"]
            if valid_text(name)
            and len(name) <= 4096
            and Path(name).is_absolute()
            and Path(name).suffix.lower() in (".milk", ".avs")
        )
    )[:12]
    folder = state["skin_folder"]
    if not valid_text(folder) or not Path(folder).is_absolute():
        state["skin_folder"] = ""
    # Only import records can grant management of a local archive. Opening
    # a file directly or finding it in the chosen folder never creates one.
    state["skin_copies"] = {
        path: record
        for path, record in state["skin_copies"].items()
        if valid_text(path)
        and Path(path).is_absolute()
        and Path(path).suffix.lower() in (".wsz", ".wal")
        and isinstance(record, list)
        and len(record) == 6
        and all(type(value) is int for value in record[:5])
        and valid_text(record[5])
        and Path(record[5]).name == record[5]
        and Path(record[5]).suffix.lower() in (".wsz", ".wal")
    }
    profiles.remap_skins(state)
    state["custom_themes"] = {
        name: colors
        for name, colors in state["custom_themes"].items()
        if valid_text(name)
        and name.strip()
        and len(name) <= 64
        and name not in themes.BUILTIN
        and themes.valid_colors(colors)
    }
    if state["color_theme"] not in themes.available(state):
        state["color_theme"] = ""
    state.update(valid_layout(raw))
    state["layouts"] = {
        name: valid_layout(layout)
        for name, layout in state["layouts"].items()
        if valid_text(name)
        and name.strip()
        and isinstance(layout, dict)
        and "skin_panels" in layout
    }
    state["track_eq"] = {
        src: gains
        for src, gains in state["track_eq"].items()
        if valid_text(src) and valid_gains(gains)
    }
    size = state["window_size"]
    if len(size) != 2 or not all(type(v) is int and 0 < v <= 65535 for v in size):
        state["window_size"] = []
    if not valid_gains(state["eq"]):
        state["eq"] = [0] * 11
    state["presets"] = saved_presets(state["presets"])
    choice = state["eq_choice"]
    if PRESETS.get(choice, state["presets"].get(choice)) != state["eq"]:
        state["eq_choice"] = ""
    # Keep duplicate queue positions and named playlist entries. The other
    # collections contain each source at most once.
    state["queue"] = list(filter(valid_text, state["queue"]))
    state["index"] = max(0, min(state["index"], len(state["queue"]) - 1))
    for key in ("library", "history", "favorites"):
        state[key] = list(dict.fromkeys(filter(valid_text, state[key])))
    del state["history"][500:]
    state["ratings"] = {
        src: stars
        for src, stars in state["ratings"].items()
        if valid_text(src) and type(stars) is int and 1 <= stars <= 5
    }
    statistics = {}
    for src, entry in state["statistics"].items():
        if not valid_text(src) or not isinstance(entry, dict):
            continue
        # Zero is reserved for an unknown date. Leave room for local time
        # zone offsets at both ends of the supported timestamp range.
        values = {
            key: value
            for key, value in entry.items()
            if key in ("plays", "last_played", "added", "updated")
            and type(value) is int
            and 0 < value < 253370764800
        }
        if values:
            statistics[src] = values
    state["statistics"] = statistics
    state["smart_views"] = saved_views(state["smart_views"])
    state["watched_folders"] = saved_folders(state["watched_folders"])
    state["playlists"] = {
        name: list(filter(valid_text, rows))
        for name, rows in state["playlists"].items()
        if valid_text(name) and name.strip() and isinstance(rows, list)
    }
    if state["playlist"] not in state["playlists"]:
        state["playlist"] = next(iter(state["playlists"]), "")
    # Saved requests may refer to a playlist the user will load later.
    lists = {}
    for name, entries in state["request_lists"].items():
        if not (valid_text(name) and name.strip() and name.isprintable()):
            continue
        if saved := saved_requests(entries):
            lists[name] = saved
    state["request_lists"] = lists
    state["request_favorites"] = list(
        dict.fromkeys(
            name for name in state["request_favorites"] if isinstance(name, str) and name in lists
        )
    )
    if state["startup_requests"] not in lists:
        state["startup_requests"] = ""
    # Sparse overrides belong to occurrences, never to the media metadata.
    titles = {}
    for name, entries in state["entry_titles"].items():
        rows = state["queue"] if name == "" else state["playlists"].get(name)
        if not rows or not isinstance(entries, dict):
            continue
        for key, entry in entries.items():
            if (
                isinstance(key, str)
                and len(key) <= 10
                and key.isdecimal()
                and str(int(key)) == key
                and int(key) < len(rows)
                and isinstance(entry, list)
                and len(entry) == 2
                and entry[0] == rows[int(key)]
                and valid_text(entry[1])
                and entry[1].strip()
                and len(entry[1].splitlines()) == 1
            ):
                titles.setdefault(name, {})[key] = [entry[0], entry[1].strip()]
    state["entry_titles"] = titles
    import portable
    from global_keys import valid_bindings
    from library_meta import normalize_settings

    state["bindings"] = valid_bindings(state["bindings"])
    state["dsp"] = sound_tools.validated(state["dsp"])
    state["radio_history"] = [
        s for s in state["radio_history"][:200] if isinstance(s, str) and len(s) <= 512
    ]
    state["positions"] = {
        key: value
        for key, value in list(state["positions"].items())[-1000:]
        if isinstance(key, str) and type(value) in (float, int) and 0 < value < 864000
    }
    state["podcasts"] = podcasts.validate(state["podcasts"])
    state["portable"] = portable.validate(state["portable"])

    normalize_settings(state)
    state["station_names"] = saved_stations(state)
    return state


def snapshot(state):
    """Own mutable lists while sharing the immutable paths and numeric values."""
    result = state.copy()
    for key, value in state.items():
        if key in ("smart_views", "entry_titles", "podcasts", "portable", "dsp", "positions"):
            result[key] = deepcopy(value)
        elif key == "request_lists":
            result[key] = {name: [entry.copy() for entry in rows] for name, rows in value.items()}
        elif isinstance(value, list) or key in (
            "station_names",
            "ratings",
            "skin_module_scales",
            "history_dates",
            "view_searches",
            "bindings",
        ):
            result[key] = value.copy()
        elif isinstance(value, dict):
            result[key] = {name: rows.copy() for name, rows in value.items()}
    return result


class StateStore:
    def __init__(self, path):
        self.path = path
        self.backup = path.with_suffix(".json.bak")
        self.fresh = False
        self.damaged = False
        self.recovered = False
        self.catalog = None
        self.catalog_path = None
        self.extra_names = set()

    def catalog_file(self, raw):
        if not isinstance(raw, dict) or "catalog" not in raw:
            return None
        token = raw["catalog"]
        if not isinstance(token, str) or not re.fullmatch("[0-9a-f]{32}", token):
            raise ValueError("Invalid catalog reference")
        return self.path.with_name(f"catalog-{token}.json")

    def remember_catalog(self, path, catalog, checksum):
        self.catalog_path = path
        self.catalog = catalog
        self.checksum = checksum
        # A change in recent plays only matters for names that are not
        # already retained by the large collections.
        self.extra_names = set(catalog["station_names"])
        for rows in (
            catalog.get("queue", ()),
            catalog.get("library", ()),
            *catalog["playlists"].values(),
        ):
            if not self.extra_names:
                break
            self.extra_names.difference_update(rows)

    def unpack(self, raw, *, backup=False):
        path = self.catalog_file(raw)
        if path is None:
            return validate(raw)
        candidates = [path]
        if backup:
            candidates.append(path.with_suffix(".json.bak"))
        for source in candidates:
            try:
                data = source.read_bytes()
                checksum = zlib.crc32(data)
                if raw.get("catalog_crc32", checksum) != checksum:
                    continue
                catalog = json.loads(data)
                del data
                break
            except (OSError, ValueError, RecursionError):
                continue
        else:
            raise ValueError("Missing or damaged catalog")
        if (
            not isinstance(catalog, dict)
            or not isinstance(catalog.get("station_names"), dict)
            or not isinstance(catalog.get("playlists"), dict)
            or not isinstance(raw.get("playlists"), dict)
            or any(not isinstance(rows, list) for rows in catalog["playlists"].values())
            or any(not isinstance(catalog.get(key, []), list) for key in ("queue", "library"))
        ):
            raise ValueError("Unreadable catalog")
        # Share URL strings when the queue, library and playlists overlap.
        urls = {src: src for src in catalog["station_names"]}
        for rows in (
            catalog.get("queue", []),
            catalog.get("library", []),
            *catalog["playlists"].values(),
        ):
            if not all(isinstance(src, str) for src in rows):
                raise ValueError("Invalid catalog row")
            rows[:] = [urls.get(src, src) for src in rows]
        for key in ("library", "queue"):
            if key in catalog:
                raw[key] = catalog[key]
        for name, rows in catalog["playlists"].items():
            raw["playlists"][name] = rows
        raw["station_names"] = catalog["station_names"]
        state = validate(raw)
        if source == path:
            self.remember_catalog(path, catalog, checksum)
        return state

    def load(self):
        self.damaged = self.recovered = False
        self.fresh = True
        self.catalog = self.catalog_path = None
        self.extra_names = set()
        for path in (self.path, self.backup):
            try:
                state = self.unpack(json.loads(path.read_bytes()), backup=path == self.backup)
            except FileNotFoundError:
                continue
            except (OSError, ValueError, RecursionError):
                self.fresh = False
                if path == self.path:
                    self.damaged = True
                continue
            self.fresh = False
            self.recovered = path == self.backup
            return state
        return defaults(fresh=self.fresh)

    def pack(self, state, directory):
        # A volume change must not rewrite a multi-megabyte station directory.
        # The two session snapshots may safely share an immutable catalog.
        if len(state.get("station_names", {})) < CATALOG_MIN:
            if state.get("station_names"):
                state = {**state, "station_names": saved_stations(state)}
            return state, None
        original = state
        state = {**state, "playlists": state["playlists"].copy(), "station_names": {}}
        catalog = {"playlists": {}, "station_names": original["station_names"]}
        for key in ("queue", "library"):
            if len(state[key]) >= CATALOG_MIN:
                catalog[key] = state[key]
                state[key] = []
        for name, rows in state["playlists"].items():
            if len(rows) >= CATALOG_MIN:
                catalog["playlists"][name] = rows
                state["playlists"][name] = []
        changed = self.catalog != catalog
        if changed or (self.extra_names and not self.extra_names.issubset(saved_sources(state))):
            names = saved_stations(original)
            if len(names) < CATALOG_MIN:
                return {**original, "station_names": names}, None
            catalog["station_names"] = names
            changed = self.catalog != catalog
        prepared = None
        if changed or not self.catalog_path.is_file():
            token = uuid4().hex
            path = self.catalog_file({"catalog": token})
            tmp = Path(directory) / "catalog"
            self.write_json(tmp, catalog)
            checksum = zlib.crc32(tmp.read_bytes())
            prepared = path, snapshot(catalog), checksum
        else:
            path, checksum = self.catalog_path, self.checksum
        state["catalog"] = path.stem.removeprefix("catalog-")
        state["catalog_crc32"] = checksum
        return state, prepared

    @staticmethod
    def remove_catalog(path):
        for file in (path, path.with_suffix(".json.bak")):
            with suppress(OSError):
                file.unlink(missing_ok=True)

    def protect_catalog(self, state, directory):
        # When both snapshots depend on one file, give the backup a separate
        # inode. Subsequent volume and history writes reuse this copy.
        path = self.catalog_file(state)
        if path is None:
            return
        mirror = path.with_suffix(".json.bak")
        if mirror.is_file():
            return
        if path != self.catalog_path and self.path.is_file():
            return
        copy = Path(directory) / "mirror"
        with path.open("rb") as source, copy.open("wb") as target:
            os.fchmod(target.fileno(), 0o600)
            shutil.copyfileobj(source, target)
            target.flush()
            os.fsync(target.fileno())
        copy.replace(mirror)

    @staticmethod
    def write_json(path, state):
        with path.open("w", encoding="utf-8") as file:
            os.fchmod(file.fileno(), 0o600)
            # The incremental encoder yields the GIL between chunks.
            json.dump(state, file, ensure_ascii=False, allow_nan=False)
            file.flush()
            os.fsync(file.fileno())

    def write(self, state):
        parent = self.path.parent
        parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (
            tempfile.TemporaryDirectory(dir=parent, prefix=".saving-") as directory,
            ExitStack() as rollback,
        ):
            tmp = Path(directory) / "snapshot"
            state, prepared = self.pack(state, directory)
            self.write_json(tmp, state)
            if prepared:
                # Until a snapshot refers to the new catalog, a failed save
                # must neither strand a large file nor advance the cache.
                path = prepared[0]
                (Path(directory) / "catalog").replace(path)
                rollback.callback(self.remove_catalog, path)
            self.protect_catalog(state, directory)
            retired = None
            if self.damaged and self.path.is_file():
                with tempfile.NamedTemporaryFile(
                    dir=parent, prefix="state-damaged-", suffix=".json", delete=False
                ) as copy:
                    with self.path.open("rb") as source:
                        shutil.copyfileobj(source, copy)
                    copy.flush()
                    os.fsync(copy.fileno())
            if not self.damaged and self.path.is_file():
                with suppress(OSError, ValueError, RecursionError):
                    if self.backup.stat().st_size < 1024 * 1024:
                        retired = self.catalog_file(json.loads(self.backup.read_bytes()))
                # Once the new snapshot replaces the current file, this link
                # keeps the previous inode as the last known good version.
                previous = Path(directory) / "previous"
                try:
                    os.link(self.path, previous)
                except OSError:
                    shutil.copyfile(self.path, previous)
                    previous.chmod(0o600)
                previous.replace(self.backup)
            elif not self.backup.is_file():
                previous = Path(directory) / "initial"
                shutil.copyfile(tmp, previous)
                previous.chmod(0o600)
                previous.replace(self.backup)
                rollback.pop_all()
            tmp.replace(self.path)
            rollback.pop_all()
            if prepared:
                self.remember_catalog(*prepared)
            self.damaged = False
            fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
            if retired and retired != self.catalog_file(state):
                with suppress(OSError, ValueError, RecursionError):
                    if retired != self.catalog_file(json.loads(self.backup.read_bytes())):
                        self.remove_catalog(retired)


def staged_files(parent, pending):
    files = []
    for path in parent.glob("import-*.json"):
        if path in pending or not re.fullmatch("import-[0-9a-f]{32}[.]json", path.name):
            continue
        with suppress(OSError):
            files.append((path.stat().st_mtime_ns, path))
    for _, path in sorted(files):
        try:
            yield path, validate(json.loads(path.read_bytes()))
        except (OSError, ValueError, RecursionError):
            continue


class StagedImports(QThread):
    """Decode command-line batches without holding up playback controls."""

    def __init__(self, writer):
        super().__init__()
        self.directory = writer.store.path.parent
        self.pending = writer.pending.copy()
        self.results = []

    def run(self):
        self.results = list(staged_files(self.directory, self.pending))


class PlaylistCopies:
    """Track only named playlist changes, separate from private player snapshots."""

    def __init__(self, path, playlists, station_names=None, entry_titles=None):
        self.path = path.with_name("playlist-files.json")
        self.previous = {name: rows.copy() for name, rows in playlists.items()}
        self.station_names = dict(station_names or {})
        self.titles = deepcopy(self.named_titles(entry_titles))

    @staticmethod
    def named_titles(entries):
        # The empty key belongs to the queue, which has no managed copy.
        return {name: rows for name, rows in (entries or {}).items() if name and rows}

    def station_update(self, rows, station_names, overrides):
        for i, src in enumerate(rows):
            if self.station_names.get(src) != station_names.get(src):
                entry = overrides.get(str(i))
                if not entry or entry[0] != src:
                    return True
        return False

    def write(self, playlists, station_names, entry_titles=None):
        stations_changed = station_names != self.station_names
        titles = self.named_titles(entry_titles)
        if not stations_changed and playlists == self.previous and titles == self.titles:
            return
        try:
            saved = json.loads(self.path.read_bytes())
        except (OSError, ValueError, RecursionError):
            saved = {}
        if not isinstance(saved, dict):
            saved = {}
        records = {}
        failure = None
        for name, rows in playlists.items():
            record = saved.get(name) if name in self.previous else None
            overrides = titles.get(name, {})
            # A radio reimport can change EXTINF titles without changing URLs.
            # Only refresh existing copies for title-only updates.
            changed = rows != self.previous.get(name)
            if not changed and record:
                changed = overrides != self.titles.get(name, {}) or (
                    stations_changed and self.station_update(rows, station_names, overrides)
                )
            if changed:
                try:
                    record = write_playlist_copy(
                        name, rows, station_names, record, titles=overrides
                    )
                except (OSError, ValueError, OverflowError) as error:
                    failure = error
            if record:
                records[name] = record
        # The writer owns this snapshot. Deletion or renaming only drops
        # the reference. Never remove an exported file from the user's Music.
        self.previous = playlists
        self.station_names = station_names
        self.titles = titles
        if records != saved:
            with tempfile.TemporaryDirectory(dir=self.path.parent, prefix=".copies-") as directory:
                temp = Path(directory) / "index"
                StateStore.write_json(temp, records)
                temp.replace(self.path)
        if failure is not None:
            raise failure


class StateWriter(QObject):
    """Serialize writes, discarding only snapshots that have not yet started."""

    failed = pyqtSignal(str)
    copy_failed = pyqtSignal(str)

    def __init__(self, store, parent):
        super().__init__(parent)
        self.store = store
        self.copies = (
            None
            if launcher.PREVIEW
            else PlaylistCopies(
                store.path,
                parent.s["playlists"],
                parent.s["station_names"],
                parent.s["entry_titles"],
            )
        )
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self.pending = set()

    def import_playlists(self, state, prepared=None, *, merge_stations=None):
        """Only the owning player merges imports. Uncommitted imports survive a crash."""
        imported = []
        if prepared is None:
            prepared = staged_files(self.store.path.parent, self.pending)
        for path, incoming in prepared:
            # A concurrent GUI import may already have saved and removed this batch.
            if path in self.pending or not incoming["playlists"] or not path.is_file():
                continue
            for name, rows in incoming["playlists"].items():
                imported.append(add_named_list(state["playlists"], name, rows))
            update = merge_stations or state["station_names"].update
            update(incoming["station_names"])
            self.pending.add(path)
        if imported and not state["playlist"]:
            state["playlist"] = imported[0]
        return imported

    @property
    def busy(self):
        return bool(self.pool.activeThreadCount())

    def submit(self, state, *, wait=False):
        self.pool.clear()
        self.pending = {path for path in self.pending if path.exists()}
        self.pool.start(partial(self.write, snapshot(state), tuple(self.pending)))
        if wait:
            self.pool.waitForDone()

    def write(self, state, pending):
        try:
            self.store.write(state)
            for path in pending:
                path.unlink(missing_ok=True)
        except (OSError, ValueError, TypeError, RecursionError) as err:
            self.failed.emit(str(err))
            return
        if self.copies is not None:
            try:
                self.copies.write(state["playlists"], state["station_names"], state["entry_titles"])
            except (OSError, ValueError, TypeError, RecursionError, OverflowError) as err:
                self.copy_failed.emit(f"~/Music · {err}")
