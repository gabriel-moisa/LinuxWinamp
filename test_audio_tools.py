"""Audio tool entry points and decisions, without touching desktop audio or user files."""

from pathlib import Path
from unittest.mock import patch

from PyQt6.QtCore import QPoint, QRect
from PyQt6.QtWidgets import QMenu, QMessageBox, QPushButton

import audio_output
import batch_conversion
import modern_menus
from dialogs import PlayerDialog
from languages import LANGS
from media import DEMO, metadata
from skin import MODERN
from state import validate
from test_linuxwinamp import WindowCase, wait_for


class TestAudioTools(WindowCase):
    def setUp(self):
        super().setUp()
        self.a = self.root / "Piesă.mp3"
        self.b = self.root / "Second.mp3"
        for path in (self.a, self.b):
            path.write_bytes(Path(DEMO).read_bytes())
        self.tracks = [str(self.a), str(self.b)]
        self.w.queue[:] = self.tracks
        self.w.refresh()
        self.w.select_rows([0, 1])

    def open(self, tracks=None):
        self.w.convert_selection(tracks or self.tracks)
        self.app.processEvents()
        return self.w.batch_converter

    def test_existing_single_file_command_and_multi_selection_menus(self):
        w = self.w
        with patch.object(w, "convert_selection") as convert, patch.object(w, "scan_gain") as gain:

            def check(menu):
                actions = {a.text(): a for a in menu.actions()}
                self.assertNotIn(w.t("Convert"), actions)
                actions[w.t("Convert selection…")].trigger()
                convert.assert_called_with(self.tracks)
                submenu = actions[w.t("Scan ReplayGain")].menu()
                submenu.actions()[0].trigger()
                gain.assert_called_with(self.tracks)
                submenu.actions()[1].trigger()
                gain.assert_called_with(self.tracks, album=True)

            with patch.object(w, "menu") as menu:
                w.context_menu(QPoint(2, 2))
                m = QMenu(w)
                w.fill(m, menu.call_args.args[0])
                check(m)
                for skin in (MODERN, self.classic_skin()):
                    w.set_skin(skin)
                    panel = w.desk.panels["playlist"]
                    panel.select([0, 1])
                    panel.row_menu(1)
                    m = QMenu(w)
                    w.fill(m, menu.call_args.args[0])
                    check(m)
                    if skin == MODERN:
                        m = QMenu(w)
                        modern_menus._file(panel, m)
                        check(m)
            self.assertEqual(convert.call_count, 4)
        self.assertEqual(w.audio_tools(["https://example.invalid/radio"]), [])
        with patch.object(w, "convert") as single:
            entries = w.audio_tools(self.tracks[:1])
            self.assertEqual(entries[0][0], "Convert")
            entries[0][1]()
            single.assert_called_once_with(str(self.a))

    def test_preview_conflicts_queue_only_new_files_and_do_not_restart_playback(self):
        w = self.w
        w.start(0)
        wait_for(lambda: w.engine.position > 0)
        deck = w.engine.current
        tracks = self.tracks + [
            str(self.a),
            "https://example.invalid/radio",
            str(self.root / "missing.mp3"),
        ]
        d = self.open(tracks)
        self.assertEqual(d.folder.text(), str(self.root / "Music"))
        self.assertIs(d, self.open())
        d.pattern.setCurrentText("../escape")
        d.next.click()
        self.assertIsNone(d.job)
        self.assertEqual(d.status.text(), w.t("Invalid filename pattern"))
        d.pattern.setCurrentText("{title}")
        d.pattern.lineEdit().selectAll()
        next(b for b in d.findChildren(QPushButton) if b.text() == "{filename}").click()
        self.assertEqual(d.pattern.currentText(), "{filename}")
        d.next.click()
        wait_for(lambda: d.job is None)
        first = self.root / "Music/Piesă.flac"
        self.assertEqual(d.model.index(0, 1).data(), "~/Music/Piesă.flac")
        second = self.root / "Music/Second.flac"
        self.assertFalse(first.exists())
        self.assertEqual(d.model.rowCount(), 5)
        self.assertEqual(d.model.rows[2].error, "Duplicate destination")
        d.back.click()
        d.enqueue.setChecked(True)
        d.next.click()
        wait_for(lambda: d.job is None)
        first.parent.mkdir(exist_ok=True)
        first.write_bytes(b"keep")
        d.next.click()
        wait_for(lambda: d.complete, 8000)
        self.assertEqual(first.read_bytes(), b"keep")
        self.assertGreater(metadata(str(second))["length"], 0)
        self.assertEqual(
            [r.status for r in d.model.outcomes],
            ["skipped", "saved", "skipped", "skipped", "failed"],
        )
        wait_for(lambda: str(second) in w.queue)
        self.assertEqual(w.queue, [*self.tracks, str(second)])
        self.assertIs(w.engine.current, deck)
        self.assertEqual(w.engine.state, "Playing")
        d.cancel.click()
        self.assertIsNone(w.batch_converter)

    def test_named_profiles_persist_without_destination_or_user_options(self):
        d = self.open()
        d.format.setCurrentIndex(d.format.findData("mp3"))
        d.quality.setCurrentIndex(d.quality.findData(256))
        d.channels.setCurrentIndex(d.channels.findData(1))
        d.rate.setCurrentIndex(d.rate.findData(44100))
        d.pattern.setCurrentText("{album}/{filename}")
        d.folder.setText(str(self.root / "exports"))
        with patch("conversion_dialog.QInputDialog.getText", return_value=("Căști", True)):
            d.save_profile()
            d.save_profile()
        self.assertEqual(len(self.w.s["conversion_profiles"]), 1)
        expected = d.profile()
        self.assertEqual(
            expected["encoder"], {"format": "mp3", "quality": 256, "channels": 1, "rate": 44100}
        )
        d.reject()
        self.reopen()
        d = self.open()
        d.preset.setCurrentIndex(d.preset.findData("Căști"))
        d.load_profile()
        self.assertEqual(d.profile(), expected)
        self.assertEqual(d.folder.text(), str(self.root / "Music"))
        for answer in (QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes):
            with patch.object(QMessageBox, "question", return_value=answer):
                d.delete_profile()
            self.assertEqual(
                "Căști" in self.w.s["conversion_profiles"], answer == QMessageBox.StandardButton.No
            )
        d.reject()
        raw = {
            "conversion_profiles": {
                "ok": expected,
                "missing": {},
                "zero": 0,
                "escape": dict(expected, pattern="../bad"),
                "flags": dict(expected, encoder={"format": "mp3", "extra": "-y"}),
                "invalid": dict(expected, encoder={"format": "flac", "rate": True}),
            }
        }
        self.assertEqual(validate(raw)["conversion_profiles"], {"ok": expected})

    def test_cancel_during_encode_keeps_preview_and_never_queues_partial_results(self):
        import threading

        ready = threading.Event()
        end = threading.Event()

        def encode(job, *args):
            ready.set()
            end.wait(3)

        d = self.open()
        d.pattern.setCurrentText("{filename}")
        d.enqueue.setChecked(True)
        d.next.click()
        wait_for(lambda: d.job is None)
        with patch.object(batch_conversion.BatchConversion, "_encode", encode):
            d.next.click()
            wait_for(ready.is_set)
            d.reject()
            self.assertTrue(d.isVisible())
            end.set()
            wait_for(lambda: d.complete)
        self.assertEqual(self.w.queue, self.tracks)
        self.assertEqual([r.status for r in d.model.outcomes], ["cancelled", "cancelled"])
        self.assertFalse(list((self.root / "Music").rglob("*")))
        d.reject()

    def test_short_dialog_and_all_translation_columns(self):
        w = self.w
        for code, (_, words) in LANGS.items():
            w.s["lang"] = code
            for key in (
                "Album gain",
                "Audio output",
                "Convert selection…",
                "Preview",
                "Save checked files",
                "Filename pattern",
            ):
                self.assertIn(key, words)
            with patch.object(PlayerDialog, "work_area", return_value=QRect(0, 0, 800, 540)):
                d = self.open()
                self.assertLessEqual(d.width(), 776)
                self.assertLessEqual(d.height(), 468)
                self.assertTrue(d.rect().contains(d.next.geometry()))
                d.reject()
                self.app.processEvents()

    def test_audio_menu_only_enumerates_on_demand_and_preserves_pending_choices(self):
        w = self.w
        engine = w.engine
        devices = {"sink-a": "Desk & headphones", "sink-b": "Monitor"}
        with (
            patch.object(engine, "output_devices", return_value=devices) as enumerate_devices,
            patch.object(engine, "set_output") as select,
        ):
            parent = QMenu(w)
            w.output_menu(parent)
            enumerate_devices.assert_not_called()
            outputs = parent.actions()[0].menu()
            outputs.aboutToShow.emit()
            self.assertEqual([a.data() for a in outputs.actions()], ["", "sink-a", "sink-b"])
            self.assertTrue(outputs.actions()[0].isChecked())
            outputs.actions()[1].trigger()
            select.assert_called_once_with("sink-a")
            select.reset_mock()
            for accept in (False, True):

                def edit(dialog, layout, accept=accept):
                    button = dialog.findChild(QPushButton, "audioOutput")
                    button.menu().aboutToShow.emit()
                    button.menu().actions()[-1].trigger()
                    self.assertIn("Monitor", button.text())
                    select.assert_not_called()
                    return accept

                with patch.object(w, "accept_dialog", side_effect=edit):
                    w.preferences()
                if accept:
                    select.assert_called_once_with("sink-b")
                else:
                    select.assert_not_called()
        w.s["lang"] = "ro"
        engine.output_notice.emit(audio_output.UNAVAILABLE)
        self.assertEqual(w.notice_text, w.t(audio_output.UNAVAILABLE))
        self.assertNotEqual(w.notice_text, audio_output.UNAVAILABLE)
        for value in (False, "\x00bad", "x" * 256, "", "  "):
            self.assertEqual(validate({"audio_output": value})["audio_output"], "")
        self.assertEqual(validate({"audio_output": "sink-a"})["audio_output"], "sink-a")
