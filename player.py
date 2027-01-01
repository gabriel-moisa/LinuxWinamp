"""Playback, collection and queue state. All changes to the queue run on Qt's GUI thread."""

import os
from collections import UserDict
from pathlib import Path
from time import monotonic, time

from gi.repository import GLib
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QMainWindow

from album_playback import Album
from columns import COUNTRY_TAG, search_key
from equalizer import PRESETS, current_preset
from languages import LANGS
from library_meta import format_title
from listening import expire_history, remembers
from media import AUDIO, Engine, Scanner, basic_info, ext, metadata, web
from playback_order import PlaybackRequests, ShuffleOrder
from replaygain import OPTIONS as GAIN_OPTIONS
from state import StagedImports, StateStore, StateWriter, collections, config_path


def clock(value):
    minutes, seconds = divmod(int(value), 60)
    if minutes >= 60:
        return f"{minutes // 60}:{minutes % 60:02d}:{seconds:02d}"
    return f"{minutes}:{seconds:02d}"


class TrackIndex(UserDict):
    """Derived search and duration data for each distinct path, independent of queue order."""

    def __init__(self, stations):
        super().__init__()
        self.stations = stations
        self.search = {}
        self.search_revision = 0
        self.durations = {}
        self.country_rows = None
        self.countries = {}
        self.station_rows = None
        self.station_revision = -1

    def large_radio_list(self, rows):
        # A long playlist can be edited in place, including a same-size
        # permutation. Keep just one ordered view of the shared search text.
        if not self.stations or len(rows) <= 1024:
            return False
        if self.station_revision != self.search_revision or self.station_rows != rows:
            self.station_rows = rows.copy()
            self.station_revision = self.search_revision
            self.only_stations = all(src in self.stations for src in rows)
            self.station_texts = None
            self.station_query = ""
            self.station_hits = None
            self.empty_station_fields = set()
        return self.only_stations

    def get(self, src, default=None):
        if src in self.data:
            return self.data[src]
        if src in self.stations:
            return {
                "title": self.stations[src],
                "artist": "",
                "album": "",
                "length": 0,
                "fmt": "RADIO",
            }
        return default

    def search_text(self, src):
        # A saved stream already has a title and no duration. Index its text
        # only when the user searches a list containing this station.
        if src in self.stations:
            text = f"{search_key(self.stations[src])} {search_key(src)}"
            self.search[src] = text
            return text
        return search_key(src)

    def __setitem__(self, src, info):
        self.search_revision += 1
        self.data[src] = info
        self.durations[src] = info["length"]
        self.search[src] = search_key(
            " ".join(
                (
                    info["title"],
                    info["artist"],
                    info["album"],
                    info.get("albumartist", ""),
                    info.get("genre", ""),
                    info.get("date", ""),
                    src,
                )
            )
        )

    def __delitem__(self, src):
        del self.data[src]
        self.search_revision += 1
        del self.search[src]
        del self.durations[src]

    def merge_local(self, prepared):
        """Publish a complete scan with search text built by its worker thread."""
        if prepared:
            self.data.update(prepared.data)
            self.search.update(prepared.search)
            self.durations.update(prepared.durations)
            self.search_revision += 1

    def update_stations(self, names):
        if not names or names == self.stations:
            return
        if not self.stations:
            for src in self.data.keys() & names.keys():
                del self[src]
            self.country_rows = None
            self.search_revision += 1
            self.stations.update(names)
            return
        for src, title in names.items():
            previous = self.stations.get(src)
            if previous != title:
                self.stations[src] = title
                self.station_changed(src, previous)

    def station_changed(self, src, previous=None):
        # A country tag is four characters followed by whitespace or the end.
        if self.country_rows is not None and (
            not previous or previous[:5] != self.stations[src][:5]
        ):
            self.country_rows = None
        if src in self.data:
            del self[src]
        else:
            self.search_revision += 1
            self.search.pop(src, None)

    def country_code(self, src):
        tag = COUNTRY_TAG.match(self.stations.get(src, ""))
        return tag[1].upper() if tag else None

    def country_index(self, rows):
        # Keep only the most recent list. Comparing the snapshot also catches
        # in-place edits, including a reorder that leaves the length intact.
        if self.country_rows != rows:
            countries = {}
            for i, src in enumerate(rows):
                if code := self.country_code(src):
                    countries.setdefault(code, []).append(i)
            self.country_rows = rows.copy()
            self.countries = countries
        return self.countries

    def reorder_subset(self, rows, slots, tracks):
        values = [rows[i] for i in tracks]
        # A permutation within a single country preserves every country slot.
        # A mixed search can move tags between slots, so rebuild on refresh.
        reuse = self.country_rows == rows and len({self.country_code(src) for src in values}) == 1
        for i, src in zip(slots, values, strict=True):
            rows[i] = src
            if reuse:
                self.country_rows[i] = src

    def filter_rows(self, rows, query):
        radio = self.large_radio_list(rows)
        query = search_key(query)
        if not query:
            return range(len(rows)), 0 if radio else sum(
                filter(None, map(self.durations.get, rows))
            )
        # Preserve phrases such as "Europa FM". A leading country tag can
        # narrow a station search without requiring adjacent words.
        tag = COUNTRY_TAG.match(query)
        if tag and self.stations and (countries := self.country_index(rows)):
            candidates = countries.get(tag[1].upper(), [])
            phrase = query[tag.end() :]
            if not phrase:
                return candidates.copy(), 0
            return [
                i
                for i in candidates
                if phrase in (self.search.get(rows[i]) or self.search_text(rows[i]))
            ], 0
        if radio:
            if self.station_texts is None:
                cached = self.search.get
                self.station_texts = [cached(src) or self.search_text(src) for src in rows]
            texts = self.station_texts
            if self.station_hits is not None and query.startswith(self.station_query):
                matches = [i for i in self.station_hits if query in texts[i]]
            else:
                matches = [i for i, text in enumerate(texts) if query in text]
            self.station_query = query
            self.station_hits = matches if len(matches) < len(rows) // 2 else None
            return matches, 0
        # An entry awaiting a metadata scan can already match by filename.
        indices = [
            i
            for i, src in enumerate(rows)
            if query in (self.search.get(src) or self.search_text(src))
        ]
        return indices, sum(self.durations.get(rows[i], 0) for i in indices)


class Player(QMainWindow):
    def __init__(self):
        super().__init__()
        self.config = config_path()
        store = StateStore(self.config)
        self.s = store.load()
        self.state_writer = StateWriter(store, self)
        self.staged_job = None
        self.import_replies = []
        self.state_writer.failed.connect(self.error)
        self.state_writer.copy_failed.connect(self.show_notice)
        self.queue = self.s["queue"]
        self.index = self.s["index"]
        self.view = "Queue"
        self.serial = 0
        self.recorded_serial = None
        self.failed_starts = 0
        self.library_paths = set(self.s["library"])
        self.statistics_revision = 0
        self.cache_path = self.config.with_name("metadata.sqlite3")
        self.restorer = None
        self.pending_tags = set()
        self.lookup = TrackIndex(self.s["station_names"])
        self.search_rows = None
        self.search_timer = QTimer(self)
        self.search_timer.timeout.connect(self.prepare_search_batch)
        self.workers = []
        self.import_generation = 0
        self.import_played = None
        self.shuffle_order = ShuffleOrder()
        self.requests = PlaybackRequests(self.queue)
        startup = self.s["request_lists"].get(self.s["startup_requests"])
        if startup:
            self.requests.set_pending(self.requests.resolve(startup))
        self.mpris = None
        self.engine = Engine(self.s, self)
        self.loop_points = (None, None)
        self.pending_position = None
        self.sleep_timer = QTimer(self)
        self.sleep_timer.setSingleShot(True)
        self.sleep_timer.timeout.connect(lambda: self.engine.fade_stop())
        self.engine.stopped.connect(self.requests.reset)
        self.engine.finished.connect(self.playback_finished)
        self.engine.advanced.connect(self.advance_album)
        self.engine.unplayable.connect(self.skip_unplayable)
        self.engine.error.connect(lambda detail: self.error(self.t(detail)))
        self.engine.changed.connect(self.sync)
        self.engine.progress.connect(self.progress)
        self.engine.counted.connect(self.count_play)
        self.engine.stream.connect(self.stream)
        self.redraw = QTimer(self)
        self.redraw.setSingleShot(True)
        self.redraw.timeout.connect(self.refresh_background)
        self.saver = QTimer(self)
        self.saver.setSingleShot(True)
        self.saver.timeout.connect(self.autosave)
        self.checkpoint = QTimer(self)
        self.checkpoint.setSingleShot(True)
        self.checkpoint.timeout.connect(self.autosave)
        if self.state_writer.import_playlists(self.s):
            self.dirty()

    def request_imports(self, reply):
        # A notification received during a scan may refer to a file created
        # after enumeration. Coalesce such requests into one subsequent scan.
        self.import_replies.append(reply)
        if not self.staged_job:
            self.read_imports()

    def read_imports(self):
        replies, self.import_replies = self.import_replies, []
        job = self.staged_job = StagedImports(self.state_writer)

        def finish():
            self.staged_job = None
            job.deleteLater()
            if self.shutting_down:
                return
            if job.results:
                self.import_playlists(job.results)
            for reply in replies:
                reply()
            if self.import_replies and not self.staged_job:
                self.read_imports()

        job.finished.connect(finish)
        job.start()

    def import_playlists(self, prepared=None):
        revision = self.lookup.search_revision
        imported = self.state_writer.import_playlists(
            self.s, prepared, merge_stations=self.lookup.update_stations
        )
        if not imported:
            return []
        if revision != self.lookup.search_revision:
            # A reimport can replace every title without replacing the rows.
            # Prepare the new search text in the same slices as a cold list.
            self.prepare_search(None)
        self.dirty()
        if self.restorer:
            self.restorer.finished.connect(self.restore_metadata)
        else:
            self.restore_metadata()
        self.refresh_background()
        return imported

    @property
    def src(self):
        return self.queue[self.index] if self.queue else ""

    @property
    def stop_after(self):
        return self.engine.stop_after

    def t(self, key):
        return LANGS[self.s["lang"]][1].get(key, key)

    def autosave(self, *, wait=False):
        self.saver.stop()
        self.checkpoint.stop()
        self.s["index"] = self.index
        self.state_writer.submit(self.s, wait=wait)

    def save(self):
        self.autosave(wait=True)

    def dirty(self):
        self.saver.start(400)
        # A long folder import can keep restarting the short debounce timer.
        if not self.checkpoint.isActive():
            self.checkpoint.start(10000)

    def restore_metadata(self):
        if self.restorer:
            return
        # The current item is already loaded by the player. Avoid blocking first paint
        # on file access for every other row, including library-only tracks.
        sources = dict.fromkeys(
            src
            for rows in collections(self.s)
            for src in rows
            if src not in self.lookup.stations and src not in self.lookup
        )
        if not sources:
            return
        self.pending_tags = set(sources)
        self.restorer = Scanner(sources, self.cache_path, restore=True)
        self.restorer.batch.connect(self.restored_batch)
        self.restorer.finished.connect(self.restored_all)
        self.restorer.finished.connect(self.restorer.deleteLater)
        self.restorer.start()

    def prepare_search(self, rows):
        if self.search_rows is not rows:
            self.search_timer.stop()
            self.search_rows = rows
            self.search_offset = 0
        if rows and self.search_offset < len(rows) and not self.search_timer.isActive():
            self.search_timer.start(1)

    def prepare_search_batch(self):
        # Bound the time spent normalizing a cold catalog, while letting an
        # already indexed playlist finish in a few event loop iterations.
        rows = self.search_rows
        deadline = monotonic() + 0.003
        lookup = self.lookup
        while self.search_offset < len(rows):
            end = min(self.search_offset + 128, len(rows))
            for src in rows[self.search_offset : end]:
                if src in lookup.stations and src not in lookup.search:
                    lookup.search_text(src)
            self.search_offset = end
            if monotonic() >= deadline and end < len(rows):
                return
        self.search_timer.stop()
        self.search_ready()

    def restored_batch(self, rows):
        for src, info in rows:
            if src in self.pending_tags:
                self.index_entry(src, info)
                self.pending_tags.remove(src)
        if not self.redraw.isActive():
            self.redraw.start(200)

    def restored_all(self):
        self.restorer = None
        self.pending_tags.clear()
        self.redraw.stop()
        self.refresh_background()

    def row_info(self, src):
        if src in self.pending_tags:
            if src not in self.lookup:
                self.index_entry(src, basic_info(src))
            return self.lookup[src]
        return self.info(src)

    def index_entry(self, src, info):
        names = self.s["station_names"]
        if "station_name" in info:
            if names.get(src) != info["station_name"]:
                names[src] = info["station_name"]
                self.lookup.station_changed(src)
            return
        if src in names:
            info = {**info, "title": names[src]}
        self.lookup[src] = info

    def info(self, src=None):
        src = self.src if src is None else src
        if src not in self.lookup or src in self.pending_tags:
            self.pending_tags.discard(src)
            self.index_entry(src, metadata(src))
        return self.lookup[src]

    def configure_decks(self):
        for deck in (self.engine.current, self.engine.outgoing):
            if deck:
                deck.configure(self.s)

    def eq_preset_name(self):
        return current_preset(self.s, self.s["eq_choice"])

    def apply_eq_preset(self, name):
        gains = PRESETS[name] if name in PRESETS else self.s["presets"][name]
        self.s["eq_choice"] = name
        self.option("eq", gains.copy())
        if not self.s["enabled"]:
            self.option("enabled", True)

    def option(self, key, value):
        changed = self.s.get(key) != value
        self.s[key] = value
        if key == "eq" and self.s["eq_auto"] and self.src:
            self.s["track_eq"][self.src] = value.copy()
        if key in ["volume", "mute"]:
            self.engine.volume()
        elif key in ("balance", "mono", "eq", "enabled", "eq_layout", *GAIN_OPTIONS):
            self.configure_decks()
        elif key == "shuffle" and changed:
            self.shuffle_order.reset()
            self.requests.reset()
        elif key in ("remember_files", "remember_streams"):
            self.engine.restrict_history()
        self.dirty()
        self.sync()

    def set_volume(self, value):
        self.s["mute"] = False
        self.option("volume", min(100, max(0, value)))

    def open_items(self, items):
        self.add(items, not self.s["enqueue"], replace=not self.s["enqueue"])

    def cancel_queue_imports(self):
        self.import_generation += 1
        self.import_played = None
        for worker in self.workers:
            if worker.destination is self.queue:
                worker.requestInterruption()

    def update_library_date(self, src, now, *, added=False):
        if web(src):
            return
        entry = self.s["statistics"].setdefault(src, {})
        if added:
            entry.setdefault("added", now)
        entry["updated"] = now
        self.statistics_revision += 1

    def add(
        self,
        items,
        autoplay=False,
        replace=False,
        *,
        playlist=None,
        library_only=False,
        insert=False,
    ):
        if not items:
            return
        if library_only:
            destination = self.s["library"]
            replace = autoplay = False
        else:
            destination = self.queue if playlist is None else self.s["playlists"][playlist]
        if replace:
            self.cancel_queue_imports()
        generation = self.import_generation
        scanner = Scanner(items, self.cache_path)
        scanner.destination = destination
        inserted = []
        retained = None
        self.workers.append(scanner)

        def valid():
            if library_only:
                return destination is self.s["library"]
            if destination is self.queue:
                return generation == self.import_generation
            return any(value is destination for value in self.s["playlists"].values())

        def batch(rows):
            nonlocal autoplay, replace, retained
            if not valid():
                return
            if replace:
                replace = False
                self.engine.stop()
                # Match requests only after the last batch. A duplicate may
                # arrive in a later batch and make an earlier match ambiguous.
                if self.s["request_keep"] and self.requests.pending:
                    retained = PlaybackRequests(self.queue.copy())
                    retained.toggle(self.requests.pending)
                    self.import_played = set()
                self.requests.clear()
                self.set_entry_titles("", {})
                self.queue.clear()
                self.index = 0
                self.switch("Queue")
            # A folder can arrive in many batches. Commit one ordered range
            # after scanning so concurrent edits cannot split the insertion.
            if insert:
                inserted.extend(src for src, _ in rows)
            first = len(destination)
            now = int(time())
            for src, info in rows:
                self.index_entry(src, info)
                self.pending_tags.discard(src)
                if not library_only and not insert:
                    destination.append(src)
                self.update_library_date(src, now, added=src not in self.library_paths)
                if src not in self.library_paths:
                    self.library_paths.add(src)
                    self.s["library"].append(src)
            if insert or destination is not self.queue:
                if not self.redraw.isActive():
                    self.redraw.start(200)
                self.dirty()
                return
            if autoplay or not first:
                self.shuffle_order.reset()
            else:
                self.shuffle_order.appended(first, len(rows))
            if autoplay:
                autoplay = False
                self.start(first)
            elif not first:
                self.index = 0
                self.track_changed()
            if not first:
                self.refresh()
            elif not self.redraw.isActive():
                self.redraw.start(200)
            self.dirty()

        scanner.batch.connect(batch)
        scanner.failed.connect(lambda msg: self.error(msg) if valid() else None)

        def completed():
            self.workers.remove(scanner)
            if inserted and valid():
                size = len(self.queue)
                pos = self.index + 1 if size else 0
                self.queue[pos:pos] = inserted
                if size:
                    mapping = {i: i if i < pos else i + len(inserted) for i in range(size)}
                    self.shuffle_order.remap(mapping)
                    self.remap_entries(mapping, queue=True)
                    if self.s["shuffle"]:
                        self.shuffle_order.prioritize(range(pos, pos + len(inserted)))
                    else:
                        self.shuffle_order.appended(pos, len(inserted))
                else:
                    self.index = 0
                    self.shuffle_order.reset()
                    self.track_changed()
                self.dirty()
                self.refresh()
            if retained and valid():
                retained.replace(retained.queue, self.queue, True)
                self.toggle_requests(
                    [
                        i
                        for i in retained.pending
                        if i not in self.import_played and not self.requests.number(i)
                    ]
                )
                self.import_played = None
            if self.redraw.isActive():
                self.redraw.stop()
                self.refresh_background()

        scanner.finished.connect(completed)
        scanner.finished.connect(scanner.deleteLater)
        scanner.start()

    def start(self, index, fade=0, *, automatic=False, navigating=False):
        if not 0 <= index < len(self.queue):
            return
        if self.import_played is not None:
            self.import_played.add(index)
        if not navigating:
            self.requests.reset()
        if not automatic:
            if self.requests.number(index):
                self.requests.remove([index])
                self.requests_changed()
            self.failed_starts = 0
        self.index = index
        src = self.src
        if self.s["eq_auto"] and src in self.s["track_eq"]:
            self.s["eq"] = self.s["track_eq"][src].copy()
        elif self.s["dsp"]["genre_eq"]:
            genre = str(self.info().get("genre", "")).casefold()
            self.s["eq"] = next(
                (v for k, v in PRESETS.items() if k.casefold() == genre), PRESETS["Flat"]
            ).copy()
        self.track_changed()
        if self.s["dsp"]["remember_position"] and not automatic and not web(src):
            self.pending_position = self.s["positions"].get(src)
        try:
            self.engine.start(
                src,
                fade,
                gain_tags=self.info().get("replaygain"),
                automatic=automatic,
                album=None if fade else Album.prepare(self),
            )
        except (GLib.Error, ValueError, TypeError, AttributeError, RuntimeError, OSError) as err:
            self.engine.stop()
            self.error(str(err))
        if automatic:
            self.highlight_playback()
        else:
            self.refresh()
        self.dirty()

    def advance_album(self, index):
        """The next track is already playing on the original output stream."""
        self.index = index
        if self.import_played is not None:
            self.import_played.add(index)
        self.track_changed()
        self.highlight_playback()
        self.dirty()

    def play(self):
        if not self.queue:
            self.files(True)
        elif self.engine.current or self.engine.network:
            self.engine.set_state("Playing")
        else:
            # MPRIS Next can select a request while still stopped.
            self.start(self.index, navigating=True)

    def play_from_key(self):
        if self.engine.state == "Playing" and self.engine.duration:
            self.engine.seek(0)
        else:
            self.play()

    def toggle(self):
        if self.engine.state == "Playing":
            self.engine.set_state("Paused")
        else:
            self.play()

    def step(self, delta, keep=False, automatic=False, fade=0):
        n = len(self.queue)
        if not n:
            return
        if automatic and self.s["repeat"] == "Track":
            new = self.index
        elif delta == 1:
            requested = bool(self.requests.pending)
            new = self.requests.next(
                self.index,
                wrap=not automatic or self.s["repeat"] == "Playlist",
                shuffle=self.shuffle_order if self.s["shuffle"] else None,
            )
            if new is None:
                return
            if requested:
                self.requests_changed()
        else:
            self.requests.reset()
            new = (
                self.shuffle_order.previous(self.index)
                if self.s["shuffle"]
                else (self.index + delta) % n
            )
        state = self.engine.state
        if keep and state == "Stopped":
            self.index = new
            self.track_changed()
            self.refresh()
            self.dirty()
            return
        self.start(new, fade, automatic=automatic, navigating=True)
        if keep and state == "Paused":
            self.engine.set_state("Paused")

    def playback_finished(self):
        self.finish()

    def finish(self):
        self.step(1, automatic=True)

    def skip_unplayable(self, detail):
        self.failed_starts += 1
        station = self.s["station_names"].get(self.src)
        message = f"{station or Path(self.src).name} · {self.t(detail)}"
        # An offline machine must not walk through thousands of stations.
        if (
            self.s["repeat"] == "Track"
            or self.failed_starts >= len(self.queue)
            or (station and self.failed_starts >= 3)
        ):
            self.requests.reset()
            self.error(message)
            return
        self.show_notice(message)
        self.finish()

    def record_playback(self):
        # A file is not a recent play just because the user selected it or
        # GStreamer attempted to decode it. Wait for actual playback.
        if self.recorded_serial == self.serial or self.engine.state != "Playing" or not self.src:
            return
        self.recorded_serial = self.serial
        self.failed_starts = 0
        if not remembers(self.s, self.src):
            return
        history = self.s["history"]
        now = int(time())
        self.s["history_dates"][self.src] = now
        if self.src in history:
            history.remove(self.src)
        history.insert(0, self.src)
        del history[500:]
        expire_history(self.s, now)
        if self.view == "History":
            self.refresh_background()
        self.dirty()

    def count_play(self, src):
        if not remembers(self.s, src):
            return
        if os.getenv("LINXAMP_SCROBBLE") and not web(src):
            from music_tools import notify

            notify(self.info(src).copy())
        entry = self.s["statistics"].setdefault(src, {})
        entry["plays"] = entry.get("plays", 0) + 1
        entry["last_played"] = int(time())
        self.statistics_revision += 1
        self.dirty()
        if not self.redraw.isActive():
            self.redraw.start(0)

    def reset_statistics(self):
        self.statistics_revision += 1
        records = self.s["statistics"]
        for src in list(records):
            record = records[src]
            record.pop("plays", None)
            record.pop("last_played", None)
            if not record:
                del records[src]
        self.dirty()
        self.refresh_background()

    def progress(self, pos, duration):
        if self.pending_position is not None and duration:
            resumed, self.pending_position = self.pending_position, None
            if resumed < duration - 3 and pos < 2:
                self.engine.seek(resumed)
                return
        start, end = self.loop_points
        if (
            end is not None
            and pos >= end
            and not self.engine.seek_pending
            and self.engine.fade_out_at is None
        ):
            self.engine.seek(start)
            return
        if self.s["dsp"]["remember_position"] and self.src and duration and not web(self.src):
            saved = self.s["positions"]
            if duration - pos <= 3:
                if saved.pop(self.src, None) is not None:
                    self.dirty()
            elif pos >= 3 and abs(pos - saved.get(self.src, 0)) >= 3:
                saved.pop(self.src, None)
                saved[self.src] = round(pos, 2)
                if len(saved) > 1000:
                    del saved[next(iter(saved))]
                self.dirty()
        if pos > 0:
            self.record_playback()
        self.draw_time(pos, duration)
        if self.mpris and duration and not self.mpris.last.get("CanSeek"):
            self.mpris.sync()
        fade = 0 if end is not None else self.s["fade"]
        if (
            fade
            and not self.stop_after
            and self.engine.fade_out_at is None
            and self.engine.state == "Playing"
            and not self.engine.outgoing
            and duration > 2 * fade
            and 0 < duration - pos <= fade
            and ext(self.src) in AUDIO
            and not web(self.src)
            and self.s["repeat"] != "Track"
            and not self.s["shuffle"]
            and not self.requests.interrupts(self.index)
        ):
            nxt = self.index + 1
            if nxt == len(self.queue) and self.s["repeat"] == "Playlist":
                nxt = 0
            if nxt >= len(self.queue):
                return
            src = self.queue[nxt]
            # Don't cut off this song for a short clip or an unreadable file.
            # A seek into the fade window leaves less time for the overlap.
            if (
                not web(src)
                and ext(src) in AUDIO
                and self.info(src)["length"] > fade
                and Path(src).is_file()
            ):
                self.step(1, automatic=True, fade=duration - pos)

    def now_info(self):
        session = self.engine.network
        info = self.info()
        if session and session.src == self.src:
            info = session.display(info)
        title = self.entry_override(self.index, queue=True)
        return {**info, "title": title} if title else info

    def stream(self):
        session = self.engine.network
        if not session or session.src != self.src:
            return
        station = session.tags.get("station")
        title = session.tags.get("title")
        if title and not self.s["history_days"] and remembers(self.s, self.src):
            history = self.s["radio_history"]
            entry = " · ".join(filter(None, [station, title]))[:512]
            if not history or history[0] != entry:
                history.insert(0, entry)
                del history[200:]
                self.dirty()
        if station and self.src not in self.s["station_names"] and self.info()["title"] != station:
            self.lookup[self.src] = {**self.info(), "title": station}
            self.refresh_background()
        else:
            self.sync()

    def relocate(self, src, replacement):
        """Update saved references while leaving all media and original playlists alone."""
        if web(src) or Path(src).is_file() or not Path(replacement).is_file():
            return
        stats = self.s["statistics"]
        old = stats.get(src, {})
        new = stats.get(replacement, {})
        if old.get("plays") and new.get("plays") and not self.confirm_merge_plays(old, new):
            return
        ratings = self.s["ratings"]
        if src in ratings:
            stars = ratings[src]
            if replacement in ratings and ratings[replacement] != stars:
                stars = self.choose_rating(stars, ratings[replacement])
                if stars is None:
                    return
            ratings[replacement] = stars
            del ratings[src]
        if old:
            combined = {**old, **new}
            if "added" in old and "added" in new:
                combined["added"] = min(old["added"], new["added"])
            if "plays" in combined:
                combined["plays"] = old.get("plays", 0) + new.get("plays", 0)
            for key in ("last_played", "updated"):
                if key in combined:
                    combined[key] = max(old.get(key, 0), new.get(key, 0))
            stats[replacement] = combined
            del stats[src]
        self.statistics_revision += 1
        current = src == self.src
        if current and self.engine.current:
            self.engine.stop()
        saved = self.requests.relink(self.s["request_lists"], src, replacement)
        self.s["request_lists"] = saved
        self.s["request_favorites"] = [
            name for name in self.s["request_favorites"] if name in saved
        ]
        if self.s["startup_requests"] not in saved:
            self.s["startup_requests"] = ""
        for rows in (self.queue, *self.s["playlists"].values()):
            rows[:] = [replacement if item == src else item for item in rows]
        for entries in self.s["entry_titles"].values():
            for key, (path, title) in entries.items():
                if path == src:
                    entries[key] = [replacement, title]
        dates = self.s["history_dates"]
        if src in dates:
            dates[replacement] = max(dates.pop(src), dates.get(replacement, 0))
        for key in ("library", "favorites", "history"):
            self.s[key] = list(
                dict.fromkeys(replacement if item == src else item for item in self.s[key])
            )
        self.library_paths = set(self.s["library"])
        self.pending_tags.difference_update((src, replacement))
        self.lookup.pop(src, None)
        self.lookup[replacement] = metadata(replacement)
        if current:
            self.track_changed()
        self.refresh()
        self.dirty()

    def rate(self, tracks, stars):
        """Store a preference for each source independently of tags and Favorites."""
        if type(stars) is not int or not 0 <= stars <= 5:
            raise ValueError("A rating must be an integer from 0 to 5")
        ratings = self.s["ratings"]
        changed = False
        for src in tracks:
            if not src or ratings.get(src, 0) == stars:
                continue
            if stars:
                ratings[src] = stars
            else:
                del ratings[src]
            changed = True
        if changed:
            self.statistics_revision += 1
            self.dirty()
            self.refresh_background()

    def favorite(self, src):
        if not src:
            return
        fav = self.s["favorites"]
        if src in fav:
            fav.remove(src)
        else:
            fav.append(src)
        self.dirty()
        self.refresh()

    def collection(self):
        if self.view == "Playlists":
            return self.s["playlists"].get(self.s["playlist"], [])
        return self.s[self.view.lower()]

    def entry_key(self, queue=False):
        if queue or self.view == "Queue":
            return ""
        if self.view == "Playlists":
            return self.s["playlist"] or None

    def entry_titles(self, *, queue=False):
        return self.s["entry_titles"].get(self.entry_key(queue), {})

    def entry_override(self, index, *, queue=False):
        entry = self.entry_titles(queue=queue).get(str(index))
        if entry:
            rows = self.queue if queue else self.collection()
            if 0 <= index < len(rows) and rows[index] == entry[0]:
                return entry[1]
        return ""

    def entry_title(self, index, *, queue=False):
        rows = self.queue if queue else self.collection()
        if not 0 <= index < len(rows):
            return ""
        src = rows[index]
        info = self.lookup.get(src, {})
        title = self.entry_override(index, queue=queue) or info.get("title")
        if self.s.get("title_pattern"):
            return format_title(self.s, src, {**info, "title": title})
        return " — ".join(filter(None, (info.get("artist"), title))) or Path(src).name or src

    def set_entry_titles(self, name, titles):
        saved = self.s["entry_titles"]
        if not titles and name not in saved:
            return
        if titles:
            saved[name] = titles
        else:
            saved.pop(name, None)
        if name == "":
            self.lookup.search_revision += 1

    def copy_titles(self, indices, *, queue=False):
        titles = self.entry_titles(queue=queue)
        if not titles:
            return {}
        return {str(i): titles[str(old)] for i, old in enumerate(indices) if str(old) in titles}

    def remap_entries(self, mapping, *, queue=False):
        key = self.entry_key(queue)
        if key == "":
            self.requests.remap(mapping)
            if self.import_played is not None:
                self.import_played = {mapping[i] for i in self.import_played if i in mapping}
        if titles := self.entry_titles(queue=queue):
            self.set_entry_titles(
                key, {str(mapping[int(i)]): pair for i, pair in titles.items() if int(i) in mapping}
            )

    def name_playlist(self, name, tracks=(), rename=False, *, titles=None):
        name = name.strip()
        current = self.s["playlist"]
        playlists = self.s["playlists"]
        if not name or (rename and current not in playlists):
            return False
        if any(
            key.casefold() == name.casefold() and not (rename and key == current)
            for key in playlists
        ):
            return False
        if rename:
            self.s["playlists"] = {
                name if key == current else key: rows for key, rows in playlists.items()
            }
            titles = self.s["entry_titles"].pop(current, {})
            queries = self.s["view_searches"]
            if "playlist:" + current in queries:
                queries["playlist:" + name] = queries.pop("playlist:" + current)
        else:
            playlists[name] = list(tracks)
            if tracks is self.queue:
                titles = self.entry_titles(queue=True)
        self.set_entry_titles(name, dict(titles or {}))
        self.select_playlist(name)
        return True

    def select_playlist(self, name):
        if name in self.s["playlists"]:
            self.s["playlist"] = name
            self.switch("Playlists")
            self.dirty()

    def delete_playlist(self, name):
        target = self.s["playlists"].pop(name)
        self.s["view_searches"].pop("playlist:" + name, None)
        self.set_entry_titles(name, {})
        for scanner in self.workers:
            if scanner.destination is target:
                scanner.requestInterruption()
        if self.s["playlist"] == name:
            self.s["playlist"] = next(iter(self.s["playlists"]), "")
        self.switch("Playlists")
        self.dirty()

    def append_playlist(self, name, tracks, *, titles=None):
        rows = self.s["playlists"][name]
        if titles:
            self.s["entry_titles"].setdefault(name, {}).update(
                {str(len(rows) + int(i)): value for i, value in titles.items()}
            )
        rows.extend(list(tracks))
        self.dirty()
        self.refresh_background()

    def play_playlist(self, i=None):
        name = self.s["playlist"]
        titles = self.s["entry_titles"].get(name, {}) if name else {}
        rows = self.s["playlists"].get(self.s["playlist"], [])
        if self.view == "Playlists" and self.search.text().strip():
            if i is not None and i not in self.visible:
                return
            i = self.visible.index(i) if i is not None else 0
            titles = self.copy_titles(self.visible)
            rows = [rows[j] for j in self.visible]
        elif i is None:
            i = 0
        self.play_rows(rows, i, titles=titles)

    def play_results(self, i=None):
        if self.view != "Library" or not self.visible or (i is not None and i not in self.visible):
            return
        rows = self.collection()
        offset = 0 if i is None else self.visible.index(i)
        self.play_rows([rows[j] for j in self.visible], offset)

    def play_rows(self, rows, i, *, titles=None):
        if 0 <= i < len(rows):
            self.cancel_queue_imports()
            # Replacing in place keeps the list identity but invalidates the
            # background search cursor even if both playlists have equal sizes.
            if self.search_rows is self.queue:
                self.prepare_search(None)
            self.requests.replace(self.queue, rows, self.s["request_keep"])
            self.set_entry_titles("", dict(titles or {}))
            self.queue[:] = rows
            self.shuffle_order.reset()
            self.start(i)

    def play_selection(self, i):
        if self.view != "Queue" and self.s["enqueue"]:
            self.enqueue(self.selected() or [i])
        else:
            self.activate(i)

    def place(self, indices, at):
        if self.view not in ("Queue", "Playlists") or not indices:
            return
        picked = set(indices)
        rest = [i for i in self.visible if i not in picked]
        dest = sum(i < at for i in rest)
        self.reorder_visible(rest[:dest] + sorted(picked) + rest[dest:], picked)

    def activate(self, i):
        if self.view == "Library" and self.library_bar.picker.key:
            self.play_results(i)
            return
        if self.view == "Playlists":
            self.play_playlist(i)
            return
        if self.view != "Queue":
            src = self.collection()[i]
            if src not in self.queue:
                self.queue.append(src)
            i = self.queue.index(src)
        self.shuffle_order.reset()
        self.start(i)

    def forget_library_dates(self, sources):
        # Library dates belong to membership. Listening history and ratings
        # remain available across reimports and through other collections.
        records = self.s["statistics"]
        for src in sources:
            if src in records:
                entry = records[src]
                entry.pop("added", None)
                entry.pop("updated", None)
                if not entry:
                    del records[src]
        self.statistics_revision += 1

    def remove(self, indices, *, queue=False):
        if not indices:
            return
        view = "Queue" if queue else self.view
        rows = self.queue if queue else self.collection()
        removed = set(indices)
        playing = view == "Queue" and self.index in removed
        if playing:
            self.engine.stop()
        survivors = [i for i in range(len(rows)) if i not in removed]
        if view == "Library":
            self.forget_library_dates(rows[i] for i in removed if 0 <= i < len(rows))
        elif view == "History":
            if not survivors:
                self.s["radio_history"].clear()
            for i in removed:
                if 0 <= i < len(rows):
                    self.s["history_dates"].pop(rows[i], None)
        mapping = {old: new for new, old in enumerate(survivors)}
        self.remap_entries(mapping, queue=queue)
        rows[:] = [rows[i] for i in survivors]
        if view == "Library":
            self.library_paths = set(rows)
        if view == "Queue":
            self.index = max(
                0, min(len(rows) - 1, self.index - sum(i < self.index for i in removed))
            )
            if playing:
                self.shuffle_order.reset()
                self.track_changed()
            else:
                self.shuffle_order.remap(mapping)
        self.refresh()
        self.dirty()

    def reorder(self, order, *, queue=False):
        if not order:
            return
        view = "Queue" if queue else self.view
        rows = self.queue if queue else self.collection()
        mapping = {old: new for new, old in enumerate(order)}
        self.remap_entries(mapping, queue=queue)
        if view == "Queue":
            self.index = mapping[self.index]
            self.shuffle_order.remap(mapping)
        rows[:] = [rows[i] for i in order]
        self.refresh()
        self.dirty()

    def reorder_visible(self, tracks, selected):
        # Track each occurrence by its original position, including duplicates.
        slots = self.visible
        cursor = self.table.currentIndex().row()
        if not slots or len(slots) != len(tracks):
            return
        rows = self.collection()
        if self.view != "Queue" and len(slots) < len(rows) and not self.entry_titles():
            self.lookup.reorder_subset(rows, slots, tracks)
            self.refresh()
            self.dirty()
        else:
            order = list(range(len(rows)))
            for dst, src in zip(slots, tracks, strict=True):
                order[dst] = src
            self.reorder(order)
        if selected:
            positions = dict(zip(tracks, slots, strict=True))
            focus = positions.get(slots[cursor]) if 0 <= cursor < len(slots) else None
            self.restore_table_position(
                {positions[i] for i in selected if i in positions},
                focus,
                self.table.verticalScrollBar().value(),
            )
            if focus is not None:
                self.table.scrollTo(self.table.currentIndex())

    def move_tracks(self, indices, delta):
        if self.view not in ("Queue", "Playlists") or not indices:
            return
        order = list(self.visible)
        selected = set(indices)
        positions = [pos for pos, index in enumerate(order) if index in selected]
        for i in reversed(positions) if delta > 0 else positions:
            j = i + delta
            if 0 <= j < len(order) and order[j] not in selected:
                order[i], order[j] = order[j], order[i]
        self.reorder_visible(order, selected)

    def enqueue(self, indices, next_up=False, *, queue=False):
        if not indices:
            return
        if next_up and (queue or self.view == "Queue"):
            selected = set(indices) - {self.index}
            order = [i for i in range(len(self.queue)) if i not in selected]
            pos = order.index(self.index) + 1
            self.reorder(order[:pos] + sorted(selected) + order[pos:], queue=queue)
            if self.s["shuffle"]:
                self.shuffle_order.prioritize(range(pos, pos + len(selected)))
            return
        size = len(self.queue)
        pos = self.index + 1 if next_up and size else size
        titles = self.copy_titles(indices)
        self.queue[pos:pos] = [self.collection()[i] for i in indices]
        if not size:
            self.shuffle_order.reset()
            self.track_changed()
        elif pos < size:
            mapping = {i: i if i < pos else i + len(indices) for i in range(size)}
            self.shuffle_order.remap(mapping)
            self.remap_entries(mapping, queue=True)
        if titles:
            updated = self.entry_titles(queue=True).copy()
            updated.update({str(pos + int(i)): pair for i, pair in titles.items()})
            self.set_entry_titles("", updated)
        if next_up and self.s["shuffle"]:
            self.shuffle_order.prioritize(range(pos if size else 1, pos + len(indices)))
        else:
            self.shuffle_order.appended(pos, len(indices))
        self.refresh()
        self.dirty()
