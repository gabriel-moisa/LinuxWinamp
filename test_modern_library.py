"""Real filters, shortcuts and shared Library controls in Modern Silver."""

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest

import smart
from skin import MODERN
from test_linuxwinamp import WindowCase, wait_for


class TestModernLibrary(WindowCase):
    def open(self):
        w = self.w
        w.s.update(skin_scale=125, skin_panels=["library"], skin_floating=["library"])
        w.set_skin(MODERN)
        self.app.processEvents()
        self.panel = w.desk.panels["library"]
        self.nav = self.panel.navigation
        self.assertTrue(self.nav.isVisible())

    def click(self, key):
        item = self.nav.links[key]
        self.nav.scrollToItem(item)
        point = self.nav.visualItemRect(item).center()
        self.assertIs(self.nav.itemAt(point), item)
        QTest.mouseClick(self.nav.viewport(), Qt.MouseButton.LeftButton, pos=point)
        self.assertIs(self.nav.currentItem(), item)

    def test_sidebar_switches_media_type_and_clears_search_and_nested_filters(self):
        w = self.w
        audio = str(self.root / "song.mp3")
        video = str(self.root / "film.mp4")
        stream = "https://example.test/stream"
        w.s["library"] = [audio, video, stream]
        w.lookup[audio] = dict(w.info(), title="Audio", genre="Jazz")
        w.lookup[video] = dict(w.info(), title="Film", genre="Other", media_kind="video")
        self.open()
        queue = w.queue.copy()
        self.click(("kind", "audio"))
        self.assertEqual(list(w.visible), [0])
        bar = w.library_bar
        bar.combos["genre"].setCurrentIndex(1)
        w.search.setText("absent")
        self.assertEqual(list(w.visible), [])
        self.click(("kind", "video"))
        self.assertFalse(w.search.text())
        self.assertIsNone(bar.values["genre"])
        self.assertEqual(bar.values["kind"], "video")
        self.assertEqual(list(w.visible), [1])
        self.click(("kind", "stream"))
        self.assertEqual(list(w.visible), [2])
        self.click("Library")
        self.assertFalse(bar.filtered())
        self.assertEqual(list(w.visible), [0, 1, 2])
        self.assertEqual(w.queue, queue)

    def test_smart_views_update_both_directions_and_clear_media_restrictions(self):
        w = self.w
        self.open()
        bar = w.library_bar
        for key in smart.PRESETS:
            self.click(("preset", key))
            self.assertEqual(bar.picker.key, ("preset", key))
            self.assertEqual(bar.picker.combo.currentText(), w.t(key))
        self.click(("preset", "Liked but overlooked"))
        self.assertEqual(bar.values["kind"], "audio")
        self.assertFalse(bar.combos["kind"].isEnabled())
        self.click(("kind", "stream"))
        self.assertIsNone(bar.picker.key)
        self.assertFalse(bar.picker.timer.isActive())
        self.assertTrue(bar.combos["kind"].isEnabled())
        bar.combos["kind"].setCurrentIndex(1)
        self.assertIs(self.nav.currentItem(), self.nav.links[("kind", "audio")])
        bar.picker.use(("preset", "Most played"))
        self.assertIs(self.nav.currentItem(), self.nav.links[("preset", "Most played")])
        w.s["smart_views"]["My favorites"] = smart.view(smart.group(smart.rule()))
        w.refresh()
        self.click(("saved", "My favorites"))
        self.assertEqual(bar.picker.key, ("saved", "My favorites"))
        self.click("Library")
        self.assertFalse(bar.filtered())

    def test_tabs_and_keyboard_navigation_keep_volume_and_playback_unchanged(self):
        w = self.w
        self.open()
        for key in w.tabs:
            self.click(key)
            self.assertEqual(w.view, key)
            self.assertTrue(w.tabs[key].isChecked())
        w.switch("Library")
        self.assertIs(self.nav.currentItem(), self.nav.links["Library"])
        self.panel.activateWindow()
        self.nav.setFocus()
        wait_for(self.nav.hasFocus)
        volume = w.s["volume"]
        deck = w.engine.current
        QTest.keyClick(self.nav, Qt.Key.Key_Down)
        self.assertEqual(w.library_bar.values["kind"], "audio")
        QTest.keyClick(self.nav, Qt.Key.Key_Space)
        self.assertEqual(w.s["volume"], volume)
        self.assertIs(w.engine.current, deck)

    def test_narrow_shaded_and_classic_layouts_restore_original_tabs(self):
        w = self.w
        search_limit = w.search.maximumWidth()
        self.open()
        panel, desk = self.panel, w.desk
        self.assertTrue(all(b.isHidden() for b in w.tabs.values()))
        self.assertFalse(self.nav.geometry().intersects(w.bottom.geometry()))
        self.assertEqual(self.nav.y(), round(27 * panel.scale))
        self.assertTrue(panel.rect().contains(w.bottom.geometry()))
        self.assertGreater(w.search.maximumWidth(), search_limit)
        style = w.bottom.styleSheet()
        for _ in range(2):
            desk.resize_panel("library", 480, 290)
            self.assertTrue(self.nav.isHidden())
            self.assertTrue(all(b.isVisible() for b in w.tabs.values()))
            self.assertEqual(w.search.maximumWidth(), search_limit)
            desk.resize_panel("library", 680, 290)
            self.assertTrue(self.nav.isVisible())
            self.assertEqual(w.bottom.styleSheet(), style)
        desk.shade("library")
        self.assertFalse(w.bottom.isVisible() or self.nav.isVisible())
        desk.shade("library")
        self.assertTrue(self.nav.isVisible())
        w.set_skin(self.classic_skin())
        self.assertTrue(self.nav.isHidden())
        self.assertEqual(w.search.maximumWidth(), search_limit)
        self.assertTrue(all(b.isVisible() for b in w.tabs.values()))
        w.set_skin(MODERN)
        self.assertTrue(self.nav.isVisible())
        w.set_skin("")
        self.assertEqual(w.search.maximumWidth(), search_limit)
        self.assertTrue(all(b.isVisible() for b in w.tabs.values()))

    def test_sidebar_translates_and_survives_attachment_and_zoom(self):
        w = self.w
        self.open()
        self.click(("kind", "audio"))
        w.s["lang"] = "ro"
        w.build()
        self.assertEqual(self.nav.links["Library"].text(0), "Bibliotecă")
        self.assertEqual(self.nav.links[("preset", "Most played")].text(0), w.t("Most played"))
        self.assertFalse(self.nav.links["Queue"].icon(0).isNull())
        desk = self.panel.desk
        desk.dock("library")
        desk.set_scale("library", 150)
        desk.detach("library")
        self.assertIs(self.nav.currentItem(), self.nav.links[("kind", "audio")])
        self.assertFalse(self.nav.geometry().intersects(w.bottom.geometry()))
        self.assertTrue(self.nav.isVisible())
