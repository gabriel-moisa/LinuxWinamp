"""Modern Silver preset chooser, including the actual player and its tray."""

from unittest.mock import patch

from PyQt6.QtCore import QEvent, QPoint, QPointF, QRect, Qt
from PyQt6.QtGui import QHoverEvent
from PyQt6.QtTest import QTest

from equalizer import PRESETS
from modern_controls import theme_hover
from modern_tools import album, choose_preset
from skin import MODERN
from test_linxamp import WindowCase, wait_for


class TestModernAlbumArt(WindowCase):
    def test_frame_zoom_resize_close_and_tray_restore(self):
        w = self.w
        w.s.update(skin_scale=125, skin_panels=[])
        w.set_skin(MODERN)
        album(w)
        dialog = w.album_window
        self.app.processEvents()
        self.assertTrue(dialog.windowFlags() & Qt.WindowType.FramelessWindowHint)
        self.assertEqual(dialog.width(), 205)
        self.assertEqual(dialog.windowTitle(), "Album Art")
        self.assertTrue(dialog.rect().contains(dialog.close_btn.geometry()))
        QTest.mouseDClick(dialog, Qt.MouseButton.LeftButton, pos=dialog.rect().center())
        self.assertEqual(dialog.width(), 400)
        dialog.resize(285, 250)
        self.assertTrue(dialog.rect().contains(dialog.close_btn.geometry()))
        self.assertTrue(dialog.rect().contains(dialog.grip))
        with patch.object(w, "has_tray", return_value=True):
            w.minimize()
            self.assertFalse(dialog.poll.isActive())
            w.reveal()
            wait_for(dialog.isVisible)
        self.assertTrue(dialog.poll.isActive())
        self.assertEqual(dialog.width(), 285)
        QTest.mouseClick(dialog.close_btn, Qt.MouseButton.LeftButton)
        self.assertIsNone(w.album_window)

    def test_art_window_follows_playback_without_a_visible_library(self):
        from PyQt6.QtGui import QImage

        w = self.w
        w.s.update(skin_scale=100, skin_panels=[])
        w.set_skin(MODERN)
        src = self.root / "cover-test.mp3"
        src.touch()
        image = QImage(64, 32, QImage.Format.Format_RGB32)
        image.fill(0xFF0055EE)
        self.assertTrue(image.save(str(src.with_suffix(".png"))))
        w.queue[:] = [str(src), "https://example.test/radio"]
        w.index = 0
        w.track_changed()
        album(w)
        dialog = w.album_window
        wait_for(lambda: not dialog.preview.pixmap.isNull())
        self.assertEqual(dialog.preview.source, str(src))
        grab = dialog.grab().toImage()
        self.assertEqual(grab.pixelColor(grab.rect().center()).name(), "#0055ee")
        w.index = 1
        dialog.refresh()
        self.assertTrue(dialog.preview.pixmap.isNull())
        self.assertNotEqual(dialog.grab().toImage(), grab)
        album(w)
        self.assertIsNone(w.album_window)


class TestModernPresets(WindowCase):
    def open(self, scale=100, **settings):
        w = self.w
        w.s.update(skin_scale=scale, skin_panels=["eq"], **settings)
        w.set_skin(MODERN)
        choose_preset(w)
        self.app.processEvents()
        return w.preset_window

    def test_hover_preserves_the_selected_preset_and_follows_theme_changes(self):
        dialog = self.open(130)
        names = dialog.names
        names.setCurrentRow(0)
        names.scrollToTop()
        viewport = names.viewport()
        for theme in ("Good Ol' Winamp", ""):
            self.w.set_colors(theme)
            self.app.processEvents()
            names.scrollToTop()
            # A theme change can repolish or resize the entire list. Compare
            # the selection before and after hover within the same theme.
            first, second = [names.visualItemRect(names.item(i)) for i in (0, 1)]
            selected = viewport.grab(first).toImage()
            fill, _ = theme_hover(self.w.colors)
            # Send widget-local events so this works with a Wayland compositor.
            viewport.setAttribute(Qt.WidgetAttribute.WA_UnderMouse)
            self.app.sendEvent(
                viewport, QHoverEvent(QEvent.Type.HoverMove, QPointF(second.center()), QPointF())
            )
            hovered = viewport.grab(second).toImage()
            self.assertEqual(hovered.pixelColor(hovered.rect().center()).name(), fill)
            self.assertEqual(names.currentRow(), 0)
            self.assertEqual(viewport.grab(first).toImage(), selected)
        dialog.reject()

    def test_editing_preset_bank_preserves_browsing_until_selection_is_removed(self):
        w = self.w
        w.apply_eq_preset("Rock")
        dialog = self.open(130)
        w.eq_dialog()
        names = dialog.names
        names.setCurrentRow(0)
        self.assertEqual(names.currentItem().text(), "Classical")
        with patch("eq_dialog.QInputDialog.getText", return_value=("My rock", True)):
            w.equalizer.save_preset()
        self.assertEqual(names.currentItem().text(), "Classical")
        self.assertEqual(w.eq_preset_name(), "My rock")
        names.setCurrentItem(names.findItems("My rock", Qt.MatchFlag.MatchExactly)[0])
        with patch.object(w.equalizer, "confirm", return_value=True):
            w.equalizer.delete_preset()
        self.assertFalse(names.findItems("My rock", Qt.MatchFlag.MatchExactly))
        self.assertIsNone(names.currentItem())
        self.assertFalse(dialog.load.isEnabled())
        self.assertEqual(w.eq_preset_name(), "Rock")
        self.assertEqual(w.s["eq"], PRESETS["Rock"])

    def test_reference_order_and_load_actual_large_hall_once(self):
        w = self.w
        w.option("eq", [-6] + [0] * 10)
        dialog = self.open()
        names = dialog.names
        self.assertEqual(names.count(), 50)
        self.assertEqual(
            [names.item(i).text() for i in range(17)],
            [
                "Classical",
                "Club",
                "Dance",
                "Full Bass",
                "Full Bass & Treble",
                "Full Treble",
                "Laptop Speakers",
                "Large hall",
                "Live",
                "Party",
                "Pop",
                "Reggae",
                "Rock",
                "Ska",
                "Soft",
                "Soft rock",
                "Techno",
            ],
        )
        self.assertCountEqual(
            [names.item(i).data(Qt.ItemDataRole.UserRole) for i in range(names.count())],
            PRESETS,
        )
        names.setCurrentRow(7)
        self.assertEqual(w.s["eq"][0], -6)
        with patch.object(w, "apply_eq_preset", wraps=w.apply_eq_preset) as apply:
            QTest.keyClick(names, Qt.Key.Key_Return)
        apply.assert_called_once_with("Large Hall")
        self.assertIsNone(w.preset_window)
        self.assertEqual(w.s["eq"], PRESETS["Large Hall"])
        self.assertEqual(w.eq_preset_name(), "Large Hall")
        self.assertTrue(w.s["enabled"])

    def test_double_click_loads_once_and_flat_resets_every_band(self):
        w = self.w
        dialog = self.open(125)
        names = dialog.names
        names.scrollToTop()
        rock = names.findItems("Rock", Qt.MatchFlag.MatchExactly)[0]
        point = names.visualItemRect(rock).center()
        with patch.object(w, "apply_eq_preset", wraps=w.apply_eq_preset) as apply:
            QTest.mouseClick(names.viewport(), Qt.MouseButton.LeftButton, pos=point)
            apply.assert_not_called()
            QTest.mouseDClick(names.viewport(), Qt.MouseButton.LeftButton, pos=point)
        apply.assert_called_once_with("Rock")
        self.assertIsNone(w.preset_window)
        choose_preset(w)
        d = w.preset_window
        self.assertEqual(d.names.currentItem().text(), "Rock")
        d.names.setCurrentItem(d.names.findItems("Flat", Qt.MatchFlag.MatchExactly)[0])
        QTest.mouseClick(d.load, Qt.MouseButton.LeftButton)
        self.assertEqual(w.s["eq"], [0] * 11)

    def test_tray_keeps_selection_and_user_preamp(self):
        w = self.w
        user = [-4] + [2] * 10
        dialog = self.open(presets={"Rock (2)": user})
        choose_preset(w)
        self.assertIs(w.preset_window, dialog)
        QTest.keyClick(dialog.names, Qt.Key.Key_End)
        self.assertEqual(dialog.names.currentItem().text(), "Rock (2)")
        with patch.object(w, "has_tray", return_value=True):
            w.minimize()
            self.assertTrue(dialog.in_tray)
            self.assertFalse(dialog.isVisible())
            w.reveal()
            wait_for(dialog.isVisible)
        self.assertEqual(dialog.names.currentItem().text(), "Rock (2)")
        QTest.mouseClick(dialog.load, Qt.MouseButton.LeftButton)
        self.assertEqual(w.s["eq"], user)
        self.assertIsNot(w.s["eq"], user)

    def test_translated_cancel_escape_and_deleted_user_curve(self):
        w = self.w
        dialog = self.open(lang="ro", presets={"User": [3] * 11})
        self.assertEqual(dialog.windowTitle(), w.t("Browse presets"))
        self.assertEqual(dialog.cancel.text(), w.t("Cancel"))
        self.assertEqual(dialog.load.text(), "Încarcă")
        original = w.s["eq"].copy()
        QTest.keyClick(dialog.names, Qt.Key.Key_End)
        del w.s["presets"]["User"]
        QTest.mouseClick(dialog.load, Qt.MouseButton.LeftButton)
        self.assertIs(w.preset_window, dialog)
        self.assertEqual(dialog.names.count(), 50)
        self.assertFalse(dialog.load.isEnabled())
        QTest.keyClick(dialog.names, Qt.Key.Key_Home)
        QTest.keyClick(dialog.names, Qt.Key.Key_Escape)
        self.assertIsNone(w.preset_window)
        choose_preset(w)
        dialog = w.preset_window
        QTest.keyClick(dialog.names, Qt.Key.Key_Up)
        QTest.mouseClick(dialog.cancel, Qt.MouseButton.LeftButton)
        self.assertIsNone(w.preset_window)
        self.assertEqual(w.s["eq"], original)

    def test_frame_scroll_arrows_drag_and_detached_zoom(self):
        dialog = self.open(100, skin_floating=["eq"], skin_module_scales={"eq": 125})
        self.assertAlmostEqual(dialog.scale, 1.25, delta=0.005)
        self.assertEqual(dialog.names.geometry(), QRect(16, 50, 297, 262))
        self.assertTrue(dialog.windowFlags() & Qt.WindowType.FramelessWindowHint)
        grab = dialog.grab().toImage()
        blue = grab.pixelColor(240, 26)
        self.assertGreater(blue.blue(), blue.red() + 70)
        bar = dialog.names.verticalScrollBar()
        bar.setValue(0)
        x = bar.width() // 2
        QTest.mouseClick(bar, Qt.MouseButton.LeftButton, pos=QPoint(x, bar.height() - x))
        self.assertGreater(bar.value(), 0)
        QTest.mouseClick(bar, Qt.MouseButton.LeftButton, pos=QPoint(x, x))
        self.assertEqual(bar.value(), 0)
        with patch.object(dialog.windowHandle(), "startSystemMove", return_value=True) as start:
            QTest.mouseClick(dialog, Qt.MouseButton.LeftButton, pos=QPoint(10, 10))
            start.assert_called_once_with()
