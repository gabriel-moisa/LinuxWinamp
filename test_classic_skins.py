"""Compatibility with alternate bitmap sheets in classic Winamp archives."""

import zipfile
from unittest.mock import patch

from PyQt6.QtCore import QBuffer, QIODevice
from PyQt6.QtGui import QColor, QImage, QPainter
from PyQt6.QtWidgets import QMenu

from classic import fill_skins
from skin import SHEETS, Skin
from test_linuxwinamp import WindowCase


class TestClassicSkins(WindowCase):
    def archive(self, *, playlist=None, **changes):
        path = self.root / "classic.wsz"
        sizes = dict(SHEETS, posbar=(307, 10), volume=(68, 433))
        sizes.update(changes)
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, size in sizes.items():
                if size is None:
                    continue
                image = QImage(*size, QImage.Format.Format_RGB32)
                image.fill(QColor("#155f29" if name == "posbar" else "#243586"))
                with QPainter(image) as painter:
                    if name == "nums_ex":
                        painter.fillRect(0, 0, 99, 13, QColor("#c15939"))
                    if name == "posbar":
                        painter.fillRect(248, 0, 29, 10, QColor("#fcba03"))
                buffer = QBuffer()
                buffer.open(QIODevice.OpenModeFlag.WriteOnly)
                self.assertTrue(image.save(buffer, "BMP"))
                archive.writestr(f"skin/{name.upper()}.BMP", bytes(buffer.data()))
            if playlist is not None:
                archive.writestr("skin/PLEDIT.TXT", playlist)
        return str(path)

    def open_main(self, **changes):
        self.w.set_transparency(0)
        self.w.s.update(skin_scale=100, skin_panels=[], skin_smooth=False)
        self.w.set_skin(self.archive(**changes), startup=True)
        self.assertIsNotNone(self.w.desk)
        self.assertTrue(self.w.s["skin"])
        return self.w.desk.panels["main"]

    def test_skin_order_only_promotes_installed_filenames_and_reloads(self):
        with patch("skin.directory", return_value=self.root):
            for name in ("Zulu.wsz", "A&B.WSZ", "Beta.wsz", "Delta.wsz", "other.wal"):
                (self.root / name).touch()
            self.w.s["skin"] = str(self.root / "Beta.wsz")

            def entries():
                menu = QMenu(self.w)
                fill_skins(self.w, menu)
                items = menu.actions()
                self.assertEqual([a.text() for a in items if a.isChecked()], ["Beta"])
                self.assertEqual(items[-1].text(), self.w.t("Manage skins") + "…")
                self.assertEqual(items[1].text(), "Modern Silver")
                return [a.text() for a in items[2:-3]]

            default = ["A&&B", "Beta", "Delta", "Zulu"]
            self.assertEqual(entries(), default)
            order = self.root / "order.txt"
            order.write_text("Zulu.wsz\n../Other.wsz\nBeta.wsz\nZulu.wsz\nmissing.wsz\n")
            self.assertEqual(entries(), ["Zulu", "Beta", "", "A&&B", "Delta"])
            order.write_bytes(b"\xff")
            self.assertEqual(entries(), default)
            order.unlink()
            self.assertEqual(entries(), default)

    def test_extended_digits_only_replace_missing_numbers(self):
        for numbers, extended, expected in (
            (None, (99, 13), "#c15939"),
            (None, (108, 13), "#c15939"),
            ((99, 13), (108, 13), "#243586"),
        ):
            with self.subTest(numbers=numbers, extended=extended):
                main = self.open_main(numbers=numbers, nums_ex=extended)
                image = main.grab().toImage().scaled(275, 116)
                self.assertEqual(image.pixelColor(51, 30).name(), expected)

    def test_short_seek_row_and_track_without_handle(self):
        for size in ((307, 5), (248, 10)):
            with self.subTest(size=size):
                main = self.open_main(posbar=size)
                self.w.engine.duration = 100
                self.w.engine.position = 0
                start = main.grab().toImage().scaled(275, 116).copy(16, 72, 248, 10)
                self.w.engine.position = 100
                end = main.grab().toImage().scaled(275, 116).copy(16, 72, 248, 10)
                self.assertNotEqual(start, end)
                self.assertEqual(start.pixelColor(120, 4).name(), "#155f29")
                if size == (307, 5):
                    self.assertEqual(start.pixelColor(12, 4).name(), "#fcba03")
                    self.assertEqual(start.pixelColor(12, 0).name(), "#243586")

    def test_smooth_sliders_do_not_copy_handles_outside_short_sheets(self):
        main = self.open_main(volume=(65, 418), balance=(47, 418))
        self.w.s["skin_smooth"] = True
        skin = self.w.desk.skin
        with patch.object(skin, "part", wraps=skin.part) as part:
            main.grab()
        sliders = set()
        for call in part.call_args_list:
            name, x, y, width, height = call.args
            if name in ("volume", "balance"):
                sliders.add(name)
                self.assertLessEqual(x + width, skin.sheets[name].width())
                self.assertLessEqual(y + height, skin.sheets[name].height())
        self.assertEqual(sliders, {"volume", "balance"})

    def test_single_pixel_placeholders_and_narrow_volume_keep_controls(self):
        main = self.open_main(posbar=(1, 1), playpaus=(1, 1), volume=(65, 433))
        image = main.grab().toImage().scaled(275, 116)
        self.assertEqual(image.pixelColor(16, 76).name(), "#243586")
        self.w.engine.duration = 100
        main.grab()
        self.assertIn("Jump to time", main.controls)
        self.assertIn("Volume", main.controls)

    def test_missing_and_truncated_sheets_are_rejected(self):
        for changes in (
            {"numbers": None},
            {"numbers": None, "nums_ex": (98, 13)},
            {"numbers": None, "nums_ex": (108, 12)},
            {"numbers": None, "nums_ex": (108, 13), "main": None},
            {"posbar": (247, 10)},
            {"posbar": (1, 10)},
            {"posbar": (2, 1)},
            {"playpaus": (26, 9)},
        ):
            with self.subTest(changes=changes):
                path = self.archive(**changes)
                with self.assertRaises(ValueError):
                    Skin(path)

    def test_playlist_accepts_six_hex_digits_with_or_without_hash(self):
        playlist = b"[Text]\r\nNormal=#000000\r\nNormalBG=00C000\r\nCurrent=##ffcc00\r\n"
        skin = Skin(self.archive(playlist=playlist))
        self.assertEqual(skin.colors["normal"].name(), "#000000")
        self.assertEqual(skin.colors["normalbg"].name(), "#00c000")
        self.assertEqual(skin.colors["current"].name(), "#ffffff")

    def test_utf16_playlist_colors_and_font(self):
        playlist = "[Text]\r\nNormal=#abc123\r\nNormalBG=#152638\r\nFont=Șerif\r\n"
        skin = Skin(self.archive(playlist=playlist.encode("utf-16")))
        self.assertEqual(skin.colors["normal"].name(), "#abc123")
        self.assertEqual(skin.colors["normalbg"].name(), "#152638")
        self.assertEqual(skin.font, "Șerif")
