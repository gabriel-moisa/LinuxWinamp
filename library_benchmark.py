#!/usr/bin/python3
"""Exercise a real window, index, search, sort, snapshot and catalog reload."""

import resource
import unittest
from time import perf_counter

from state import StateStore
from test_linxamp import WindowCase, wait_for


class LargeLibrary(WindowCase):
    def test_library(self):
        count = 100_001
        w = self.w
        start = perf_counter()
        rows = []
        for i in range(count):
            src = f"/sample/{i:06}.flac"
            rows.append(src)
            w.lookup[src] = {
                "title": f"Song {i:06}",
                "album": f"Album {i // 12}",
                "artist": f"Artist {i % 500}",
                "length": 120,
                "fmt": "FLAC",
            }
        w.s["library"] = rows
        w.library_paths = set(rows)
        w.queue[:] = rows
        w.refresh()
        self.assertEqual(w.table.model().rowCount(), count)
        indexed = perf_counter()
        w.search.setText("Song 09999")
        wait_for(lambda: w.table.model().rowCount() == 10, timeout=30000)
        searched = perf_counter()
        w.search.clear()
        w.sort(1)
        w.sort(1)
        self.assertEqual(w.table.model().index(0, 1).data(), "Song 100000")
        sorted_at = perf_counter()
        w.save()
        self.assertEqual(StateStore(w.config).load()["library"], rows)
        print(
            f"rows={count} index={indexed - start:.3f}s search={searched - indexed:.3f}s sort={sorted_at - searched:.3f}s save_reload={perf_counter() - sorted_at:.3f}s peak_kib={resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}"
        )


if __name__ == "__main__":
    unittest.main()
