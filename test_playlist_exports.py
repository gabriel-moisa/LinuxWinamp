"""Per-occurrence titles in explicit exports and player-owned M3U8 copies."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

from PyQt6.QtWidgets import QFileDialog

from media import DEMO
from playlists import PlaylistWriter, export_list, read_playlist
from state import PlaylistCopies
from test_linuxwinamp import WindowCase, wait_for

URL = "https://example.org/station?channel=2&name=radio"


class TestPlaylistExports(unittest.TestCase):
    def test_title_overrides_keep_tags_duration_order_and_match_source(self):
        rows = [DEMO, URL, DEMO, URL]
        titles = {
            "0": [DEMO, "A & B <live>\n#EXT-X-STREAM-INF"],
            "1": [URL, "Stația A"],
            "2": [URL, "Stale title"],
        }
        local = {"title": "Original", "artist": "Artist", "album": "Album", "length": 9.5}
        with tempfile.TemporaryDirectory() as directory:
            for kind in ("xspf", "m3u8", "m3u", "pls"):
                with self.subTest(kind=kind):
                    path = Path(directory) / f"mix.{kind}"
                    export_list(
                        path, rows, {DEMO: local}, station_names={URL: "Radio"}, titles=titles
                    )
                    text = path.read_text()
                    self.assertNotIn("Stale title", text)
                    self.assertNotIn("\n#EXT-X-STREAM-INF", text)
                    self.assertEqual(list(read_playlist(path)), rows)
                    if kind == "xspf":
                        tracks = ET.parse(path).findall(".//{*}track")
                        self.assertEqual(
                            [track.findtext("{*}title") for track in tracks],
                            ["A & B <live> #EXT-X-STREAM-INF", "Stația A", "Original", "Radio"],
                        )
                        self.assertEqual(tracks[0].findtext("{*}creator"), "Artist")
                        self.assertEqual(tracks[0].findtext("{*}album"), "Album")
                        self.assertEqual(tracks[0].findtext("{*}duration"), "9500")
                    elif kind == "pls":
                        self.assertIn("Title1=Artist - A & B <live>", text)
                        self.assertIn("Length1=10", text)
                        self.assertIn("Title2=Stația A", text)
                        self.assertIn("Title3=Artist - Original", text)
                        self.assertIn("Title4=Radio", text)
                    else:
                        self.assertIn("#EXTINF:10,Artist - A & B <live>", text)
                        self.assertIn("#EXTINF:-1,Stația A", text)
                        self.assertIn("#EXTINF:10,Artist - Original", text)
                        self.assertIn("#EXTINF:-1,Radio", text)
        self.assertEqual(local["title"], "Original")

    def test_worker_freezes_the_original_sparse_map_before_starting(self):
        titles = {"1": [URL, "Second copy"]}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "radio.m3u8"
            writer = PlaylistWriter(path, [URL, URL], {}, {URL: "Global"}, titles=titles)
            titles["1"][1] = "Later edit"
            titles.clear()
            writer.start()
            self.assertTrue(writer.wait(3000))
            self.assertEqual(writer.error, "")
            self.assertEqual(
                path.read_text().splitlines(),
                ["#EXTM3U", "#EXTINF:-1,Global", URL, "#EXTINF:-1,Second copy", URL],
            )


class TestManagedTitles(WindowCase):
    def test_explicit_export_resolves_queue_and_named_titles_independently(self):
        w = self.w
        w.queue[:] = [DEMO, DEMO]
        w.name_playlist("One", [DEMO, DEMO])
        w.s["entry_titles"]["One"] = {"0": [DEMO, "Named only"]}
        w.s["entry_titles"][""] = {"1": [DEMO, "Queue only"]}
        for queue in (False, True):
            path = self.root / f"export-{queue}.m3u8"
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(path), "")):
                w.export(queue=queue)
                wait_for(lambda: not w.export_job)
            self.assertEqual(list(read_playlist(path)), w.queue)
            self.assertEqual("Queue only" in path.read_text(), queue)
            self.assertEqual("Named only" in path.read_text(), not queue)

    def test_change_clear_and_restart_update_only_affected_managed_files(self):
        w = self.w
        w.s["station_names"][URL] = "Global"
        rows = [DEMO, URL, URL]
        w.name_playlist("One", rows)
        w.name_playlist("Two", rows)
        w.s["entry_titles"]["One"] = {"1": [URL, "Intro"]}
        w.save()
        one, two = (self.root / "Music" / f"{name}.m3u8" for name in ("One", "Two"))
        self.assertEqual(one.read_text().count("#EXTINF:-1,Intro"), 1)
        self.assertEqual(two.read_text().count("#EXTINF:-1,Global"), 2)
        original = one.stat(), two.stat()
        w = self.reopen()
        w.s["entry_titles"][""] = {"0": [DEMO, "Queue only"]}
        w.save()
        self.assertTrue(os.path.samestat(original[0], one.stat()))
        self.assertTrue(os.path.samestat(original[1], two.stat()))
        w.s["entry_titles"]["One"]["1"][1] = "Edited"
        w.save()
        self.assertIn("#EXTINF:-1,Edited", one.read_text())
        self.assertTrue(os.path.samestat(original[1], two.stat()))
        w.s["entry_titles"].pop("One")
        w.save()
        self.assertEqual(one.read_text().count("#EXTINF:-1,Global"), 2)
        self.assertEqual(list(read_playlist(one)), rows)
        self.assertEqual(w.s["station_names"][URL], "Global")

    def test_custom_labels_mask_station_changes_and_protect_external_edits(self):
        w = self.w
        w.s["station_names"][URL] = "Global"
        w.name_playlist("One", [URL])
        w.s["entry_titles"]["One"] = {"0": [URL, "Custom"]}
        w.save()
        path = self.root / "Music" / "One.m3u8"
        self.assertIn("Custom", path.read_text())
        path.write_text("Personal file")
        w.s["station_names"][URL] = "New global title"
        w.save()
        copy = path.with_name("One (2).m3u8")
        self.assertFalse(copy.exists())
        w.s["entry_titles"]["One"]["0"][1] = "Edited"
        w.save()
        self.assertIn("#EXTINF:-1,Edited", copy.read_text())
        self.assertEqual(path.read_text(), "Personal file")

    def test_existing_unmanaged_list_does_not_export_on_startup_or_title_edit(self):
        playlists = {"Legacy": [DEMO]}
        titles = {"Legacy": {"0": [DEMO, "Custom"]}}
        copies = PlaylistCopies(self.root / "state.json", playlists, {}, titles)
        with patch("state.write_playlist_copy") as write:
            copies.write(playlists, {}, titles)
            copies.write(playlists, {}, {})
            write.assert_not_called()
        self.assertFalse((self.root / "Music").exists())
