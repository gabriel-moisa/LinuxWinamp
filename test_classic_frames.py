"""Classic bitmap frame tiling, shaded masks and shaped input at fractional zoom."""

import unittest
import zipfile
from unittest.mock import patch

from PyQt6.QtCore import QBuffer, QIODevice, QPoint, QRect, Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QRegion
from PyQt6.QtTest import QTest

from skin import region
from test_linuxwinamp import WindowCase


def rectangles(section, *rects):
    counts = ",".join(["4"] * len(rects))
    points = " ".join(f"{l},{t} {r},{t} {r},{b} {l},{b}" for l, t, r, b in rects)
    return f"[{section}]\nNumPoints={counts}\nPointList={points}\n"


class TestRegion(unittest.TestCase):
    def test_signed_points_overlap_and_clip_to_the_current_mode(self):
        source = rectangles("windowshade", (-3, -1, 100, 19), (8, 0, 159, 20))
        self.assertEqual(region(source, "WindowShade"), QRegion(0, 0, 159, 14))
        self.assertIsNone(region(source, "Normal"))

    def test_invalid_regions_do_not_block_the_whole_window(self):
        for points in ("", "0,0 1,1", "x0,0 20,0 20,10 0,10", "0,0 0,0 0,0 0,0"):
            self.assertIsNone(region(f"[Normal]\nNumPoints=4\nPointList={points}", "Normal"))
        self.assertIsNone(region(rectangles("Normal", (300, 50, 320, 90)), "Normal"))

    def test_long_point_list_continues_after_comma(self):
        source = "[NORMAL]\r\n numpoints = 4\r\n pointlist=2,0 275,0,\r\n 275,116 2,116 ; edge"
        self.assertEqual(region(source, "Normal"), QRegion(2, 0, 273, 116))


class TestClassicFrames(WindowCase):
    def open(self, regions="", gen=None, **options):
        path = self.root / "shaped.wsz"
        with zipfile.ZipFile(self.classic_skin()) as src, zipfile.ZipFile(path, "w") as archive:
            for entry in src.namelist():
                if entry.endswith(".BMP"):
                    archive.writestr(entry, src.read(entry))
            archive.writestr("skin/REGION.TXT", regions)
            if gen is not None:
                archive.writestr("skin/GEN.BMP", gen)
        self.w.s.update(skin_scale=125, skin_panels=["eq"], skin_floating=[])
        self.w.s.update(options)
        self.w.set_transparency(0)
        self.w.set_skin(str(path), startup=True)
        self.app.processEvents()
        self.assertEqual(self.w.s["skin"], str(path))
        return self.w.desk

    def test_visible_strips_surround_an_inert_hole_in_the_play_button(self):
        normal = rectangles(
            "Normal", (0, 0, 275, 88), (0, 88, 44, 106), (54, 88, 275, 106), (0, 106, 275, 116)
        )
        desk = self.open(normal, skin_panels=[])
        main = desk.panels["main"]
        with patch.object(self.w, "play_from_key") as play:
            for scale in (100, 125, 167):
                desk.change("skin_scale", scale)
                inside = QPoint(58, 97) * main.scale
                hole = QPoint(49, 97) * main.scale
                frame = main.grab().toImage()
                self.assertEqual(frame.pixelColor(hole * frame.devicePixelRatio()).alpha(), 0)
                self.assertFalse(main.mask().contains(hole))
                self.assertFalse(self.w.mask().contains(main.mapTo(self.w, hole)))
                self.assertTrue(main.mask().contains(inside))
                self.assertIsNone(main.hit(QPoint(49, 97)))
                QTest.mouseClick(main, Qt.MouseButton.LeftButton, pos=hole)
                QTest.mousePress(main, Qt.MouseButton.LeftButton, pos=inside)
                QTest.mouseRelease(main, Qt.MouseButton.LeftButton, pos=hole)
                play.assert_not_called()
                QTest.mouseClick(main, Qt.MouseButton.LeftButton, pos=inside)
                play.assert_called_once()
                play.reset_mock()

    def test_each_compact_mode_has_its_own_shape_including_detached_eq(self):
        desk = self.open(
            rectangles("WindowShade", (6, 0, 275, 14))
            + rectangles("Equalizer", (0, 4, 275, 116))
            + rectangles("EqualizerWS", (22, 0, 275, 14))
        )
        main, eq = desk.panels["main"], desk.panels["eq"]
        self.assertTrue(main.mask().isEmpty())
        self.assertFalse(eq.mask().contains(QPoint(45, 2)))
        desk.shade("main")
        self.assertFalse(main.mask().contains(QPoint(2, 6)))
        self.assertTrue(main.mask().contains(QPoint(30, main.height() - 1)))
        desk.shade("eq")
        for detached in (False, True):
            if detached:
                desk.detach("eq")
            eq.grab()
            hidden = QPoint(10, 7) * eq.scale
            self.assertFalse(eq.mask().contains(hidden))
            QTest.mouseDClick(eq, Qt.MouseButton.LeftButton, pos=hidden)
            self.assertTrue(eq.shaded)
            self.assertEqual(eq.isWindow(), detached)
        QTest.mouseClick(eq, Qt.MouseButton.LeftButton, pos=QPoint(258, 7) * eq.scale)
        self.assertFalse(eq.shaded)
        self.assertTrue(eq.mask().contains(QPoint(10, 10)))
        desk.shade("main")
        self.assertTrue(main.mask().isEmpty())

    def test_one_pixel_mask_never_turns_into_a_full_window(self):
        desk = self.open(rectangles("Normal", (2, 0, 3, 116)), skin_panels=[], skin_scale=75)
        main = desk.panels["main"]
        self.assertIn(main.mask().boundingRect().width(), (1, 2))
        self.assertEqual(self.w.mask(), main.mask().translated(main.pos()))

    def test_first_visible_column_of_partially_clipped_control_is_clickable(self):
        main = self.open(rectangles("Normal", (45, 0, 275, 116))).panels["main"]
        edge = main.mask().boundingRect().left()
        with patch.object(self.w, "play_from_key") as play:
            main.grab()
            QTest.mouseClick(main, Qt.MouseButton.LeftButton, pos=QPoint(edge - 1, 120))
            play.assert_not_called()
            QTest.mouseClick(main, Qt.MouseButton.LeftButton, pos=QPoint(edge, 120))
            play.assert_called_once()

    @staticmethod
    def bitmap(width, height, glyphs=False):
        image = QImage(width, height, QImage.Format.Format_RGB32)
        image.fill(QColor("#405080"))
        with QPainter(image) as p:
            p.fillRect(127, 42, 11, 29, QColor("#e65b6c"))
            p.fillRect(127, 72, 25, 14, QColor("#80ce35"))
            if glyphs:
                for x in range(0, 26 * 7, 7):
                    p.fillRect(x + 1, 88, 6, 8, QColor("#ffc305"))
                p.fillRect(145, 4, 3, 4, QColor("#eeeeee"))
        data = QBuffer()
        data.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(data, "BMP")
        return bytes(data.data())

    def test_gen_tiles_preserve_caption_and_controls_at_fractional_zoom(self):
        desk = self.open(
            gen=self.bitmap(194, 109, True),
            skin_panels=["library", "thinger"],
            skin_floating=["library", "thinger"],
        )
        self.assertTrue(desk.skin.gen_close)
        for key in ("library", "thinger"):
            panel = desk.panels[key]
            frame = panel.grab().toImage().scaled(panel.logical_width, panel.logical_height)
            self.assertEqual(frame.pixelColor(4, 29).name(), "#e65b6c")
            self.assertEqual(frame.pixelColor(130, frame.height() - 7).name(), "#80ce35")
            self.assertEqual(frame.pixelColor(frame.width() // 2, 7).name(), "#ffc305")
            for name in ("Compact mode", "Restore"):
                panel.grab()
                point = panel.controls[name][0].center() * panel.scale
                QTest.mouseClick(panel, Qt.MouseButton.LeftButton, pos=point)
                self.assertEqual(panel.shaded, name == "Compact mode")

    def test_optional_sheet_and_missing_alphabet_have_readable_fallbacks(self):
        for data in (
            None,
            b"broken",
            self.bitmap(1, 1),
            self.bitmap(155, 86),
            self.bitmap(194, 109),
        ):
            with self.subTest(size=len(data) if data else None):
                desk = self.open(gen=data, skin_panels=["thinger"])
                self.assertFalse(desk.skin.letters)
                panel = desk.panels["thinger"]
                frame = panel.grab().toImage().scaled(275, 60)
                for rect in (QRect(110, 3, 55, 9), panel.controls["Hide"][0]):
                    values = {
                        frame.pixel(x, y)
                        for y in range(rect.top(), rect.bottom() + 1)
                        for x in range(rect.left(), rect.right() + 1)
                    }
                    self.assertGreater(len(values), 1)
