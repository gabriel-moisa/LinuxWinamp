"""Modern Silver bar placement, popup navigation and command routing."""

from unittest.mock import patch

from PyQt6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, Qt
from PyQt6.QtGui import QImage, QMouseEvent, QPainter, QPixmap
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from languages import LANGS
from media import DEMO
from modern_art import luminance, prepare
from modern_menus import BARS, draw_bar, open_menu, style_popup, title
from skin import MODERN
from test_linxamp import WindowCase, wait_for
from ui_graphics import FAMILY, draw_caption


def actions(menu):
    return {item.text(): item for item in menu.actions() if not item.isSeparator()}


class TestModernMenus(WindowCase):
    def open(self, shown=(), floating=()):
        w = self.w
        w.s.update(skin_scale=125, skin_panels=list(shown), skin_floating=list(floating))
        w.set_skin(MODERN)
        self.app.processEvents()
        return w.desk

    def click(self, panel, name):
        panel.grab()
        rect = panel.controls["Menu:" + name][0]
        with patch.object(self.w, "exec_menu") as show:
            QTest.mouseClick(panel, Qt.MouseButton.LeftButton, pos=rect.center() * panel.scale)
        show.assert_called_once()
        menu, anchor = show.call_args.args
        self.assertIs(menu.parent(), panel.window())
        self.assertEqual(menu.title(), title(self.w, name))
        self.assertEqual(anchor, panel.mapToGlobal(QPoint(rect.left(), 34) * panel.scale))
        self.assertTrue(actions(menu))
        return actions(menu)

    def test_all_headings_own_their_popup_without_selecting_a_track(self):
        desk = self.open(["playlist", "library"], ["playlist", "library"])
        editor = desk.panels["playlist"]
        self.w.queue[:] = [DEMO] * 5
        editor.select([2, 3])
        for key, names in BARS.items():
            panel = desk.panels[key]
            for name in names:
                self.click(panel, name)
            desk.shade(key)
            panel.grab()
            self.assertFalse(any(name.startswith("Menu:") for name in panel.controls))
        self.assertEqual(list(editor.selection), [2, 3])

    def test_reference_menu_positions_and_hover_switch(self):
        editor = self.open(["playlist"]).panels["playlist"]
        editor.grab()
        x = 1
        for heading, width in zip(BARS["playlist"], (31, 47, 34, 37)):
            self.assertEqual(editor.controls["Menu:" + heading][0], QRect(x, 18, width, 16))
            x += width
        editor.hover = None
        normal = editor.grab().toImage()
        editor.hover = "Menu:File"
        hover = editor.grab().toImage()
        self.assertNotEqual(normal, hover)
        visited = []

        def switch(menu, anchor):
            style_popup(menu, editor)
            self.assertEqual(menu.font().family(), FAMILY)
            visited.append(menu.label)
            if menu.label == "File":
                self.assertNotEqual(hover, editor.grab().toImage())
                pos = editor.controls["Menu:Sort"][0].center()
                event = QMouseEvent(
                    QEvent.Type.MouseMove,
                    QPointF(85, -8),
                    QPointF(editor.mapToGlobal(pos * editor.scale)),
                    Qt.MouseButton.NoButton,
                    Qt.MouseButton.NoButton,
                    Qt.KeyboardModifier.NoModifier,
                )
                menu.mouseMoveEvent(event)

        with patch.object(self.w, "exec_menu", side_effect=switch):
            open_menu(editor)
        self.assertEqual(visited, ["File", "Sort"])
        self.assertEqual(hover, editor.grab().toImage())

    def test_translated_headings_fit_at_natural_width(self):
        panel = self.open().panels["main"]
        for code in LANGS:
            self.w.s["lang"] = code
            panel.grab()
            right = 0
            for name in BARS["main"]:
                key = "Menu:" + name
                rect = panel.controls[key][0]
                self.assertEqual(panel.describe_control(key), title(self.w, name))
                self.assertEqual(panel.hit(rect.center()), key)
                self.assertGreater(rect.left(), right)
                right = rect.right()
            self.assertLess(right, panel.logical_width - 2)

    def test_fractional_menu_contrast_and_click_targets_in_the_dark_skin(self):
        desk = self.open(["playlist", "library"], ["playlist", "library"])
        desk.change("skin_scale", 130)
        self.w.s["skin_smooth"] = True
        self.w.set_colors("Good Ol' Winamp")
        for key, names in BARS.items():
            panel = desk.panels[key]
            panel.hover = "Menu:File"
            image = panel.grab().toImage()
            zoom = panel.scale * image.devicePixelRatio()
            areas = [panel.controls["Menu:" + name][0] for name in names]
            if key == "main":
                self.assertEqual([box.width() for box in areas], [31, 35, 51, 38, 37])
                areas.append(QRect(panel.logical_width - 45, 18, 45, 16))
            for box in areas:
                # A stroke should remain clearly distinct from the tinted rail
                # even on a narrow label or the highlighted first heading.
                left = round((box.x() + 2) * zoom)
                right = round((box.x() + box.width() - 2) * zoom)
                bg = luminance(image.pixelColor(left, round(26 * zoom)))

                # Headings use dark ink on the lit accent and light ink on
                # the regular dark rail. Measure contrast in either direction.
                def ratio(value, bg=bg):
                    return (max(value, bg) + 0.05) / (min(value, bg) + 0.05)

                peak = max(
                    ratio(luminance(image.pixelColor(x, y)))
                    for y in range(round(20 * zoom), round(33 * zoom))
                    for x in range(left, right)
                )
                self.assertGreater(peak, 7, (key, box))
        self.click(desk.panels["main"], "View")

    def test_menu_renders_at_physical_resolution_for_desktop_and_skin_zoom(self):
        main = self.open().panels["main"]

        def bar(dpr, zoom):
            image = QImage(531, 54, QImage.Format.Format_ARGB32_Premultiplied)
            image.setDevicePixelRatio(dpr)
            image.fill(Qt.GlobalColor.transparent)
            with QPainter(image) as p, patch.object(main, "p", p, create=True):
                p.scale(zoom, zoom)
                prepare(p, None)
                draw_bar(main)
            image.setDevicePixelRatio(1)
            return image

        for code in ("en", "ro"):
            self.w.s["lang"] = code
            self.assertEqual(bar(1, 1.5), bar(1.5, 1))

    def test_translated_captions_snap_to_the_same_physical_ink_box(self):
        def draw(dpr, zoom, text):
            image = QImage(120, 50, QImage.Format.Format_ARGB32_Premultiplied)
            image.setDevicePixelRatio(dpr)
            image.fill(Qt.GlobalColor.transparent)
            with QPainter(image) as p:
                p.scale(zoom, zoom)
                p.translate(4.5, 3.75)
                p.setClipRect(QRect(3, 0, 60, 25))
                clip, font, transform = p.clipBoundingRect(), p.font(), p.deviceTransform()
                rect = QRectF(7, 4, 39, 8)
                draw_caption(p, rect, text, "#ffffff")
                self.assertEqual((p.clipBoundingRect(), p.font()), (clip, font))
                self.assertEqual(p.deviceTransform(), transform)
            image.setDevicePixelRatio(1)
            ink = QRect()
            for y in range(image.height()):
                for x in range(image.width()):
                    if image.pixel(x, y):
                        ink |= QRect(x, y, 1, 1)
            self.assertFalse(ink.isEmpty())
            self.assertTrue(transform.mapRect(rect).toRect().contains(ink))
            return image

        for text in ("VIDEO/VIS", "Bibliotecă", "アルバムアート"):
            self.assertEqual(draw(1, 1.875, text), draw(1.5, 1.25, text))

    def test_only_floating_library_keeps_search_focus_when_host_toggles(self):
        w = self.w
        desk = self.open(["library"], ["library"])
        library = desk.panels["library"]
        w.switch("Library")
        desk.toggle_main()
        self.assertTrue(QTest.qWaitForWindowExposed(library, 1500))
        library.activateWindow()
        w.search.setFocus()
        wait_for(w.search.hasFocus)
        QTest.keyClick(QApplication.focusWidget(), Qt.Key.Key_A)
        for hidden, key, text in [(False, Qt.Key.Key_B, "ab"), (True, Qt.Key.Key_C, "abc")]:
            QTest.keyClick(
                QApplication.focusWidget(), Qt.Key.Key_W, Qt.KeyboardModifier.AltModifier
            )
            self.assertEqual(desk.host_hidden, hidden)
            self.assertEqual(w.isVisible(), not hidden)
            self.assertTrue(QTest.qWaitForWindowExposed(library, 1500))
            QTest.qWait(120)
            wait_for(w.search.hasFocus)
            QTest.keyClick(QApplication.focusWidget(), key)
            self.assertEqual(w.search.text(), text)

    def test_keyboard_reaches_all_headings_on_focused_detached_editor(self):
        desk = self.open(["playlist"], ["playlist"])
        editor = desk.panels["playlist"]
        desk.toggle_main()
        self.assertTrue(QTest.qWaitForWindowExposed(editor))
        editor.activateWindow()
        editor.setFocus()
        wait_for(lambda: desk.focus_key() == "playlist")
        titles = []

        def keys(menu, point):
            self.assertIs(menu.parent(), editor)
            titles.append(menu.title())
            if len(titles) < 4:
                QTest.keyClick(menu, Qt.Key.Key_Right)
            elif len(titles) == 4:
                QTest.keyClick(menu, Qt.Key.Key_Left)

        with patch.object(self.w, "exec_menu", keys):
            QTest.keyClick(editor, Qt.Key.Key_F, Qt.KeyboardModifier.AltModifier)
        self.assertEqual(titles, ["File", "Playlist", "Sort", "Help", "Sort"])
        self.assertTrue(desk.main_hidden)

    def test_view_toggles_modules_and_selects_visual_mode(self):
        w = self.w
        desk = self.open(["playlist"])
        panel = desk.panels["main"]
        items = self.click(panel, "View")
        self.assertTrue(items["Playlist Editor\tAlt+E"].isChecked())
        self.assertFalse(items["Equalizer\tAlt+G"].isChecked())
        self.assertFalse(items["Video\tAlt+V"].isChecked())
        items["Equalizer\tAlt+G"].trigger()
        self.assertTrue(desk.panels["eq"].isVisible())
        items = self.click(panel, "View")
        self.assertTrue(items["Equalizer\tAlt+G"].isChecked())
        modes = actions(items["Visualizations\tCtrl+Shift+K"].menu())
        active = "Waveform" if w.scope.waveform else "Spectrum"
        other = "Spectrum" if w.scope.waveform else "Waveform"
        self.assertTrue(modes[active].isChecked())
        self.assertFalse(modes[other].isChecked())
        modes[active].trigger()
        self.assertEqual(w.scope.waveform, active == "Waveform")
        modes[other].trigger()
        self.assertEqual(w.scope.waveform, other == "Waveform")

    def test_video_shortcut_before_opening_a_movie_and_visualizer_switch(self):
        w = self.w
        main = self.open().panels["main"]
        items = self.click(main, "View")
        self.assertEqual(
            list(items),
            [
                "Playlist Editor\tAlt+E",
                "Video\tAlt+V",
                "Media Library\tAlt+L",
                "Visualizations\tCtrl+Shift+K",
                "Equalizer\tAlt+G",
                "Album Art\tAlt+A",
            ],
        )
        items["Video\tAlt+V"].trigger()
        self.assertTrue(main.expanded and main.video_page)
        self.assertTrue(self.click(main, "View")["Video\tAlt+V"].isChecked())
        self.assertIn("Open video", main.controls)
        QTest.keyClick(main, Qt.Key.Key_V, Qt.KeyboardModifier.AltModifier)
        self.assertFalse(main.expanded)
        QTest.keyClick(main, Qt.Key.Key_V, Qt.KeyboardModifier.AltModifier)
        self.assertTrue(main.expanded and main.video_page)
        keys = Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier
        QTest.keyClick(main, Qt.Key.Key_K, keys)
        self.assertTrue(main.expanded)
        self.assertFalse(main.video_page)
        QTest.keyClick(main, Qt.Key.Key_K, keys)
        self.assertFalse(main.expanded)
        self.assertFalse(w.video_seen)

    def test_moving_from_options_to_the_visualizer_does_not_open_a_menu(self):
        desk = self.open()
        main = desk.panels["main"]
        main.toggle_drawer()
        main.grab()
        self.assertIn("Drawer:Previous", main.controls)

        # Drawer controls below the headings must never reach the popup factory.
        def hover(menu, anchor):
            point = main.controls["Drawer:Previous"][0].center()
            event = QMouseEvent(
                QEvent.Type.MouseMove,
                QPointF(-50, 5),
                QPointF(main.mapToGlobal(point * main.scale)),
                Qt.MouseButton.NoButton,
                Qt.MouseButton.NoButton,
                Qt.KeyboardModifier.NoModifier,
            )
            menu.mouseMoveEvent(event)
            self.assertIsNone(menu.next_label)

        with patch.object(self.w, "exec_menu", side_effect=hover) as show:
            open_menu(main, "Options")
            show.assert_called_once()
            open_menu(main, "Previous")
            show.assert_called_once()

    def test_video_and_artwork_commands_follow_the_current_source(self):
        w = self.w
        panel = self.open().panels["main"]
        w.queue[:] = [DEMO]
        with (
            patch.object(w, "video_seen", True),
            patch.object(w, "video_visible", return_value=True),
            patch.object(w, "toggle_video") as toggle,
            patch.object(w.art, "art", QPixmap(32, 32)),
            patch.object(w, "edit_tags") as info,
        ):
            items = self.click(panel, "View")
            self.assertTrue(items["Video\tAlt+V"].isChecked())
            items["Video\tAlt+V"].trigger()
            toggle.assert_called_once()
            self.click(panel, "File")["Album Art · File info…"].trigger()
            info.assert_called_once_with(DEMO)
            w.queue[:] = ["https://example.test/stream"]
            self.assertFalse(any("File info" in key for key in self.click(panel, "File")))

    def test_editor_sorts_and_exports_queue_while_browsing_a_named_playlist(self):
        w = self.w
        editor = self.open(["playlist", "library"]).panels["playlist"]
        w.queue[:] = ["/tmp/c.mp3", "/tmp/b.mp3", "/tmp/a.mp3"]
        w.name_playlist("Friends & family", [DEMO])
        editor.select([0])
        self.click(editor, "Sort")["Filename"].trigger()
        self.assertEqual(w.queue, ["/tmp/a.mp3", "/tmp/b.mp3", "/tmp/c.mp3"])
        self.assertEqual(list(editor.selection), [2])
        self.click(editor, "Playlist")["Invert selection\tCtrl+I"].trigger()
        self.assertEqual(sorted(editor.selection), [0, 1])
        with patch.object(w, "export") as export:
            items = self.click(editor, "File")
            items["Save playlist\tCtrl+S"].trigger()
            export.assert_called_once_with(queue=True)
        self.assertEqual(w.collection(), [DEMO])
        self.assertIn("Friends && family", actions(items["Playlists"].menu()))

    def test_file_play_options_and_help_dispatch_existing_commands(self):
        w = self.w
        panel = self.open().panels["main"]
        with patch.object(w, "files") as files:
            self.click(panel, "File")["Open files\tCtrl+O"].trigger()
            files.assert_called_once_with(True)
        prev = w.s["shuffle"]
        self.click(panel, "Play")["Shuffle\tS"].trigger()
        self.assertNotEqual(w.s["shuffle"], prev)
        self.assertEqual(self.click(panel, "Play")["Shuffle\tS"].isChecked(), not prev)
        with patch.object(w, "preferences") as settings:
            self.click(panel, "Options")["Settings\tCtrl+P"].trigger()
            settings.assert_called_once()
        with patch.object(w, "help") as help_dialog:
            self.click(panel, "Help")["Shortcuts\tF1"].trigger()
            help_dialog.assert_called_once()
