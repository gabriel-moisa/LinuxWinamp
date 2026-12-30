"""Mouse interaction with Modern Silver's EQ drawer and its shared player state."""

from unittest.mock import patch

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QMenu

from equalizer import PRESETS, frequencies
from skin import MODERN
from test_linuxwinamp import WindowCase, wait_for

LEFT = Qt.MouseButton.LeftButton


class TestModernEqualizer(WindowCase):
    def setUp(self):
        super().setUp()
        self.w.s.update(skin_scale=125, skin_panels=["eq"], skin_floating=[])
        self.w.set_skin(MODERN, startup=True)
        self.app.processEvents()
        self.eq = self.w.desk.panels["eq"]
        self.eq.grab()

    def point(self, x, y):
        return (QPointF(x + 0.5, y + 0.5) * self.eq.scale).toPoint()

    def click(self, x, y):
        QTest.mouseClick(self.eq, LEFT, pos=self.point(x, y))

    def test_preamp_and_all_ten_bands_in_both_frequency_layouts(self):
        for layout, scale in (("Classic", 125), ("ISO", 175)):
            if layout == "ISO":
                self.w.desk.detach("eq")
            self.w.desk.change("skin_scale", scale)
            self.w.option("eq_layout", layout)
            self.eq.grab()
            names = ["Preamp"] + [f"{hz:g} Hz" for hz in frequencies(layout)]
            for i, (name, x) in enumerate(zip(names, [78, *range(121, 257, 15)], strict=True)):
                with self.subTest(layout=layout, band=name):
                    self.assertIn(name, self.eq.controls)
                    for y, gain in ((20, 12), (51, 0), (82, -12)):
                        self.click(x, y)
                        expected = [0] * 11
                        expected[i] = gain
                        self.assertEqual(self.w.s["eq"], expected)
                    QTest.mouseDClick(self.eq, LEFT, pos=self.point(x, 75))
                    self.assertEqual(self.w.s["eq"], PRESETS["Flat"])

    def test_playback_auto_and_editor_stay_in_sync(self):
        w = self.w
        w.play()
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current
        self.click(38, 104)
        self.assertTrue(w.equalizer.isVisible())
        self.click(23, 71)
        self.assertTrue(w.equalizer.auto.isChecked())
        self.click(78, 39)
        self.assertEqual(w.equalizer.values[0].value(), 6)
        self.assertAlmostEqual(deck.pre.props.amplification, 10 ** (6 / 20), places=5)
        self.click(25, 59)
        self.assertFalse(w.equalizer.enabled.isChecked())
        self.assertEqual(deck.pre.props.amplification, 1)
        with patch.object(w, "exec_menu") as show:
            self.click(34, 83)
            menu = show.call_args.args[0]
            presets = (a for group in menu.findChildren(QMenu) for a in group.actions())
            next(a for a in presets if a.data() == "Rock").trigger()
            menu.deleteLater()
        self.assertEqual(w.s["eq"], PRESETS["Rock"])
        self.assertTrue(w.equalizer.enabled.isChecked())
        self.assertEqual(w.s["track_eq"][w.src], PRESETS["Rock"])
        self.click(231, 104)
        self.assertEqual(w.s["eq"], PRESETS["Flat"])
        self.assertEqual([v.value() for v in w.equalizer.values], PRESETS["Flat"])
        self.assertIs(w.engine.current, deck)

    def test_balance_drag_and_crossfade_limits_without_waiting_for_repaint(self):
        QTest.mousePress(self.eq, LEFT, pos=self.point(14, 28))
        self.assertEqual(self.w.s["balance"], -100)
        QTest.mouseMove(self.eq, self.point(58, 28))
        QTest.mouseRelease(self.eq, LEFT, pos=self.point(58, 28))
        self.assertEqual(self.w.s["balance"], 100)
        QTest.mouseDClick(self.eq, LEFT, pos=self.point(58, 28))
        self.assertEqual(self.w.s["balance"], 0)
        self.click(17, 41)
        self.assertGreater(self.w.s["fade"], 0)
        for _ in range(13):
            self.click(60, 41)
        self.assertEqual(self.w.s["fade"], 12)
        self.click(38, 41)
        self.click(17, 41)
        self.assertEqual(self.w.s["fade"], 0)
        self.click(17, 41)
        self.assertEqual(self.w.s["fade"], 11)
        for _ in range(13):
            self.click(38, 41)
        self.assertEqual(self.w.s["fade"], 0)

    def test_options_and_theme_tabs_use_existing_window_actions(self):
        self.w.set_transparency(0)
        with patch.object(self.w, "preferences") as settings:
            self.eq.grab()
            self.click(95, 104)
            settings.assert_called_once_with()
        before = len(self.w.findChildren(QMenu))
        with patch.object(self.w, "exec_menu") as show:
            self.click(159, 104)
            menu = show.call_args.args[0]
            next(action for action in menu.actions() if action.text() == "Forest").trigger()
        self.assertEqual(self.w.s["color_theme"], "Forest")
        image = self.eq.grab().toImage()
        background = image.pixelColor(self.point(74, 88) * image.devicePixelRatio())
        self.assertEqual(background.name(), self.w.colors[1])
        QTest.qWait(20)
        self.assertEqual(len(self.w.findChildren(QMenu)), before)
