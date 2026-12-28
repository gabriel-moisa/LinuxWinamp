"""Validated local settings, atomic snapshots and recovery of saved collections."""

import json
import os
import re
import shutil
import tempfile
from contextlib import suppress
from functools import partial
from pathlib import Path
from uuid import uuid4

from PyQt6.QtCore import QObject, QThreadPool, pyqtSignal

from equalizer import PRESETS, valid_gains
from languages import LANGS
from media import DEMO
from playlists import LISTS, ext, read_playlist, web

CATALOG_MIN = 4096


def config_path():
    return (
        Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "unda" / "state.json"
    )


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
        path = Path(src).absolute()
        name = path.stem.strip()
        if not name or ext(path) not in LISTS:
            raise ValueError(f"Unsupported playlist: {path.name}")
        rows = list(read_playlist(path, station_names=incoming["station_names"]))
        if not rows:
            raise ValueError(f"Empty playlist: {path.name}")
        add_named_list(incoming["playlists"], name, rows)
    if not incoming["playlists"]:
        raise ValueError("Usage: unda --import-playlist FILE ...")
    parent = config_path().parent
    parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent, prefix=".importing-") as directory:
        tmp = Path(directory) / "lists"
        StateStore.write_json(tmp, incoming)
        tmp.replace(parent / f"import-{uuid4().hex}.json")


def defaults():
    return {
        "lang": "en",
        "theme": "System",
        "tray": True,
        "volume": 55,
        "balance": 0,
        "mute": False,
        "enabled": True,
        "eq": [0] * 11,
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
        "reconnect": True,
        "waveform": False,
        "queue": [DEMO],
        "library": [DEMO],
        "playlists": {},
        "playlist": "",
        "history": [],
        "station_names": {},
        "favorites": [],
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


def saved_stations(state):
    names = state["station_names"]
    if not names:
        return {}
    return {
        src: names[src]
        for rows in collections(state)
        for src in rows
        if src in names and web(src) and valid_text(names[src]) and len(names[src]) <= 512
    }


def validate(raw):
    state = defaults()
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
    ):
        if state[key] not in choices:
            state[key] = fallback
    for key, low, high in (("volume", 0, 100), ("balance", -100, 100), ("fade", 0, 12)):
        state[key] = min(high, max(low, state[key]))
    for key, fallback in (("rg_preamp", 0.0), ("rg_untagged", -6.0)):
        value = raw.get(key)
        state[key] = (
            float(value) if type(value) in (float, int) and -12 <= value <= 12 else fallback
        )
    if not valid_gains(state["eq"]):
        state["eq"] = [0] * 11
    state["presets"] = {
        name: values
        for name, values in state["presets"].items()
        if valid_text(name) and name.strip() and name not in PRESETS and valid_gains(values)
    }
    # Keep duplicate queue positions and named playlist entries. The other
    # collections contain each source at most once.
    state["queue"] = list(filter(valid_text, state["queue"]))
    state["index"] = max(0, min(state["index"], len(state["queue"]) - 1))
    for key in ("library", "history", "favorites"):
        state[key] = list(dict.fromkeys(filter(valid_text, state[key])))
    del state["history"][500:]
    state["playlists"] = {
        name: list(filter(valid_text, rows))
        for name, rows in state["playlists"].items()
        if valid_text(name) and name.strip() and isinstance(rows, list)
    }
    if state["playlist"] not in state["playlists"]:
        state["playlist"] = next(iter(state["playlists"]), "")
    state["station_names"] = saved_stations(state)
    return state


def snapshot(state):
    """Own mutable lists while sharing the immutable paths and numeric values."""
    result = state.copy()
    for key, value in state.items():
        if isinstance(value, list) or key == "station_names":
            result[key] = value.copy()
        elif isinstance(value, dict):
            result[key] = {name: rows.copy() for name, rows in value.items()}
    return result


class StateStore:
    def __init__(self, path):
        self.path = path
        self.backup = path.with_suffix(".json.bak")
        self.damaged = False
        self.recovered = False
        self.catalog = None
        self.catalog_path = None
        self.saved_rows = ()

    def catalog_file(self, raw):
        if not isinstance(raw, dict) or "catalog" not in raw:
            return None
        token = raw["catalog"]
        if not isinstance(token, str) or not re.fullmatch("[0-9a-f]{32}", token):
            raise ValueError("Invalid catalog reference")
        return self.path.with_name(f"catalog-{token}.json")

    def unpack(self, raw):
        path = self.catalog_file(raw)
        if path is None:
            return validate(raw)
        try:
            catalog = json.loads(path.read_bytes())
        except FileNotFoundError as err:
            raise ValueError("Missing catalog") from err
        if (
            not isinstance(catalog, dict)
            or not isinstance(catalog.get("station_names"), dict)
            or not isinstance(catalog.get("playlists"), dict)
            or not isinstance(raw.get("playlists"), dict)
            or any(not isinstance(rows, list) for rows in catalog["playlists"].values())
            or any(not isinstance(catalog.get(key, []), list) for key in ("queue", "library"))
        ):
            raise ValueError("Unreadable catalog")
        for key in ("library", "queue"):
            if key in catalog:
                raw[key] = catalog[key]
        for name, rows in catalog["playlists"].items():
            raw["playlists"][name] = rows
        raw["station_names"] = catalog["station_names"]
        state = validate(raw)
        self.catalog, self.catalog_path = catalog, path
        self.saved_rows = tuple(rows.copy() for rows in collections(state))
        return state

    def load(self):
        self.damaged = self.recovered = False
        self.catalog = self.catalog_path = None
        self.saved_rows = ()
        for path in (self.path, self.backup):
            try:
                state = self.unpack(json.loads(path.read_bytes()))
            except FileNotFoundError:
                continue
            except (OSError, ValueError, RecursionError):
                if path == self.path:
                    self.damaged = True
                continue
            self.recovered = path == self.backup
            return state
        return defaults()

    def pack(self, state, directory):
        # A volume change must not rewrite a multi-megabyte station directory.
        # The two session snapshots may safely share an immutable catalog.
        if len(state.get("station_names", {})) < CATALOG_MIN:
            if state.get("station_names"):
                return {**state, "station_names": saved_stations(state)}
            return state
        rows_snapshot = collections(state)
        if (
            self.catalog
            and rows_snapshot == self.saved_rows
            and state["station_names"] == self.catalog["station_names"]
        ):
            names = self.catalog["station_names"]
        else:
            names = saved_stations(state)
            if len(names) < CATALOG_MIN:
                return {**state, "station_names": names}
        state = {**state, "playlists": state["playlists"].copy(), "station_names": {}}
        catalog = {"playlists": {}, "station_names": names}
        for key in ("queue", "library"):
            if len(state[key]) >= CATALOG_MIN:
                catalog[key] = state[key]
                state[key] = []
        for name, rows in state["playlists"].items():
            if len(rows) >= CATALOG_MIN:
                catalog["playlists"][name] = rows
                state["playlists"][name] = []
        if self.catalog != catalog or not self.catalog_path.is_file():
            token = uuid4().hex
            path = self.catalog_file({"catalog": token})
            tmp = Path(directory) / "catalog"
            self.write_json(tmp, catalog)
            tmp.replace(path)
            self.catalog, self.catalog_path = snapshot(catalog), path
        if rows_snapshot != self.saved_rows:
            self.saved_rows = tuple(rows.copy() for rows in rows_snapshot)
        state["catalog"] = self.catalog_path.stem.removeprefix("catalog-")
        return state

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
        with tempfile.TemporaryDirectory(dir=parent, prefix=".saving-") as directory:
            tmp = Path(directory) / "snapshot"
            state = self.pack(state, directory)
            self.write_json(tmp, state)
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
            tmp.replace(self.path)
            self.damaged = False
            fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
            if retired and retired != self.catalog_file(state):
                with suppress(OSError, ValueError, RecursionError):
                    if retired != self.catalog_file(json.loads(self.backup.read_bytes())):
                        retired.unlink()


class StateWriter(QObject):
    """Serialize writes, discarding only snapshots that have not yet started."""

    failed = pyqtSignal(str)

    def __init__(self, store, parent):
        super().__init__(parent)
        self.store = store
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self.pending = set()

    def import_playlists(self, state):
        """Only the owning player merges imports. Uncommitted imports survive a crash."""
        imported = []
        for path in sorted(self.store.path.parent.glob("import-*.json")):
            if path in self.pending or not re.fullmatch("import-[0-9a-f]{32}[.]json", path.name):
                continue
            try:
                incoming = validate(json.loads(path.read_bytes()))
            except (OSError, ValueError, RecursionError):
                continue
            if not incoming["playlists"]:
                continue
            for name, rows in incoming["playlists"].items():
                imported.append(add_named_list(state["playlists"], name, rows))
            for src, title in incoming["station_names"].items():
                state["station_names"].setdefault(src, title)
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
