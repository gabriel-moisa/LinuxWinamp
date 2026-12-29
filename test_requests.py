"""Temporary playback requests, by playlist occurrence, with a silent audio sink."""

import random
import shutil
import unittest
from unittest.mock import patch

from media import DEMO
from playback_order import PlaybackRequests, ShuffleOrder
from test_linuxwinamp import WindowCase, wait_for


class TestRequestOrder(unittest.TestCase):
    def test_toggle_move_remove_and_clear_by_occurrence(self):
        rows = ["a", "b", "b", "c"]
        requests = PlaybackRequests(rows)
        requests.toggle([2, 0, 3, 0, -1, 4])
        self.assertEqual(requests.pending, [2, 0, 3])
        self.assertEqual([requests.number(i) for i in range(4)], [2, 0, 1, 3])
        self.assertFalse(requests.move(0, -1))
        self.assertFalse(requests.move(2, 1))
        self.assertTrue(requests.move(2, -1))
        self.assertEqual(requests.number(3), 2)
        requests.toggle([1, 2])
        self.assertEqual(requests.pending, [3, 0, 1])
        requests.remove([0])
        self.assertEqual(requests.pending, [3, 1])
        self.assertEqual(requests.number(1), 2)
        requests.clear()
        self.assertFalse(requests.pending)
        self.assertEqual(requests.number(1), 0)
        self.assertEqual(rows, ["a", "b", "b", "c"])

    def test_replacement_retains_only_unambiguous_occurrences_when_enabled(self):
        before = ["a", "b", "b", "c", "c", "d", "e"]
        after = ["b", "c", "a", "e", "b", "e"]
        for keep in (False, True):
            requests = PlaybackRequests(before)
            requests.toggle([1, 2, 0, 3, 5, 6])
            self.assertEqual(requests.next(0, False, None), 1)
            requests.replace(before, after, keep)
            self.assertEqual(requests.pending, [4, 2] if keep else [])
            requests.clear()
            self.assertFalse(requests.interrupts(3))

    def test_saved_successor_follows_reorder_and_deletion(self):
        rows = list("ABCDE")
        requests = PlaybackRequests(rows)
        requests.toggle([4, 3])
        self.assertEqual(requests.next(0, False, None), 4)
        rows[:] = list("AECBD")
        requests.remap({0: 0, 1: 3, 2: 2, 3: 4, 4: 1})
        self.assertEqual(requests.pending, [4])
        self.assertEqual(requests.next(1, False, None), 4)
        self.assertEqual(requests.next(4, False, None), 3)
        self.assertIsNone(requests.next(3, False, None))

        requests.toggle([4])
        self.assertEqual(requests.next(0, False, None), 4)
        del rows[1:3]
        requests.remap({0: 0, 3: 1, 4: 2})
        self.assertEqual(requests.next(2, False, None), 1)
        self.assertIsNone(requests.next(1, False, None))

    def test_request_can_be_the_successor_or_follow_the_last_row(self):
        requests = PlaybackRequests(list("ABC"))
        requests.toggle([1, 2])
        self.assertEqual(requests.next(0, False, None), 1)
        self.assertEqual(requests.next(1, False, None), 2)
        self.assertIsNone(requests.next(2, False, None))
        requests.toggle([0])
        self.assertEqual(requests.next(2, False, None), 0)
        self.assertIsNone(requests.next(0, False, None))
        requests.toggle([0])
        self.assertEqual(requests.next(2, True, None), 0)
        self.assertEqual(requests.next(0, True, None), 1)

    def test_shuffle_preserves_successor_and_reversible_history(self):
        for seed in range(20):
            rows = list(range(9))
            baseline = ShuffleOrder(random.Random(seed))
            expected = [0]
            for _ in rows[1:]:
                expected.append(baseline.next(expected[-1], len(rows), False))
            shuffle = ShuffleOrder(random.Random(seed))
            requests = PlaybackRequests(rows)
            chosen = [expected[6], expected[3]]
            requests.toggle(chosen)
            sequence = [0]
            for _ in rows[1:]:
                sequence.append(requests.next(sequence[-1], False, shuffle))
            self.assertIsNone(requests.next(sequence[-1], False, shuffle))
            self.assertEqual(sequence, [0, *chosen, *(i for i in expected[1:] if i not in chosen)])
            for i in range(len(sequence) - 1, 0, -1):
                self.assertEqual(shuffle.previous(sequence[i]), sequence[i - 1])
            for i in range(len(sequence) - 1):
                self.assertEqual(requests.next(sequence[i], False, shuffle), sequence[i + 1])

    def test_shuffle_handles_appended_tracks_removed_successor_and_play_next(self):
        rows = list("ABCDE")
        baseline = ShuffleOrder(random.Random(4))
        first = baseline.next(0, 5, False)
        second = baseline.next(first, 5, False)
        chosen = baseline.next(second, 5, False)
        for delete in (True, False):
            queue = rows.copy()
            order = ShuffleOrder(random.Random(4))
            requests = PlaybackRequests(queue)
            requests.toggle([chosen])
            self.assertEqual(requests.next(0, False, order), chosen)
            if delete:
                del queue[first]
                positions = {i: queue.index(src) for i, src in enumerate(rows) if i != first}
                requests.remap(positions)
                order.remap(positions)
                self.assertEqual(requests.next(positions[chosen], False, order), positions[second])
            else:
                queue.extend("FGH")
                order.appended(5, 3)
                self.assertEqual(requests.next(chosen, False, order), first)
                order.prioritize([6])
                requests.toggle([5])
                self.assertEqual(requests.next(first, False, order), 5)
                self.assertEqual(requests.next(5, False, order), 6)


class TestRequestPlayback(WindowCase):
    def setUp(self):
        super().setUp()
        self.w.queue[:] = [DEMO] * 4
        self.w.s.update(repeat="None", shuffle=False, fade=0)
        self.w.refresh()

    def test_move_insert_and_remove_remap_requests_and_the_return_point(self):
        w = self.w
        w.play()
        w.requests.toggle([3, 1])
        w.reorder([0, 3, 1, 2])
        self.assertEqual(w.requests.pending, [1, 2])
        w.switch("Library")
        w.enqueue([0], next_up=True)
        self.assertEqual(w.requests.pending, [2, 3])
        w.step(1)
        self.assertEqual(w.index, 2)
        deck = w.engine.current
        w.remove([1, 3], queue=True)
        self.assertEqual(w.index, 1)
        self.assertIs(w.engine.current, deck)
        self.assertFalse(w.requests.pending)
        w.finish()
        self.assertEqual(w.index, 2)

    def test_shuffle_after_deleting_the_saved_draw(self):
        w = self.w
        w.option("shuffle", True)
        w.shuffle_order = ShuffleOrder(random.Random(11))
        normal = ShuffleOrder(random.Random(11))
        saved = normal.next(0, 4, False)
        fallback = normal.next(saved, 4, False)
        requested = normal.next(fallback, 4, False)
        w.requests.toggle([requested])
        w.finish()
        self.assertEqual(w.index, requested)
        w.remove([saved])
        w.finish()
        self.assertEqual(w.index, fallback - (saved < fallback))
        w.step(-1)
        self.assertEqual(w.index, requested - (saved < requested))

    def test_play_rows_replaces_by_occurrence_and_consumes_only_the_starting_row(self):
        w = self.w
        other = shutil.copyfile(DEMO, self.root / "other.mp3")
        w.queue[:] = [DEMO, str(other), DEMO, "missing"]
        rows = [str(other), DEMO, DEMO]
        w.s["request_keep"] = True
        w.requests.toggle([1, 2, 3])
        w.play_rows(rows, 0)
        self.assertEqual(w.requests.pending, [2])
        w.step(1)
        self.assertEqual(w.index, 2)
        w.finish()
        self.assertEqual(w.index, 1)
        w.s["request_keep"] = False
        w.requests.toggle([1, 2])
        w.play_rows(rows, 0)
        self.assertFalse(w.requests.pending)

    def test_scanner_waits_for_last_batch_and_stop_cancels_the_new_handoff(self):
        w = self.w
        early = str(shutil.copyfile(DEMO, self.root / "early.mp3"))
        late = str(shutil.copyfile(DEMO, self.root / "late.mp3"))
        filler = str(shutil.copyfile(DEMO, self.root / "filler.mp3"))
        w.queue[:] = [DEMO, late, early, "missing"]
        w.s["request_keep"] = True
        w.requests.toggle([0, 1, 2, 3])
        rows = [DEMO, early] + [filler] * 260 + [DEMO, late]
        w.add(rows, replace=True)
        wait_for(lambda: not w.workers)
        self.assertEqual(w.queue, rows)
        self.assertEqual(w.requests.pending, [len(rows) - 1, 1])
        w.step(1)
        w.engine.stop()
        w.requests.clear()
        w.step(1, keep=True)
        self.assertEqual(w.index, 0)
        w.s["request_keep"] = False
        w.requests.toggle([1])
        w.add([DEMO, early], replace=True)
        wait_for(lambda: not w.workers)
        self.assertFalse(w.requests.pending)

    def test_scanner_autoplay_consumes_the_retained_starting_occurrence(self):
        w = self.w
        other = str(shutil.copyfile(DEMO, self.root / "other.mp3"))
        w.queue[:] = [other, DEMO]
        w.s["request_keep"] = True
        w.requests.toggle([1, 0])
        w.add([DEMO, other], autoplay=True, replace=True)
        wait_for(lambda: not w.workers and w.engine.position > 0.05)
        self.assertEqual(w.requests.pending, [1])

    def test_natural_end_returns_to_saved_row_and_skips_played_requests(self):
        w = self.w
        w.play()
        w.requests.toggle([2])
        for index in (2, 1, 3, None):
            wait_for(lambda: w.engine.position > 0.05 and w.engine.duration > 1)
            w.engine.seek(w.engine.duration - 0.2)
            if index is None:
                wait_for(lambda: w.engine.state == "Stopped")
            else:
                wait_for(lambda index=index: w.index == index)
                self.assertFalse(w.requests.pending)
        self.assertEqual(w.index, 3)
        self.assertEqual(w.queue, [DEMO] * 4)

    def test_manual_next_pause_clear_and_stop_have_distinct_effects(self):
        w = self.w
        w.play()
        w.toggle()
        w.requests.toggle([2, 3])
        w.step(1, keep=True)
        self.assertEqual((w.index, w.engine.state), (2, "Paused"))
        deck = w.engine.current
        w.requests.clear()
        self.assertIs(w.engine.current, deck)
        w.step(1, keep=True)
        self.assertEqual((w.index, w.engine.state), (1, "Paused"))
        w.start(0)
        w.requests.toggle([2, 1])
        w.step(1)
        w.engine.stop()
        self.assertEqual(w.requests.pending, [1])
        w.requests.clear()
        w.step(1, keep=True)
        self.assertEqual((w.index, w.engine.state), (3, "Stopped"))

    def test_explicit_play_consumes_exact_requested_row_and_cancels_return(self):
        w = self.w
        w.requests.toggle([3, 2])
        w.step(1)
        w.start(2)
        self.assertFalse(w.requests.pending)
        w.step(1)
        self.assertEqual(w.index, 3)

    def test_play_after_stopped_next_preserves_return_and_previous_consumes_a_match(self):
        w = self.w
        w.requests.toggle([2])
        w.step(1, keep=True)
        self.assertEqual((w.index, w.engine.state), (2, "Stopped"))
        w.play()
        w.finish()
        self.assertEqual(w.index, 1)
        w.requests.toggle([0])
        w.step(-1)
        self.assertEqual(w.index, 0)
        self.assertFalse(w.requests.pending)

    def test_repeat_track_and_stop_after_preserve_pending_choices(self):
        w = self.w
        w.requests.toggle([2, 3])
        w.option("repeat", "Track")
        w.finish()
        self.assertEqual((w.index, w.requests.pending), (0, [2, 3]))
        w.step(1)
        self.assertEqual((w.index, w.requests.pending), (2, [3]))
        w.option("repeat", "Playlist")
        w.stop_later()
        wait_for(lambda: w.engine.position > 0.05 and w.engine.duration > 1)
        w.engine.seek(w.engine.duration - 0.2)
        wait_for(lambda: w.engine.state == "Stopped")
        self.assertEqual((w.index, w.requests.pending), (2, [3]))
        w.finish()
        self.assertEqual(w.index, 3)
        w.finish()
        self.assertEqual(w.index, 0)

    def test_failed_requested_start_resumes_the_saved_row_once(self):
        w = self.w
        w.queue[2] = str(self.root / "missing.mp3")
        w.requests.toggle([2])
        failures = []
        w.engine.unplayable.connect(failures.append)
        with patch.object(w, "error") as warning:
            w.finish()
            wait_for(lambda: w.index == 1 and w.engine.position > 0.05)
            self.assertEqual(len(failures), 1)
            w.finish()
            self.assertEqual(w.index, 3)
            warning.assert_not_called()
        self.assertFalse(w.requests.pending)

    def test_crossfade_does_not_skip_or_preempt_requests(self):
        w = self.w
        w.s["fade"] = 2
        w.play()
        w.requests.toggle([2])
        for current in (0, 2, 1):
            self.assertEqual(w.index, current)
            w.progress(11, 12)
            self.assertEqual(w.index, current)
            self.assertIsNone(w.engine.outgoing)
            w.finish()
        self.assertEqual(w.index, 3)
