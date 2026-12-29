"""Profile data and library workflows shared by regular and Classic windows."""

import unittest
from pathlib import Path
from unittest.mock import patch

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QMenu, QMessageBox

from columns import FIELDS
from media import DEMO
from state import snapshot, validate
from test_linuxwinamp import WindowCase, wait_for


class TestLibraryState(unittest.TestCase):
    def test_ratings_require_a_valid_source_and_whole_stars(self):
        self.assertEqual(validate({"history": [DEMO], "favorites": [DEMO]})["ratings"], {})
        self.assertEqual(validate({"ratings": []})["ratings"], {})
        raw = {
            "ratings": {
                DEMO: 1,
                "second": 5,
                "": 4,
                "a\0b": 2,
                "zero": 0,
                "six": 6,
                "float": 2.0,
                "bool": True,
                "string": "4",
            }
        }
        state = validate(raw)
        saved = snapshot(state)
        state["ratings"].clear()
        self.assertEqual(saved["ratings"], {DEMO: 1, "second": 5})


class TestRatings(WindowCase):
    def test_ratings_persist_separately_from_tags_and_favorites(self):
        track = self.root / "my own copy.mp3"
        original = Path(DEMO).read_bytes()
        track.write_bytes(original)
        src = str(track)
        w = self.w
        w.add([src], replace=True)
        wait_for(lambda: not w.workers)
        w.favorite(DEMO)
        for value in (1, 3, 5):
            w.rate([src], value)
            self.assertEqual(w.s["ratings"], {src: value})
        w = self.reopen()
        self.assertEqual(w.s["ratings"], {src: 5})
        self.assertEqual(w.s["favorites"], [DEMO])
        w.rate([src], 0)
        self.assertEqual(self.reopen().s["ratings"], {})
        self.assertEqual(track.read_bytes(), original)
        self.assertEqual(self.w.s["favorites"], [DEMO])

    def test_stars_follow_selected_occurrences_and_playback_when_sorting(self):
        w = self.w
        other = "https://radio.example/second"
        w.queue[:] = [DEMO, other, DEMO]
        w.s["columns"] = ["title", "rating"]
        w.refresh()
        col = FIELDS.index("rating")
        self.assertTrue(w.table.isColumnHidden(col))
        w.start(2)
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current
        w.select_rows([2])
        w.rate([DEMO], 3)
        self.assertEqual(w.selected(), [2])
        self.assertFalse(w.table.isColumnHidden(col))
        model = w.table.model()
        self.assertEqual([model.index(i, col).data() for i in range(3)], ["★★★", "—", "★★★"])
        self.assertIn("3/5", model.index(0, col).data(Qt.ItemDataRole.AccessibleTextRole))
        self.assertEqual(model.index(1, col).data(Qt.ItemDataRole.ToolTipRole), "Unrated")
        w.sort(col)
        self.assertEqual(w.queue, [other, DEMO, DEMO])
        self.assertEqual((w.index, w.selected()), (2, [2]))
        w.sort(col)
        self.assertEqual(w.queue, [DEMO, DEMO, other])
        self.assertEqual((w.index, w.selected()), (1, [1]))
        self.assertIs(w.engine.current, deck)
        w.name_playlist("Test", [DEMO, other])
        self.assertEqual(model.index(0, col).data(), "★★★")
        w.switch("Library")
        self.assertEqual(model.index(0, col).data(), "★★★")
        w.rate([DEMO], 0)
        self.assertTrue(w.table.isColumnHidden(col))
        self.assertEqual(w.engine.state, "Playing")

    def test_rating_commands_use_the_captured_tracks_in_both_editors(self):
        w = self.w
        other = "https://radio.example/second"
        w.queue[:] = [DEMO, other, DEMO]
        w.refresh()
        w.rate([other], 1)
        w.table.selectAll()
        with patch.object(w, "exec_menu") as show:
            w.row_menu()
        menu = show.call_args.args[0]
        rating = next(action.menu() for action in menu.actions() if action.text() == "Rating")
        self.assertFalse(any(action.isChecked() for action in rating.actions()))
        w.switch("Library")
        rating.popup(w.mapToGlobal(w.rect().center()))
        QTest.mouseClick(
            rating,
            Qt.MouseButton.LeftButton,
            pos=rating.actionGeometry(rating.actions()[4]).center(),
        )
        self.assertEqual(w.s["ratings"], {DEMO: 4, other: 4})
        w.set_skin(self.classic_skin())
        panel = w.desk.panels["playlist"]
        with patch.object(w, "exec_menu") as show:
            panel.row_menu(0, keyboard=True)
        menu = show.call_args.args[0]
        rating = next(action.menu() for action in menu.actions() if action.text() == "Rating")
        self.assertTrue(rating.actions()[4].isChecked())
        rating.popup(w.mapToGlobal(w.rect().center()))
        QTest.keyClick(rating, Qt.Key.Key_0)
        wait_for(lambda: DEMO not in w.s["ratings"])
        self.assertEqual(w.s["ratings"], {other: 4})
        self.assertEqual(w.s["favorites"], [])

    def test_rating_only_columns_handle_a_lazy_station_and_a_language_change(self):
        w = self.w
        src = "https://radio.example/listen"
        w.s["columns"] = ["rating"]
        w.s["station_names"][src] = "Station"
        w.name_playlist("Radio", [src])
        col = FIELDS.index("rating")
        self.assertEqual(w.table.anchor, 1)
        w.rate([src], 2)
        self.assertEqual(w.table.anchor, col)
        self.assertEqual(w.table.model().index(0, col).data(), "★★")
        w.s.update(lang="ro", hide_empty_columns=False)
        w.build()
        menu = QMenu()
        w.add_rating_menu(menu, [src])
        self.assertEqual(menu.actions()[0].text(), w.t("Rating"))
        w.rate([src], 0)
        self.assertEqual(
            w.table.model().index(0, col).data(Qt.ItemDataRole.ToolTipRole), w.t("Unrated")
        )
        self.assertNotIn(src, w.lookup.data)

    def test_relocation_keeps_rating_and_allows_cancellation_of_a_conflict(self):
        w = self.w
        old = str(self.root / "missing.mp3")
        w.queue[:] = [old, old]
        w.rate([old], 4)
        w.rate([DEMO], 2)
        with patch.object(w, "choose_rating", return_value=None):
            w.relocate(old, DEMO)
        self.assertEqual(w.queue, [old, old])
        self.assertEqual(w.s["ratings"], {old: 4, DEMO: 2})
        with patch.object(w, "choose_rating", return_value=4):
            w.relocate(old, DEMO)
        self.assertEqual(w.queue, [DEMO, DEMO])
        self.assertEqual(w.s["ratings"], {DEMO: 4})
        w.rate([DEMO], 0)
        w.rate([old], 1)
        w.queue[:] = [old]
        w.relocate(old, DEMO)
        self.assertEqual(self.reopen().s["ratings"], {DEMO: 1})

    def test_conflict_dialog_offers_both_ratings_and_defaults_to_cancel(self):
        w = self.w
        defaults = []
        for result in (None, 1, 5):

            def choose(result=result):
                dialog = self.app.activeModalWidget()
                defaults.append(dialog.standardButton(dialog.defaultButton()))
                if result is None:
                    QTest.keyClick(dialog, Qt.Key.Key_Escape)
                    return
                button = next((b for b in dialog.buttons() if f"{result}/5" in b.text()), None)
                if button:
                    button.click()
                else:
                    dialog.reject()

            QTimer.singleShot(50, choose)
            self.assertEqual(w.choose_rating(1, 5), result)
        self.assertEqual(defaults, [QMessageBox.StandardButton.Cancel] * 3)

    def test_rating_sort_preserves_hidden_rows_and_keeps_stations_lazy(self):
        w = self.w
        urls = [f"https://radio.example/{i}" for i in range(6000)]
        w.s["station_names"].update({src: f"Station {i}" for i, src in enumerate(urls)})
        w.s["station_names"][urls[1]] = "Match A"
        w.s["station_names"][urls[-2]] = "Match B"
        w.s["columns"] = ["title", "rating"]
        w.name_playlist("Stations", urls)
        w.rate([urls[1]], 5)
        w.search.setText("Match")
        wait_for(lambda: len(w.visible) == 2)
        w.sort(FIELDS.index("rating"))
        expected = urls.copy()
        expected[1], expected[-2] = expected[-2], expected[1]
        self.assertEqual(w.collection(), expected)
        self.assertTrue(set(urls).isdisjoint(w.lookup.data))
        with self.assertRaises(ValueError):
            w.rate([urls[1]], True)
        self.assertEqual(w.s["ratings"], {urls[1]: 5})
