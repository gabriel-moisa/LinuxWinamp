"""Gain input on both the classic panel and Modern Silver's CONFIG drawer."""

from unittest.mock import patch

from PyQt6.QtCore import QEvent, QPoint, QPointF, Qt
from PyQt6.QtGui import QMouseEvent, QWheelEvent
from PyQt6.QtTest import QTest

from equalizer import frequencies
from skin import MODERN
from test_linuxwinamp import WindowCase

SHIFT = Qt.KeyboardModifier.ShiftModifier
CTRL = Qt.KeyboardModifier.ControlModifier
LEFT = Qt.MouseButton.LeftButton


class TestEqInput(WindowCase):
    def open(self, *, modern=False, layout="Classic", floating=False):
        self.w.s.update(
            eq=[0] * 11,
            eq_layout=layout,
            skin_scale=130,
            modern_width=529,
            skin_panels=["eq"],
            skin_floating=["eq"] if floating else [],
            volume=45,
            mute=True,
        )
        self.w.set_skin(MODERN if modern else self.classic_skin(), startup=True)
        self.app.processEvents()
        self.eq = self.w.desk.panels["eq"]
        self.eq.grab()

    def point(self, name):
        return self.eq.controls[name][0].center() * self.eq.scale

    def wheel(
        self,
        name,
        angle=120,
        mods=Qt.KeyboardModifier.NoModifier,
        *,
        pixels=0,
        phase=Qt.ScrollPhase.NoScrollPhase,
        horizontal=False,
    ):
        point = name if isinstance(name, QPoint) else self.point(name)
        event = QWheelEvent(
            QPointF(point),
            QPointF(self.eq.mapToGlobal(point)),
            QPoint(0, pixels),
            QPoint(angle, 0) if horizontal else QPoint(0, angle),
            Qt.MouseButton.NoButton,
            mods,
            phase,
            False,
        )
        self.app.sendEvent(self.eq, event)
        self.assertTrue(event.isAccepted())

    def move(self, point, buttons=Qt.MouseButton.NoButton):
        event = QMouseEvent(
            QEvent.Type.MouseMove,
            QPointF(point),
            QPointF(self.eq.mapToGlobal(point)),
            Qt.MouseButton.NoButton,
            buttons,
            Qt.KeyboardModifier.NoModifier,
        )
        self.app.sendEvent(self.eq, event)

    def check_all_gains(self, layout):
        names = ["Preamp"] + [f"{hz:g} Hz" for hz in frequencies(layout)]
        expected = [0] * 11
        with patch.object(self.w, "set_volume") as volume:
            for i, name in enumerate(names):
                with self.subTest(name=name):
                    self.wheel(name)
                    expected[i] = 0.5
                    self.assertEqual(self.w.s["eq"], expected)
                    self.assertEqual(self.eq.hover, name)
                    self.assertIsNone(self.eq.down)
                    self.wheel(name, -120, SHIFT)
                    expected[i] = 0.4
                    self.assertEqual(self.w.s["eq"], expected)
                    self.assertIn("+0.4 dB", self.eq.toolTip())
            volume.assert_not_called()
        self.assertTrue(self.w.s["mute"])

    def test_classic_wheel_targets_one_filter_at_a_time(self):
        self.open()
        self.check_all_gains("Classic")

    def test_modern_detached_iso_wheel_targets_shifted_controls(self):
        self.open(modern=True, layout="ISO", floating=True)
        self.assertTrue(self.eq.isWindow())
        self.check_all_gains("ISO")

    def test_frequency_labels_allow_hover_and_wheel_without_dragging_to_minimum(self):
        for modern in (False, True):
            with self.subTest(modern=modern):
                self.open(modern=modern)
                name = "16000 Hz"
                rect = self.eq.controls[name][0]
                point = QPoint(rect.center().x(), rect.bottom() + 5) * self.eq.scale
                self.move(point)
                self.assertEqual(self.eq.hover, name)
                self.assertIn(name, self.eq.toolTip())
                self.wheel(point)
                QTest.mouseClick(self.eq, LEFT, pos=point)
                self.assertEqual(self.w.s["eq"], [0] * 10 + [0.5])
                self.assertTrue(self.w.s["mute"])

    def test_fine_and_coarse_wheel_clamp_without_unmuting(self):
        self.open(modern=True)
        for angle, expected in ((3120, 12), (120, 12), (-6000, -12), (-120, -12)):
            self.wheel("Preamp", angle)
            self.assertEqual(self.w.s["eq"][0], expected)
        self.wheel("Preamp", 120, SHIFT, horizontal=True)
        self.assertEqual(self.w.s["eq"][0], -11.9)
        self.assertEqual(self.w.s["volume"], 45)
        self.assertTrue(self.w.s["mute"])

    def test_smooth_wheel_is_scoped_to_band_gesture_and_modifiers(self):
        self.open()
        for name in ("Preamp", "70 Hz"):
            self.wheel(name, 60)
        self.wheel("70 Hz", 60, SHIFT)
        self.assertEqual(self.w.s["eq"], [0] * 11)
        self.wheel("70 Hz", 60, SHIFT, pixels=40)
        self.assertEqual(self.w.s["eq"][1], 0.1)
        self.wheel("70 Hz", -60)
        self.wheel("70 Hz", 0, phase=Qt.ScrollPhase.ScrollEnd)
        self.wheel("70 Hz", -60)
        self.assertEqual(self.w.s["eq"][1], 0.1)
        for n in range(4):
            self.wheel("70 Hz", 0, pixels=-10)
            self.assertEqual(self.w.s["eq"][1], -0.4 if n == 3 else 0.1)
        self.assertEqual(self.w.s["volume"], 45)
        self.assertTrue(self.w.s["mute"])

    def test_ctrl_zoom_normal_volume_and_options_scroll_remain_available(self):
        self.open(modern=True)
        with patch.object(self.w.desk, "zoom") as zoom:
            self.wheel("Preamp", -120, CTRL | SHIFT)
            zoom.assert_called_once_with(-1, "eq")
        self.wheel("Presets")
        self.assertEqual(self.w.s["volume"], 50)
        QTest.mouseClick(self.eq, LEFT, pos=self.point("Options"))
        self.eq.grab()
        with patch("modern_eq.scroll_options") as scroll:
            self.wheel("Options", -120)
            scroll.assert_called_once_with(self.eq, 1)
        self.assertEqual(self.w.s["volume"], 50)
        self.assertEqual(self.w.s["eq"], [0] * 11)

    def test_live_named_gain_on_hover_drag_reset_and_leave(self):
        self.open()
        name = "70 Hz"
        center = self.point(name)
        top = self.eq.controls[name][0].topLeft() * self.eq.scale + QPoint(3, 3)
        with patch("classic_panels.QToolTip.showText") as show:
            self.move(center)
            self.assertEqual(show.call_args.args[1], "70 Hz · +0.0 dB")
            self.wheel(name, -120)
            self.assertEqual(show.call_args.args[1], "70 Hz · -0.5 dB")
            QTest.mousePress(self.eq, LEFT, pos=center)
            self.move(top, LEFT)
            self.assertEqual(self.eq.down, name)
            self.assertEqual(show.call_args.args[1], "70 Hz · +12.0 dB")
            QTest.mouseRelease(self.eq, LEFT, pos=top)
            QTest.mouseDClick(self.eq, LEFT, pos=top)
            self.assertEqual(self.w.s["eq"][1], 0)
            self.assertEqual(show.call_args.args[1], "70 Hz · +0.0 dB")
        with patch("classic_panels.QToolTip.hideText") as hide:
            self.app.sendEvent(self.eq, QEvent(QEvent.Type.Leave))
            hide.assert_called()
        self.assertEqual(self.eq.toolTip(), "")
        self.assertIsNone(self.eq.hover)
        self.assertIsNone(self.eq.down)

    def test_disabled_hints_suppress_hover_and_wheel_without_blocking_gain(self):
        self.open(modern=True)
        self.w.desk.change("skin_show_tips", False)
        with patch("classic_panels.QToolTip.showText") as show:
            self.move(self.point("Preamp"))
            self.wheel("Preamp")
            self.assertEqual(self.eq.toolTip(), "")
            self.assertEqual(self.w.s["eq"][0], 0.5)
            QTest.mouseClick(self.eq, LEFT, pos=self.point("Preamp"))
            show.assert_not_called()

    def test_detached_modern_drag_keeps_its_band_across_adjacent_sliders(self):
        self.open(modern=True, floating=True)
        name = "70 Hz"
        with patch("classic_panels.QToolTip.showText") as show:
            QTest.mousePress(self.eq, LEFT, pos=self.point(name))
            self.move(self.point("180 Hz"), LEFT)
            expected = round(self.w.s["eq"][1] + 0.5, 1)
            self.wheel("180 Hz")
            self.assertEqual(self.w.s["eq"][1:3], [expected, 0])
            self.assertEqual(self.eq.down, name)
            self.assertEqual(show.call_args.args[1], f"70 Hz · {expected:+.1f} dB")
            QTest.mouseRelease(self.eq, LEFT, pos=self.point("180 Hz"))
            self.assertIsNone(self.eq.down)
            self.assertEqual(self.eq.hover, "180 Hz")
            self.assertNotIn(name, self.eq.toolTip())

    def test_modern_tip_stays_clear_of_slider_labels_and_tabs(self):
        self.open(modern=True, floating=True)
        self.eq.move(60, 170)
        self.app.processEvents()
        with patch("classic_panels.QToolTip.showText") as show:
            self.move(self.point("70 Hz"))
            self.wheel("70 Hz")
            self.assertEqual(show.call_count, 2)
            for call in show.call_args_list:
                pos = self.eq.mapFromGlobal(call.args[0])
                self.assertGreaterEqual(pos.y(), self.eq.height())
