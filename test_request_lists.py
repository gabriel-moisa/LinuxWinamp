"""Saved playback requests remain independent of live row numbers and audio state."""

import json
import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from media import DEMO
from playback_order import PlaybackRequests, ShuffleOrder
from state import StateStore, snapshot, validate
from test_linuxwinamp import WindowCase


class TestRequestLists(unittest.TestCase):
    def test_preview_follows_occurrences_in_request_order_without_changing_live_requests(self):
        requests = PlaybackRequests(list("ABCBD"))
        requests.set_pending([3, 0, 1, 4])
        saved = requests.snapshot()
        self.assertEqual(saved, [["B", 1, 2], ["A", 0, 1], ["B", 0, 2], ["D", 0, 1]])
        live = PlaybackRequests(list("BDBA"))
        live.set_pending([0])
        self.assertEqual(live.resolve(saved), [2, 3, 0, 1])
        self.assertEqual(live.pending, [0])
        self.assertEqual(live.number(0), 1)
        self.assertEqual(live.queue, list("BDBA"))
        live.set_pending(live.resolve(saved))
        self.assertEqual([live.number(i) for i in range(4)], [3, 4, 1, 2])
        requests.clear()
        self.assertEqual(live.snapshot(), saved)
        saved[0][0] = "changed"
        self.assertEqual(live.snapshot()[0], ["B", 1, 2])

    def test_only_exact_counts_resolve_and_missing_rows_never_use_stale_indices(self):
        saved = [["B", 1, 2], ["missing", 0, 1], ["A", 0, 1], ["B", 0, 2], ["C", 0, 1]]
        for rows, expected in (
            ("", []),
            ("ABC", [0, 2]),
            ("BCBAB", [3, 1]),
            ("ABABC", [3, 1, 4]),
            ("AAC", [2]),
        ):
            with self.subTest(rows=rows):
                self.assertEqual(PlaybackRequests(list(rows)).resolve(saved), expected)

    def test_set_pending_filters_indices_and_preserves_played_requests_and_successor(self):
        requests = PlaybackRequests(list("ABCDE"))
        self.assertTrue(requests.set_pending([3, 0]))
        self.assertEqual(requests.next(0, False, None), 3)
        indices = [4, -1, 5, 4, None, False, "3", 1.0, [], 2]
        self.assertTrue(requests.set_pending(iter(indices)))
        self.assertEqual(requests.pending, [4, 2])
        self.assertFalse(requests.set_pending([4, 4, 2]))
        self.assertEqual(requests.next(3, False, None), 4)
        self.assertTrue(requests.set_pending([]))
        self.assertEqual(requests.next(4, False, None), 1)
        self.assertEqual(requests.next(1, False, None), 2)
        self.assertIsNone(requests.next(2, False, None))

    def test_adding_while_shuffled_preserves_return_and_previous(self):
        requests = PlaybackRequests(list("ABCDE"))
        shuffle = ShuffleOrder(random.Random(11))
        baseline = ShuffleOrder(random.Random(11))
        successor = baseline.next(0, 5, False)
        first, second = [i for i in range(1, 5) if i != successor][:2]
        requests.set_pending([first])
        self.assertEqual(requests.next(0, False, shuffle), first)
        requests.set_pending([second])
        self.assertEqual(requests.next(first, False, shuffle), second)
        self.assertEqual(requests.next(second, False, shuffle), successor)
        self.assertEqual(shuffle.previous(successor), second)
        self.assertEqual(shuffle.previous(second), first)

    def test_relink_keeps_ordinals_for_an_offline_list_and_returns_new_entries(self):
        requests = PlaybackRequests(["other"])
        original = {"Saved": [["old", 2, 3], ["other", 0, 1]]}
        updated = requests.relink(original, "old", "new")
        self.assertEqual(updated, {"Saved": [["new", 2, 3], ["other", 0, 1]]})
        updated["Saved"][1][0] = "changed"
        self.assertEqual(original, {"Saved": [["old", 2, 3], ["other", 0, 1]]})

    def test_relink_merges_both_addresses_in_live_order_and_skips_stale_entries(self):
        rows = list("BACBAB")
        requests = PlaybackRequests(rows)
        requests.set_pending([4, 0, 1, 5, 2])
        saved = {
            "Both": requests.snapshot(),
            "Destination": [["B", 1, 3]],
            "Partial": [["A", 0, 1], ["B", 3, 5], ["missing", 0, 1], ["C", 0, 1]],
            "Stale": [["A", 0, 4], ["B", 3, 3], None],
        }
        updated = requests.relink(saved, "A", "B")
        self.assertEqual(rows, list("BACBAB"))
        self.assertEqual(requests.snapshot(), saved["Both"])
        self.assertNotIn("Stale", updated)
        self.assertEqual(updated["Partial"], [["missing", 0, 1], ["C", 0, 1]])
        self.assertEqual(updated["Destination"], [["B", 2, 5]])
        rows[:] = list("BBCBBB")
        self.assertEqual(requests.resolve(updated["Both"]), [4, 0, 1, 5, 2])
        self.assertEqual(requests.resolve(updated["Destination"]), [3])

    def test_large_queue_in_reverse_order_with_interleaved_duplicates(self):
        rows = [f"/Muzică/{i % 1736}.mp3" for i in range(17360)]
        requests = PlaybackRequests(rows)
        requests.set_pending(reversed(range(len(rows))))
        saved = requests.snapshot()
        self.assertEqual(saved[0], [rows[-1], 9, 10])
        self.assertEqual(saved[-1], [rows[0], 0, 10])
        self.assertEqual(requests.resolve(saved), requests.pending)
        rows.pop()
        self.assertEqual(requests.resolve(saved), [i for i in requests.pending if i % 1736 != 1735])


class TestSavedRequestState(unittest.TestCase):
    def test_invalid_entries_and_pins_do_not_hide_valid_ones_or_seed_a_different_list(self):
        broken = [
            None,
            {},
            "str",
            ["A"],
            ["A", 0, 1, 2],
            [[], 0, 1],
            ["", 0, 1],
            ["A\0", 0, 1],
            ["\ud800", 0, 1],
            ["A", True, 2],
            ["A", 0, True],
            ["A", 1.0, 2],
            ["A", "0", 2],
            ["A", -1, 2],
            ["A", 0, 0],
            ["A", 2, 2],
        ]
        mixed = [["A", 1, 2], *broken, ["B", 0, 1], ["A", 1, 2], ["A", 0, 2]]
        self.assertEqual(PlaybackRequests(list("ABA")).resolve(mixed), [2, 1, 0])
        data = {
            "queue": [],
            "request_lists": {
                "Empty": [],
                "Broken": broken,
                "Not a list": {},
                " ": mixed,
                "Bad\0": mixed,
                "First": mixed,
                "Second": [["offline", 0, 1]],
            },
            "request_favorites": ["Broken", "Second", {}, "First", "Second", "missing"],
            "startup_requests": "Broken",
        }
        state = validate(data)
        self.assertEqual(list(state["request_lists"]), ["First", "Second"])
        self.assertEqual(state["request_lists"]["First"], [["A", 1, 2], ["B", 0, 1], ["A", 0, 2]])
        self.assertEqual(state["request_favorites"], ["Second", "First"])
        self.assertEqual(state["startup_requests"], "")
        self.assertEqual(validate(state), state)
        mixed[0].clear()
        self.assertEqual(state["request_lists"]["First"][0], ["A", 1, 2])
        for raw in (
            {"queue": []},
            {"request_lists": 1, "request_favorites": {}, "startup_requests": []},
        ):
            clean = validate(raw)
            self.assertEqual(clean["request_lists"], {})
            self.assertEqual(clean["request_favorites"], [])
            self.assertEqual(clean["startup_requests"], "")

    def test_write_reload_and_restore_owns_a_snapshot_of_every_entry(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "state.json"
            store = StateStore(path)
            state = store.load()
            name = "Muzică · 夜"
            state["queue"] = ["a", "b", "a"]
            requests = PlaybackRequests(state["queue"])
            requests.set_pending([2, 0, 1])
            state.update(
                request_lists={name: requests.snapshot()},
                request_favorites=[name],
                startup_requests=name,
            )
            previous = snapshot(state)
            state["request_lists"][name][0][0] = "changed"
            state["request_favorites"].clear()
            requests.clear()
            store.write(previous)
            reloaded = StateStore(path).load()
            self.assertEqual(reloaded["startup_requests"], name)
            self.assertEqual(reloaded["request_favorites"], [name])
            self.assertEqual(requests.resolve(reloaded["request_lists"][name]), [2, 0, 1])
            self.assertFalse(requests.pending)

    @patch("state.CATALOG_MIN", 2)
    def test_existing_catalog_is_reused_and_saved_only_stations_retain_their_names(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "state.json"
            store = StateStore(path)
            state = store.load()
            urls = ["https://example.org/" + item for item in "abc"]
            state.update(queue=urls[:2], station_names=dict(zip(urls[:2], "AB")))
            store.write(state)
            first = store.catalog_path
            self.assertNotIn(urls[0], path.read_text())
            self.assertNotIn("request_lists", json.loads(first.read_bytes()))
            state["request_lists"] = {"Radio": [[urls[0], 0, 1]]}
            store.write(state)
            self.assertEqual(store.catalog_path, first)
            state["request_lists"]["Radio"].append([urls[2], 0, 1])
            state["station_names"][urls[2]] = "C"
            store.write(state)
            self.assertEqual(store.load(), state)
            state["request_lists"].clear()
            store.write(state)
            self.assertNotIn(urls[2], store.load()["station_names"])


class TestRequestStartup(WindowCase):
    def test_seed_only_unambiguous_rows_on_each_launch_without_consuming_the_saved_copy(self):
        track = self.root / "other.mp3"
        track.write_bytes(Path(DEMO).read_bytes())
        w = self.w
        w.queue[:] = [DEMO, str(track), DEMO]
        w.requests.set_pending([2, 1, 0])
        saved = w.requests.snapshot()
        w.s.update(request_lists={"Start": saved}, startup_requests="Start")
        w.requests.clear()
        w.queue[:] = [str(track), DEMO, DEMO]
        w = self.reopen()
        self.assertEqual(w.requests.pending, [2, 0, 1])
        self.assertEqual(w.engine.state, "Stopped")
        w.requests.clear()
        w.queue.append(DEMO)
        w = self.reopen()
        self.assertEqual(w.requests.pending, [0])
        self.assertEqual(w.s["request_lists"]["Start"], saved)
        w.s["startup_requests"] = "Missing"
        w = self.reopen()
        self.assertEqual(w.s["startup_requests"], "")
        self.assertFalse(w.requests.pending)

    def test_repair_merges_favorites_and_clears_an_ambiguous_startup_reference(self):
        w = self.w
        old = str(self.root / "missing.mp3")
        w.queue[:] = [DEMO, old, DEMO, old]
        w.requests.set_pending([2, 1, 3])
        w.s.update(
            request_lists={"Keep": w.requests.snapshot(), "Stale": [[old, 0, 1]]},
            request_favorites=["Stale", "Keep"],
            startup_requests="Stale",
        )
        w.relocate(old, DEMO)
        self.assertEqual(w.requests.pending, [2, 1, 3])
        self.assertEqual(w.s["request_lists"], {"Keep": w.requests.snapshot()})
        self.assertEqual(w.s["request_favorites"], ["Keep"])
        self.assertEqual(w.s["startup_requests"], "")
        w.s["startup_requests"] = "Keep"
        w = self.reopen()
        self.assertEqual(w.requests.pending, [2, 1, 3])
        self.assertEqual(w.s["request_favorites"], ["Keep"])
