"""Profile persistence, title patterns, album browsing and extended Library rules."""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from mutagen.id3 import ID3, PCST, TCOM, TGID, WFED
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QPushButton

import smart
from album_browser import AlbumBrowser, albums
from library_meta import EXAMPLE, PatternError, compile_pattern, title_text
from library_options import LibraryOptions
from listening import expire_history
from media import DEMO, TagCache, metadata
from skin import MODERN
from smart_dialog import SmartEditor
from state import defaults, snapshot, validate
from test_linxamp import WindowCase, wait_for

NOW = 1776000000
DAY = 86400


class LibraryFeatures(unittest.TestCase):
    def test_title_sections_literal_characters_and_filename_fallback(self):
        src = "/music/Track 07.flac"
        fields = {"artist": "M", "tracknumber": "07", "title": "Tune", "album": "Live"}
        self.assertEqual(title_text(EXAMPLE, src, fields), "M - 07. Tune (Live)")
        self.assertEqual(title_text(EXAMPLE, src, {"title": "  "}), "Track 07")
        self.assertEqual(
            title_text(r"\[%track%\] 100%% [%artist% - ]%title%", src, fields), "[07] 100% M - Tune"
        )
        self.assertEqual(title_text("[%artist%[ - %album%]]", src, {"artist": "M"}), "M")
        self.assertEqual(title_text("[%artist%]", src, {}), "Track 07")
        self.assertEqual(title_text("%title%", src, {"title": "%artist%"}), "%artist%")

    def test_bad_patterns_report_position_and_never_execute(self):
        for text, pos in (
            ("x%artist", 2),
            ("%oops%", 1),
            ("%title%]", 8),
            ("[%title%", 1),
            ("a\\", 2),
            ("a\nb", 2),
            ("[" * 9, 9),
            ("a" * 513, 513),
        ):
            with self.subTest(text=text):
                with self.assertRaises(PatternError) as error:
                    compile_pattern(text)
                self.assertEqual(error.exception.position, pos)
        self.assertEqual(validate({"title_pattern": "%oops%"})["title_pattern"], "")

    def test_old_profile_history_window_and_snapshot_preserve_lifetime_data(self):
        with patch("listening.time", return_value=NOW):
            s = validate(
                {
                    "history": ["new", "edge", "old", "legacy"],
                    "history_dates": {
                        "new": NOW - 1,
                        "old": NOW - DAY - 1,
                        "edge": NOW - DAY,
                        "orphan": NOW,
                    },
                    "history_days": 1,
                    "ratings": {"old": 5},
                    "statistics": {"old": {"plays": 7, "last_played": NOW - DAY * 20}},
                }
            )
        self.assertEqual(s["history"], ["new", "edge", "legacy"])
        self.assertEqual(s["history_dates"]["legacy"], NOW)
        self.assertNotIn("orphan", s["history_dates"])
        saved = snapshot(s)
        self.assertTrue(expire_history(s, NOW + DAY + 1))
        self.assertFalse(s["history"] or s["history_dates"])
        self.assertEqual(len(saved["history_dates"]), 3)
        self.assertEqual(s["ratings"], {"old": 5})
        self.assertEqual(s["statistics"]["old"]["plays"], 7)
        self.assertEqual(s["statistics"]["old"]["last_played"], NOW - DAY * 20)

    def test_invalid_queries_and_history_settings(self):
        raw = {
            "history_days": -1,
            "history_dates": {DEMO: ["bad"]},
            "history": [DEMO],
            "remember_searches": True,
            "view_searches": {
                "saved:Missing": "test",
                "Library": "ok",
                "Queue": "bad\0",
                "History": False,
            },
        }
        s = validate(raw)
        self.assertEqual(s["history_days"], 0)
        self.assertEqual(s["view_searches"], {"Library": "ok"})
        self.assertEqual(validate(dict(raw, remember_searches=False))["view_searches"], {})
        self.assertFalse(expire_history(s, NOW + 100000 * DAY))

    def test_fields_are_scanned_for_podcasts_and_refreshed_in_old_caches(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            src = str(root / "episode.mp3")
            shutil.copyfile(DEMO, src)
            tags = ID3(src)
            tags.add(TCOM(encoding=3, text=["Résumé"]))
            tags.add(PCST(value=1))
            tags.add(TGID(encoding=3, text=["episode-7"]))
            tags.add(WFED(url="https://invalid.test/feed"))
            tags.save(src)
            cache = TagCache(root / "index")
            try:
                info = cache.read(src)
                self.assertEqual(info["composer"], "Résumé")
                self.assertEqual(info["codec"], "MP3")
                self.assertIs(info["lossless"], False)
                self.assertEqual(info["filesize"], Path(src).stat().st_size)
                self.assertTrue(info["podcast"])
                self.assertEqual(info["podcastid"], "episode-7")
                self.assertEqual(info["podcasturl"], "https://invalid.test/feed")
                cache.flush()
                legacy = info.copy()
                del legacy["filesize"]
                cache.db.execute(
                    "UPDATE tags SET data=?", (json.dumps({"version": 5, "tags": legacy}),)
                )
                self.assertEqual(cache.read(src), info)
            finally:
                cache.close()

    def test_codec_identifies_container_audio_and_vorbis_comments(self):
        with tempfile.TemporaryDirectory() as folder:
            for codec, ext, name, lossless in (
                ("alac", "m4a", "ALAC", True),
                ("aac", "m4a", "AAC", False),
                ("flac", "flac", "FLAC", True),
            ):
                src = str(Path(folder) / f"{codec}.{ext}")
                subprocess.run(
                    [
                        "ffmpeg",
                        "-v",
                        "error",
                        "-nostdin",
                        "-f",
                        "lavfi",
                        "-i",
                        "sine=duration=0.1",
                        "-c:a",
                        codec,
                        "-metadata",
                        "composer=Test",
                        src,
                    ],
                    check=True,
                )
                info = metadata(src)
                self.assertEqual(
                    (info["codec"], info["lossless"], info["composer"]), (name, lossless, "Test")
                )
        with patch("library_meta.os.path.getsize") as size:
            self.assertNotIn("codec", metadata("https://example.test/stream"))
            size.assert_not_called()

    def test_extended_queries_sort_and_distinguish_unknown_from_lossy(self):
        lookup = {
            "/Music/A/1": {"codec": "ALAC", "filesize": 2**35, "lossless": True, "composer": "Zoë"},
            "/Music/B/2": {
                "codec": "MP3",
                "filesize": 700,
                "lossless": False,
                "podcast": "Test",
                "podcastid": "42",
            },
            "/Music/B/3": {},
        }

        def query(field, op, value=""):
            spec = smart.view(smart.group(smart.rule(field, op, value)), sort="filesize")
            self.assertTrue(smart.valid_view(spec))
            return smart.evaluate(spec, list(lookup), range(3), lookup, defaults(), NOW)

        self.assertEqual(query("lossless", "yes"), [0])
        self.assertEqual(query("lossless", "no"), [1])
        self.assertEqual(query("lossless", "empty"), [2])
        self.assertEqual(query("composer", "eq", "Zoe"), [0])
        self.assertEqual(query("codec", "eq", "alac"), [0])
        self.assertEqual(query("location", "prefix", "/Music/B"), [2, 1])
        self.assertEqual(query("podcastid", "eq", "42"), [1])
        self.assertEqual(query("filesize", "ge", "32 GiB"), [0])
        self.assertEqual(query("filesize", "eq", str(2**35)), [0])
        self.assertEqual(query("filesize", "lt", "1 KB"), [1])
        with self.assertRaises(ValueError):
            smart.argument("filesize", "eq", "-2 MB")

    def test_unrelated_albums_and_untagged_folders_never_merge(self):
        srcs = ["/one/one", "/two/two", "/three/three", "/four/four", "https://example.test"]
        lookup = {src: {"artist": "", "album": ""} for src in srcs}
        for i in range(2):
            lookup[srcs[i]].update(album="Same", albumartist=str(i))
        self.assertEqual(len(albums(srcs, lookup, "Unknown")), 4)


class LibraryWindows(WindowCase):
    def test_queries_survive_restart_independently_for_saved_views_and_playlists(self):
        w = self.w
        options = LibraryOptions(w)
        options.remember.setChecked(True)
        options.accept()
        w.search.setText("queue text")
        spec = smart.view(smart.group(smart.rule("codec", "eq", "mp3")))
        w.s["smart_views"].update(Music=spec, Other=spec)
        w.switch("Library")
        w.search.setText("Library text")
        for key in ("Music", "Other"):
            w.library_bar.picker.use(("saved", key))
            self.assertEqual(w.search.text(), "")
            w.search.setText(key + " text")
        w.name_playlist("One", [DEMO])
        w.search.setText("First")
        w.name_playlist("Two", [DEMO])
        w.search.setText("Second")
        w.select_playlist("One")
        w.name_playlist("Renamed", rename=True)
        self.assertEqual(w.search.text(), "First")
        w = self.reopen()
        self.assertEqual(w.search.text(), "queue text")
        w.switch("Library")
        self.assertEqual(w.search.text(), "Library text")
        for key in ("Music", "Other"):
            w.library_bar.picker.use(("saved", key))
            self.assertEqual(w.search.text(), key + " text")
        w.select_playlist("Two")
        self.assertEqual(w.search.text(), "Second")
        w.delete_playlist("Two")
        self.assertEqual(w.search.text(), "First")
        self.assertNotIn("playlist:Two", w.s["view_searches"])
        options = LibraryOptions(w)
        options.remember.setChecked(False)
        options.accept()
        w.switch("Library")
        self.assertFalse(w.search.text() or w.s["view_searches"])

    def test_title_editor_preview_error_reset_and_playback_surfaces(self):
        w = self.w
        opts = LibraryOptions(w)
        opts.pattern.setText("• %title%")
        self.assertEqual(opts.empty.full, "• 01 - Example")
        opts.accept()
        self.assertEqual(w.title.full, "• " + w.info()["title"])
        self.assertEqual(w.entry_title(0), w.title.full)
        self.assertEqual(w.table.model().index(0, 1).data(), w.title.full)
        self.assertEqual(w.now_info()["title"], w.info()["title"])
        for skin in (MODERN, self.classic_skin()):
            w.set_skin(skin)
            self.assertIn(w.title.full, w.desk.title)
            self.assertEqual(w.desk.panels["playlist"].row_title(0, DEMO, w.info()), w.title.full)
        opts = LibraryOptions(w)
        opts.pattern.setText("abc %bad%")
        self.assertFalse(opts.save.isEnabled())
        self.assertIn("5", opts.error.text())
        opts.accept()
        self.assertEqual(w.s["title_pattern"], "• %title%")
        next(b for b in opts.findChildren(QPushButton) if b.text() == w.t("Reset")).click()
        opts.accept()
        self.assertEqual(w.title.full, w.info()["title"])
        self.assertEqual(w.s["title_pattern"], "")

    def test_live_expiry_persists_without_affecting_ratings_counts_or_queue(self):
        w = self.w
        w.s.update(
            history=["old", DEMO],
            history_dates={"old": NOW - DAY * 2, DEMO: NOW},
            ratings={"old": 4},
            statistics={"old": {"plays": 9}},
        )
        w.switch("History")
        options = LibraryOptions(w)
        options.days.setValue(1)
        with patch("listening.time", return_value=NOW):
            options.accept()
        self.assertEqual(w.s["history"], [DEMO])
        self.assertTrue(w.library_bar.expiry.isActive())
        with patch("listening.time", return_value=NOW + DAY + 1):
            w.library_bar.expire()
        self.assertFalse(w.visible or w.s["history_dates"])
        self.assertEqual(w.queue, [DEMO])
        w = self.reopen()
        self.assertEqual(w.s["history_days"], 1)
        self.assertEqual(w.s["ratings"], {"old": 4})
        self.assertEqual(w.s["statistics"]["old"]["plays"], 9)

    def test_repeat_play_updates_timestamp_and_removal_clears_it(self):
        w = self.w
        w.s["history"] = [DEMO]
        w.s["history_dates"] = {DEMO: NOW - DAY * 100}
        w.start(0)
        wait_for(lambda: w.s["history_dates"].get(DEMO, 0) > NOW - DAY * 100)
        self.assertEqual(w.s["history"], [DEMO])
        w.switch("History")
        w.remove([0])
        self.assertFalse(w.s["history_dates"])
        self.assertEqual(w.engine.state, "Playing")

    def test_rule_editor_lossless_condition_retains_unknown_state(self):
        w = self.w
        spec = smart.view(smart.group(smart.rule("lossless", "no", "")))
        dialog = SmartEditor(w, "Lossy", spec)
        row = dialog.groups[0].rows[0]
        self.assertFalse(row.value.isEnabled())
        dialog.accept()
        self.assertEqual(dialog.result_view, ("Lossy", spec))
        w.s["smart_views"]["Lossy"] = spec
        w.switch("Library")
        w.library_bar.picker.use(("saved", "Lossy"))
        self.assertEqual(w.visible, [0])

    def test_gallery_artwork_codec_disc_order_refinement_and_queue(self):
        w = self.w
        rows = [str(self.root / f"{n}.mp3") for n in range(4)]
        art = QImage(10, 10, QImage.Format.Format_RGB32)
        art.fill(Qt.GlobalColor.red)
        self.assertTrue(art.save(str(self.root / "cover.png")))
        for i, (src, disc, track) in enumerate(zip(rows, [2, 1, 1, 1], [1, 10, 2, 1], strict=True)):
            shutil.copyfile(DEMO, src)
            w.lookup[src] = dict(
                w.info(),
                title=f"Part {i}",
                artist=f"Guest {i}",
                albumartist="A" if i < 3 else "B",
                album="Collection",
                tracknumber=f"{track}/12",
                discnumber=str(disc),
                codec="FLAC" if i < 3 else "MP3",
            )
        w.s["library"] = rows
        w.switch("Library")
        w.search.setText("Collection")
        b = AlbumBrowser(w)
        b.show()
        wait_for(lambda: rows[2] in b.sleeves.cache)
        self.assertFalse(b.sleeves.cache[rows[2]].isNull())
        self.assertEqual(len(b.matches), 2)
        b.search.setText("flac")
        self.assertEqual(len(b.matches), 1)
        self.assertEqual(b.tracks.sources, [rows[2], rows[1], rows[0]])
        b.refine.setText("Part 1")
        self.assertEqual(b.tracks.sources, [rows[1]])
        b.refine.clear()
        self.assertEqual(b.search.text(), "flac")
        self.assertEqual(w.search.text(), "Collection")
        self.assertEqual(w.queue, [DEMO])
        b.add.click()
        self.assertEqual(w.queue, [DEMO, rows[2], rows[1], rows[0]])
        self.assertEqual(w.s["library"], rows)

    def test_album_grid_only_reads_visible_covers_and_updates_on_changed_results(self):
        w = self.w
        rows = [str(self.root / f"{i}.mp3") for i in range(400)]
        for i, src in enumerate(rows):
            w.lookup[src] = dict(w.info(), album=f"Album {i}")
        w.s["library"] = rows
        w.switch("Library")
        with patch("widgets.cover", return_value=None) as cover:
            b = AlbumBrowser(w)
            b.show()
            wait_for(lambda: len(b.sleeves.cache) >= 1)
            QTest.qWait(70)
            self.assertLess(cover.call_count, 100)
            b.search.setText("not present")
            self.assertFalse(b.play_button.isEnabled() or b.add.isEnabled())
            b.search.clear()
            w.s["library"] = [DEMO]
            w.refresh()
            self.assertEqual(b.tracks.sources, [DEMO])
            b.play_button.click()
            wait_for(lambda: w.engine.state == "Playing")
            self.assertEqual(w.queue, [DEMO])
