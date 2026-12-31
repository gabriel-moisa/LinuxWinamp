"""Real filters, shortcuts and shared Library controls in Modern Silver."""

from pathlib import Path
from shutil import copyfile
from threading import Event, get_ident
from unittest.mock import patch

from PyQt6.QtCore import QEvent, QPoint, QPointF, Qt
from PyQt6.QtGui import QEnterEvent, QHoverEvent, QImage, QMouseEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QStyle, QStyleOptionButton

import smart
import themes
from columns import FIELDS
from media import DEMO, cover, mutagen
from modern_art import luminance
from modern_controls import theme_hover
from modern_library import _palette
from skin import MODERN
from test_linxamp import WindowCase, wait_for
from ui_graphics import FAMILY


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
        self.assertEqual(self.nav.y(), round(40 * panel.scale))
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

    def songs(self):
        w = self.w
        rows = [str(self.root / f"{n}.mp3") for n in range(3)]
        w.s["library"] = rows
        for n, (artist, album) in enumerate(
            (("Acorn", "One"), ("Acorn", "Two"), ("Leaf", "Three"))
        ):
            w.lookup[rows[n]] = dict(w.info(), title=f"Track {n}", artist=artist, album=album)
        self.open()
        self.click("Library")
        return rows

    def test_library_heading_order_is_visual_and_restored_when_leaving_the_skin(self):
        w = self.w
        header = w.table.horizontalHeader()

        def fields():
            return [FIELDS[header.logicalIndex(i)] for i in range(header.count())]

        before = fields()
        self.songs()
        self.assertEqual(fields()[:4], ["artist", "title", "album", "length"])
        self.click(("kind", "audio"))
        self.assertEqual(fields()[:4], ["artist", "album", "tracknumber", "title"])
        self.click("Queue")
        self.assertEqual(fields(), before)
        self.click("Library")
        w.set_skin("")
        self.assertEqual(fields(), before)

    def test_browser_panes_share_artist_album_and_keyboard_filters(self):
        w = self.w
        self.songs()
        self.click(("kind", "audio"))
        controls = self.panel.contents
        artist, album = controls.browsers.values()
        self.assertTrue(artist.isVisible() and album.isVisible())
        self.assertEqual(artist.accessibleName(), w.t("Artist"))
        volume = w.s["volume"]
        for browser, row in ((artist, 1), (album, 2)):
            index = browser.model().index(row, 0)
            QTest.mouseClick(
                browser.viewport(),
                Qt.MouseButton.LeftButton,
                pos=browser.visualRect(index).center(),
            )
        self.assertEqual(w.library_bar.values["album"], "Two")
        self.assertEqual(w.visible, [1])
        QTest.keyClick(artist, Qt.Key.Key_Down)
        self.assertEqual(w.visible, [2])
        self.assertEqual(w.s["volume"], volume)
        self.assertEqual(album.currentIndex().row(), 0)
        self.click("Library")
        self.assertFalse(controls.panes.isVisible())
        self.assertEqual(list(w.visible), [0, 1, 2])

    def test_audio_counts_follow_search_genre_tags_and_selected_artist(self):
        w = self.w
        rows = self.songs()
        for src, year, genre in zip(
            rows, ("1998-02-01", "2002", "2005"), ("Pop", "Jazz", "Pop"), strict=True
        ):
            w.lookup[src] = dict(w.lookup[src], genre=genre, date=year)
        self.click(("kind", "audio"))
        artist, album = self.panel.contents.browsers.values()

        def values(pane, row):
            return [pane.model().index(row, col).data() for col in range(3)]

        self.assertEqual(values(artist, 0), ["All (2 artists)", "3", "3"])
        self.assertEqual(values(artist, 1), ["Acorn", "2", "2"])
        self.assertEqual(values(album, 1), ["One", "1", "1998"])
        artist.setCurrentIndex(artist.model().index(1, 0))
        self.assertEqual(values(album, 0), ["All (2 albums)", "2", ""])
        self.assertEqual(values(artist, 2), ["Leaf", "1", "1"])
        w.search.setText("Track 1")
        self.assertEqual(values(artist, 0), ["All (1 artist)", "1", "1"])
        self.assertEqual(values(album, 0), ["All (1 album)", "1", ""])
        self.assertEqual(w.visible, [1])
        w.search.setText("no match")
        self.assertEqual(values(artist, 0)[2], "0")
        self.assertEqual(values(album, 0)[1], "0")
        w.search.clear()
        w.library_bar.combos["genre"].setCurrentText("Pop")
        self.assertEqual(values(artist, 0), ["All (2 artists)", "2", "2"])
        w.lookup[rows[2]] = dict(w.lookup[rows[2]], artist="Acorn", album="One")
        w.refresh()
        self.assertEqual(values(artist, 1), ["Acorn", "1", "2"])
        self.assertEqual(values(album, 1), ["One", "2", "—"])

    def test_audio_sort_keeps_source_selection_and_does_not_reorder_library(self):
        rows = self.songs()
        self.click(("kind", "audio"))
        artist = self.panel.contents.browsers["artist"]
        header = artist.header()
        self.app.processEvents()
        order = rows.copy()
        artist.setCurrentIndex(artist.model().index(1, 0))
        for first in ("Leaf", "Acorn"):
            point = QPoint(header.sectionViewportPosition(2) + 10, header.height() // 2)
            QTest.mouseClick(header.viewport(), Qt.MouseButton.LeftButton, pos=point)
            self.assertEqual(artist.model().index(1, 0).data(), first)
            self.assertEqual(artist.currentIndex().data(), "Acorn")
            self.assertEqual(self.w.visible, [0, 1])
            self.assertEqual(artist.model().index(0, 0).data(), "All (2 artists)")
        self.assertEqual(self.w.s["library"], order)
        artist.setCurrentIndex(artist.model().index(2, 1))
        self.assertEqual(self.w.visible, [2])

    def test_audio_tools_and_local_media_details_use_selected_track(self):
        w = self.w
        with patch.object(w, "choose_columns") as columns:
            rows = self.songs()
            w.lookup[rows[2]] = dict(w.lookup[rows[2]], length=91, bitrate=192, fmt="AAC")
            w.refresh()
            w.focus_list(2)
            c = self.panel.contents
            self.assertEqual(c.artist.full, "Leaf")
            self.assertEqual(c.duration.full, "1:31")
            self.assertEqual(c.format.full, "AAC")
            self.assertEqual(c.bitrate.full, "192 kbps")
            self.click(("kind", "audio"))
            self.assertTrue(all(tool.isVisible() and tool.accessibleName() for tool in c.tools))
            self.assertEqual(self.nav.font().family(), FAMILY)
            for tool in c.tools:
                option = QStyleOptionButton()
                option.initFrom(tool)
                content = tool.style().subElementRect(
                    QStyle.SubElement.SE_PushButtonContents, option, tool
                )
                self.assertGreaterEqual(content.width(), tool.iconSize().width())
                self.assertGreaterEqual(content.height(), tool.iconSize().height())
            c.tools[0].click()
            self.assertFalse(c.details.isVisible())
            c.tools[0].click()
            self.assertTrue(c.details.isVisible())
            c.tools[1].click()
            self.assertTrue(w.library_bar.isVisible())
            c.tools[2].click()
            columns.assert_called_once()
            self.click("Queue")
            self.assertTrue(all(tool.isHidden() for tool in c.tools))

    def test_default_sidebar_fits_and_long_saved_names_can_scroll(self):
        self.open()
        self.panel.desk.set_scale("library", 100)
        self.panel.desk.resize_panel("library", 708, 400)
        self.app.processEvents()
        self.assertLessEqual(self.nav.sizeHintForColumn(0), self.nav.viewport().width())
        name = "A long saved filter " * 7
        self.w.s["smart_views"][name] = smart.view(smart.group(smart.rule()))
        self.w.refresh()
        self.app.processEvents()
        self.assertGreater(self.nav.horizontalScrollBar().maximum(), 0)
        self.assertEqual(self.nav.links[("saved", name)].toolTip(0), name)

    def test_sidebar_fits_wider_linux_fallback_font(self):
        with patch("modern_library.FAMILY", "DejaVu Sans"):
            self.open()
            self.panel.desk.set_scale("library", 100)
            self.panel.desk.resize_panel("library", 708, 400)
            self.app.processEvents()
            self.assertLessEqual(self.nav.sizeHintForColumn(0), self.nav.viewport().width())
            self.assertGreaterEqual(self.w.bottom.width(), 480)

    def test_large_audio_browser_does_not_recount_during_playback_sync(self):
        w = self.w
        rows = w.s["library"] = [f"/test/{i}.mp3" for i in range(17000)]
        info = w.info()
        for i, src in enumerate(rows):
            w.lookup[src] = dict(info, artist=f"Artist {i % 100}", album=f"Album {i % 500}")
        self.open()
        self.click(("kind", "audio"))
        artist, album = self.panel.contents.browsers.values()
        self.assertEqual(artist.model().index(1, 1).data(), "5")
        self.assertEqual(artist.model().index(1, 2).data(), "170")
        with (
            patch.object(artist.model(), "rebuild") as artists,
            patch.object(album.model(), "rebuild") as albums,
        ):
            for _ in range(5):
                w.sync()
            artists.assert_not_called()
            albums.assert_not_called()

    def test_search_details_play_and_enqueue_use_visible_or_selected_rows(self):
        w = self.w
        rows = self.songs()
        controls = self.panel.contents
        self.assertTrue(controls.details.isVisible())
        w.focus_list(2)
        self.assertEqual(controls.title.full, "Track 2")
        controls.info.click()
        self.assertTrue(controls.details.isHidden())
        controls.info.click()
        w.search.setText("Track 1")
        self.assertEqual(w.visible, [1])
        previous = w.queue.copy()
        controls.enqueue.click()
        self.assertEqual(w.queue, previous + [rows[1]])
        with patch.object(w, "play_rows") as play:
            controls.play.click()
            play.assert_called_once_with([rows[1]], 0)
            controls.clear.click()
            self.assertFalse(w.search.text())
            self.assertEqual(list(w.visible), [0, 1, 2])
            w.select_rows([0, 2])
            controls.play.click()
            play.assert_called_with([rows[0], rows[2]], 0, titles={})
        w.search.setText("missing")
        self.assertFalse(controls.play.isEnabled() or controls.enqueue.isEnabled())

    def test_selected_art_uses_embedded_then_folder_without_touching_playback(self):
        from mutagen.id3 import APIC

        w = self.w
        image = QImage(800, 400, QImage.Format.Format_RGB32)
        image.fill(0xFF881122)
        self.assertTrue(image.save(str(self.root / "Folder.png")))
        image.fill(0xFF008855)
        embedded = self.root / "embedded.png"
        self.assertTrue(image.save(str(embedded)))
        for i in range(3):
            copyfile(DEMO, self.root / f"{i}.mp3")
        tagged = mutagen.File(self.root / "1.mp3")
        tagged.tags.add(APIC(mime="image/png", type=3, data=embedded.read_bytes()))
        tagged.save()
        rows = self.songs()
        thumb = self.panel.contents.cover
        preview = thumb.preview
        self.app.processEvents()
        self.assertGreater(thumb.height(), 30)
        playback = w.src, w.engine.current, w.art.request
        w.focus_list(1)
        QTest.mouseClick(thumb, Qt.MouseButton.LeftButton)
        dialog = w.album_window
        self.assertTrue(dialog.isVisible())
        wait_for(lambda: not preview.pixmap.isNull() and not dialog.preview.pixmap.isNull())
        self.assertEqual(preview.source, rows[1])
        self.assertEqual(preview.pixmap.width(), 512)
        self.assertEqual(preview.pixmap.height(), 256)
        self.assertEqual(preview.pixmap.toImage().pixelColor(0, 0).name(), "#008855")
        key = preview.pixmap.cacheKey()
        self.assertEqual(key, dialog.preview.pixmap.cacheKey())
        w.focus_list(2)
        self.assertTrue(preview.pixmap.isNull() and dialog.preview.pixmap.isNull())
        wait_for(lambda: not dialog.preview.pixmap.isNull())
        self.assertEqual(dialog.preview.pixmap.toImage().pixelColor(0, 0).name(), "#881122")
        w.focus_list(1)
        self.assertEqual(key, preview.pixmap.cacheKey())
        self.assertEqual(key, dialog.preview.pixmap.cacheKey())
        self.assertEqual(playback, (w.src, w.engine.current, w.art.request))
        w.search.setText("absent")
        self.assertIsNone(preview.source)
        dialog.close()

    def test_late_cover_cannot_replace_newer_selection_and_streams_skip_reader(self):
        w = self.w
        rows = self.songs()
        w.art_pool.waitForDone()
        preview = self.panel.contents.cover.preview
        image = QImage(80, 80, QImage.Format.Format_RGB32)
        for idx, value in enumerate((0xFFFF0000, 0xFF00FF00, 0xFF0000FF)):
            path = Path(rows[idx])
            path.touch()
            image.fill(value)
            self.assertTrue(image.save(str(path.with_suffix(".png"))))
        started, release = Event(), Event()
        calls = []

        def delayed(src):
            calls.append((src, get_ident()))
            if src == rows[1]:
                started.set()
                release.wait(5)
            return cover(src)

        with patch("widgets.cover", side_effect=delayed):
            try:
                w.focus_list(1)
                wait_for(started.is_set)
                w.focus_list(2)
                wait_for(lambda: not preview.pixmap.isNull())
            finally:
                release.set()
            wait_for(lambda: not w.art_pool.activeThreadCount())
            QTest.qWait(20)
            self.assertEqual(preview.pixmap.toImage().pixelColor(0, 0).name(), "#0000ff")
            self.assertTrue(all(thread != get_ident() for _, thread in calls))
            w.s["library"] = ["https://example.test/stream"]
            w.refresh()
            QTest.qWait(120)
            self.assertTrue(preview.pixmap.isNull())
            self.assertTrue(all(src in rows for src, _ in calls))

    def test_library_menu_and_temporary_controls_leave_shared_layout_intact(self):
        w = self.w
        original = w.bottom.layout().count()
        self.songs()
        controls = self.panel.contents
        with patch.object(w, "exec_menu") as show:
            controls.library.click()
        menu, anchor = show.call_args.args
        self.assertIs(anchor, controls.library)
        self.assertIs(menu.parent(), self.panel)
        next(a for a in menu.actions() if a.text().strip() == "Filters").trigger()
        self.assertTrue(w.library_bar.isVisible())
        self.assertTrue(w.library_bar.picker.isVisible())
        for _ in range(2):
            w.set_skin("")
            self.app.processEvents()
            self.assertEqual(w.bottom.layout().count(), original)
            self.assertTrue(w.search.isClearButtonEnabled())
            self.assertTrue(w.search_icon.isVisible())
            self.assertTrue(w.columns_btn.isVisible())
            self.assertFalse(w.empty.styleSheet())
            self.assertEqual(w.search.placeholderText(), w.t("Search"))
            w.set_skin(MODERN)
            self.app.processEvents()
            self.assertEqual(w.bottom.layout().count(), original + 2)

    def test_library_disclosure_and_both_scroll_arrow_targets(self):
        w = self.w
        w.s["library"] = [str(self.root / f"{n}.mp3") for n in range(120)]
        self.open()
        self.click("Library")
        self.assertTrue(self.nav.links["Library"].isExpanded())
        self.click("Library")
        self.assertFalse(self.nav.links["Library"].isExpanded())
        self.click("Library")
        self.assertTrue(self.nav.links["Library"].isExpanded())
        self.app.processEvents()
        bar = w.table.verticalScrollBar()
        self.assertTrue(bar.isVisible())
        bar.setValue(0)
        QTest.mouseClick(bar, Qt.MouseButton.LeftButton, pos=QPoint(6, bar.height() - 7))
        self.assertGreater(bar.value(), 0)
        QTest.mouseClick(bar, Qt.MouseButton.LeftButton, pos=QPoint(6, 6))
        self.assertEqual(bar.value(), 0)

    def test_live_color_changes_restyle_sidebar_table_and_details_together(self):
        w = self.w
        self.songs()
        row = w.table.verticalHeader().defaultSectionSize()
        contents = self.panel.contents
        for name in ("Good Ol' Winamp", "Glacier", "Midnight", ""):
            w.set_colors(name)
            self.app.processEvents()
            ui = _palette(w.colors)
            self.assertEqual(row, w.table.verticalHeader().defaultSectionSize())
            self.assertEqual(w.table.model().muted.name(), ui["text"])
            self.assertEqual(w.table.model().accent.name(), ui["accent"])
            self.assertEqual(w.search.palette().base().color().name(), ui["bg"])
            self.assertEqual(self.nav.palette().base().color().name(), ui["bg"])
            self.assertEqual(contents.artist.palette().windowText().color().name(), ui["text"])
            self.assertEqual(
                contents.title.palette().windowText().color().name(), ui["selected_text"]
            )
            self.assertEqual(
                contents.search_label.palette().windowText().color().name(), ui["frame_text"]
            )

    def hover_widget(self, widget, point):
        if self.app.platformName().startswith("wayland"):
            # A Wayland client cannot warp the global mouse cursor. Route
            # the same local hover event Qt would receive from the seat.
            pos = QPointF(point)
            widget.setAttribute(Qt.WidgetAttribute.WA_UnderMouse)
            self.app.sendEvent(
                widget,
                QEnterEvent(pos, widget.mapTo(widget.window(), pos), widget.mapToGlobal(pos)),
            )
            self.app.sendEvent(
                widget,
                QMouseEvent(
                    QEvent.Type.MouseMove,
                    pos,
                    widget.mapToGlobal(pos),
                    Qt.MouseButton.NoButton,
                    Qt.MouseButton.NoButton,
                    Qt.KeyboardModifier.NoModifier,
                ),
            )
            for event in (QEvent.Type.HoverEnter, QEvent.Type.HoverMove):
                self.app.sendEvent(widget, QHoverEvent(event, pos, QPointF()))
        else:
            QTest.mouseMove(widget, point)

    def test_hover_colors_on_buttons_and_sidebar_keep_selection_and_pressed_state(self):
        self.songs()
        w, c = self.w, self.panel.contents
        # Keep the player clear of the test pointer on small offscreen desktops.
        self.panel.desk.dock("library")
        self.click(("kind", "audio"))
        for name in ("Good Ol' Winamp", "Glacier"):
            w.set_colors(name)
            self.app.processEvents()
            fill, _ = theme_hover(w.colors)
            for button in (c.library, c.play, c.enqueue, c.clear, *c.tools):
                if not button.isEnabled():
                    continue
                self.hover_widget(button, button.rect().center())
                wait_for(button.underMouse)
                image = button.grab().toImage()
                self.assertEqual(image.pixelColor(3, 3).name(), fill, button.accessibleName())
                button.setDown(True)
                self.assertNotEqual(button.grab().toImage().pixelColor(3, 3).name(), fill)
                button.setDown(False)
                button.setEnabled(False)
                self.assertNotEqual(button.grab().toImage().pixelColor(3, 3).name(), fill)
                button.setEnabled(True)
            nav = self.nav.viewport()
            row = self.nav.visualItemRect(self.nav.links[("kind", "video")])
            self.hover_widget(nav, row.center())
            wait_for(nav.underMouse)
            image = nav.grab().toImage()
            point = QPoint(nav.width() - 6, row.center().y()) * image.devicePixelRatio()
            self.assertEqual(image.pixelColor(point).name(), fill)
            self.assertIs(self.nav.currentItem(), self.nav.links[("kind", "audio")])

    def test_scrollbar_hover_lights_only_the_hit_arrow(self):
        w = self.w
        w.s["library"] = [str(self.root / f"{n}.mp3") for n in range(120)]
        self.open()
        self.click("Library")
        self.panel.activateWindow()
        self.app.processEvents()
        bar = w.table.verticalScrollBar()
        fill, _ = theme_hover(w.colors)
        for y in (5, bar.height() - 6):
            point = QPoint(3, y)
            self.hover_widget(bar, point)
            wait_for(lambda point=point: self.panel.contents.scroll_hover == (bar, point))
            image = bar.grab().toImage()
            z = image.devicePixelRatio()
            self.assertEqual(image.pixelColor(point * z).name(), fill)
            other = QPoint(3, bar.height() - 1 - y)
            self.assertNotEqual(image.pixelColor(other * z).name(), fill)
        self.assertEqual(bar.value(), 0)

    def test_custom_and_supplied_themes_keep_readable_text(self):
        custom = ("#909090", "#222222", "#242424", "#202020")
        for colors in (*themes.MODERN_PRESETS.values(), *themes.BUILTIN.values(), custom):
            ui = _palette(colors)
            for bg, fg in (
                ("bg", "text"),
                ("bg", "accent"),
                ("header", "header_text"),
                ("frame", "frame_text"),
                ("selected", "selected_text"),
            ):
                low, high = sorted((luminance(ui[bg]), luminance(ui[fg])))
                self.assertGreaterEqual((high + 0.05) / (low + 0.05), 4.5)
