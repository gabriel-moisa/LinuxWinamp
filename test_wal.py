"""Small, synthetic Modern skin packages with no imported artwork or scripts."""

import os
import zipfile
from unittest.mock import patch

from PyQt6.QtCore import QBuffer, QEvent, QIODevice, QPoint, QPointF, QRect, Qt
from PyQt6.QtGui import QColor, QImage, QMouseEvent, QPainter
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QMenu, QMessageBox

from panel_layout import BENTO, fit
from skin import MODERN, Skin, installed
from skin_manager import copy_skin, managed, show_manager
from test_linxamp import WindowCase, wait_for
from wal import Unsupported

XML = """<?xml version="1.0" encoding="UTF-8"?>
<WinampAbstractionLayer version="1.3">
 <skininfo><name>Test</name><author>A &amp; B</author><description>Local preview.</description></skininfo>
 <elements>
  <bitmap id="base" file="images/test.png" x="0" y="0" w="20" h="20"/>
  <bitmap id="play" file="images/test.png" x="20" y="0" w="20" h="20"/>
  <bitmap id="over" file="images/test.png" x="40" y="0" w="20" h="20"/>
  <bitmap id="down" file="images/test.png" x="60" y="0" w="20" h="20"/>
  <bitmap id="mask" file="images/test.png" x="80" y="0" w="20" h="20"/>
 </elements>
 <groupdef id="controls" w="354" h="40">
  <button action="play" image="play" hoverimage="over" downimage="down" mask="mask" x="15" y="10"/>
  <button action="vis" image="play" x="55" y="10"/>
  <togglebutton action="mute" image="play" activeimage="down" x="-35" y="10" relatx="1"/>
 </groupdef>
 <container id="main">
  <layout id="normal" w="354" h="129" background="base">
   <layer image="down" alpha="128" x="10" y="8" w="-20" h="20" relatw="1"/>
   <group id="controls" y="50" w="0" relatw="1"/>
   <text display="time" x="12" y="10" w="64" h="16" color="#ffffff"/>
   <text display="songname" x="77" y="10" w="-92" relatw="1" h="16" color="#ffffff"/>
  </layout>
 </container>
</WinampAbstractionLayer>"""


def sprites():
    image = QImage(100, 20, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    with QPainter(image) as p:
        for i, color in enumerate(("#121418", "#f02010", "#13e022", "#3310cc", "#ffffff")):
            p.fillRect(20 * i + (4 if i == 4 else 0), 0, 20, 20, QColor(color))
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.save(buf, "PNG"):
        raise ValueError("PNG")
    return bytes(buf.data())


class StaticWal(WindowCase):
    def setUp(self):
        super().setUp()
        env = patch.dict(os.environ, XDG_DATA_HOME=str(self.root / "private"))
        env.start()
        self.addCleanup(env.stop)
        self.archive = self.root / "Example.WAL"

    def package(self, xml=XML, extra=(), sheet=None):
        with zipfile.ZipFile(self.archive, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("Skin/SKIN.XML", xml)
            z.writestr("Skin/Images/Test.PNG", sprites() if sheet is None else sheet)
            for name, data in extra:
                z.writestr(name, data)
        return str(self.archive)

    def move_pointer(self, panel, point):
        if not self.app.platformName().startswith("wayland"):
            QTest.mouseMove(panel, point)
            return
        # Wayland does not allow clients to warp the desktop pointer.
        pos = QPointF(point)
        self.app.sendEvent(
            panel,
            QMouseEvent(
                QEvent.Type.MouseMove,
                pos,
                panel.mapToGlobal(pos),
                Qt.MouseButton.NoButton,
                Qt.MouseButton.NoButton,
                Qt.KeyboardModifier.NoModifier,
            ),
        )

    def test_static_paint_live_labels_pointer_mask_states_and_anchors_at_two_scales(self):
        w = self.w
        w.s.update(skin_panels=[], skin_scale=100, transparency=0)
        w.transparency = 0
        w.open_items([self.package()])
        desk = w.desk
        self.assertIsNotNone(desk.skin.wal)
        main = desk.panels["main"]
        for scale, width in ((100, 354), (150, 520)):
            desk.set_scale("main", scale)
            desk.resize_panel("main", round(width * scale / 100), None)
            self.app.processEvents()
            main.grab()
            self.assertEqual(main.logical_width, width)
            self.assertEqual(main.controls["Mute"][0], QRect(width - 35, 95, 20, 20))
            self.assertEqual(main.controls["Play"][0], QRect(15, 95, 20, 20))
            self.assertIsNone(main.hit(QPoint(16, 105)))
            self.assertEqual(main.hit(QPoint(25, 105)), "Play")
            self.assertIn("clock", main.fields)
            self.assertIn("title", main.fields)
            self.assertNotIn("seek", main.fields)

            def pixel(point):
                return (
                    main.grab()
                    .toImage()
                    .pixelColor(point * main.scale * main.devicePixelRatioF())
                    .name()
                )

            point = QPoint(25, 105)
            self.move_pointer(main, QPoint(10, 45) * main.scale)
            self.assertEqual(pixel(point), "#f02010")
            self.assertEqual(pixel(QPoint(16, 105)), "#121418")
            self.assertNotIn(pixel(QPoint(width - 13, 45)), ("#121418", "#3310cc"))
            self.move_pointer(main, point * main.scale)
            wait_for(lambda: main.hover == "Play")
            self.assertEqual(pixel(point), "#13e022")
            QTest.mousePress(main, Qt.MouseButton.LeftButton, pos=point * main.scale)
            self.assertEqual(pixel(point), "#3310cc")
            QTest.mouseRelease(main, Qt.MouseButton.LeftButton, pos=QPoint(17, 105) * main.scale)
            self.assertEqual(w.engine.state, "Stopped")
            mute = main.controls["Mute"][0].center()
            QTest.mouseClick(main, Qt.MouseButton.LeftButton, pos=mute * main.scale)
            self.assertTrue(w.s["mute"])
            self.assertEqual(pixel(mute), "#3310cc")
            QTest.mouseClick(main, Qt.MouseButton.LeftButton, pos=mute * main.scale)
        QTest.mouseClick(main, Qt.MouseButton.LeftButton, pos=point * main.scale)
        wait_for(lambda: w.engine.state == "Playing")
        QTest.mouseClick(
            main,
            Qt.MouseButton.LeftButton,
            pos=main.controls["Visualizations"][0].center() * main.scale,
        )
        main.grab()
        self.assertIn("drawer", main.fields)
        self.assertEqual(main.controls["Play"][0].y(), 95 + w.s["modern_vis_height"])
        self.assertEqual(main.controls["WAL:Visualizations"][0].y(), 95 + w.s["modern_vis_height"])
        self.assertEqual(main.controls["Visualizations"][0].y(), 35)
        QTest.mouseClick(
            main,
            Qt.MouseButton.LeftButton,
            pos=main.controls["WAL:Visualizations"][0].center() * main.scale,
        )
        self.assertFalse(main.expanded)
        w.set_skin(MODERN)
        main.grab()
        self.assertIn("seek", main.fields)
        self.assertIn("Config", main.controls)

    def test_preview_managed_copy_rename_and_reopen(self):
        w = self.w
        self.package()
        w.start(0)
        wait_for(lambda: w.engine.state == "Playing")
        current = w.engine.current
        copied = copy_skin(w.s, self.archive)
        self.assertEqual(installed(w.s), [copied])
        self.assertTrue(managed(w.s, copied))
        dialog = show_manager(w)
        self.assertIn("A & B", dialog.info.toPlainText())
        self.assertFalse(dialog.preview.pixmap().isNull())
        self.assertTrue(dialog.use.isEnabled())
        self.assertIsNone(w.desk)
        dialog.save_copy(copied, "New")
        renamed = copied.with_name("New.wal")
        self.assertEqual(dialog.current(), renamed)
        self.assertTrue(self.archive.is_file())
        self.assertFalse(copied.exists())
        dialog.use_skin()
        self.assertEqual(w.s["skin"], str(renamed))
        self.assertIs(w.engine.current, current)
        w = self.reopen()
        self.assertEqual(w.desk.skin.wal.author, "A & B")
        self.assertTrue(managed(w.s, renamed))

    def test_bad_wal_in_folder_does_not_hide_valid_archive_or_classic_skins(self):
        self.package()
        self.w.s["skin_folder"] = str(self.root)
        (self.root / "text.wal").write_bytes(b"not an archive")
        classic = self.root / "prior.wsz"
        classic.touch()
        self.assertEqual(installed(self.w.s), [self.archive, classic])

    def test_scripted_skin_cannot_replace_the_active_player(self):
        w = self.w
        w.set_skin(MODERN)
        w.start(0)
        wait_for(lambda: w.engine.state == "Playing")
        skin = w.desk.skin
        deck = w.engine.current
        source = self.package(extra=[("Skin/scripts/trick.MAKI", b"")])
        with patch.object(QMessageBox, "warning") as warning:
            w.set_skin(source)
            self.assertIn("requires scripts", warning.call_args.args[2])
        self.assertIs(w.desk.skin, skin)
        self.assertEqual(w.s["skin"], MODERN)
        self.assertIs(w.engine.current, deck)
        self.assertRaises(Unsupported, copy_skin, w.s, self.archive)
        self.assertFalse(installed(w.s))

    def test_unsupported_markup_and_malformed_packages_fail_closed(self):
        for old, new in (
            ("<skininfo>", '<script file="a.maki"/><skininfo>'),
            ("<elements>", '<include file="a.xml"/><elements>'),
            ('action="play"', 'action="shell"'),
            ('action="play"', 'action="play" param="open"'),
            ('id="main"', 'id="secondary"'),
            ('id="normal"', 'id="windowshade"'),
        ):
            with self.subTest(new=new), self.assertRaises(Unsupported):
                Skin(self.package(XML.replace(old, new)))
        for data in (
            XML.replace("images/test.png", "https://invalid.test/image.png"),
            XML.replace('x="80"', 'x="90"'),
            XML.replace('y="50"', 'y="150"'),
            XML.replace(
                '<groupdef id="controls" w="354" h="40">',
                '<groupdef id="controls" w="354" h="40"><group id="controls"/>',
            ),
            XML.replace(
                "<WinampAbstractionLayer",
                '<!DOCTYPE x [<!ENTITY x "test">]><WinampAbstractionLayer',
            ),
            XML.replace("images/test.png", "../outside.png"),
            XML.replace("images/test.png", "missing.png"),
            XML[:100],
            "<x/>",
            "a" * 140000,
        ):
            with self.subTest(data=data[:60]), self.assertRaises(ValueError):
                Skin(self.package(data))
        for name in (
            "Skin/../x.png",
            "Skin/skin.xml",
            "/tmp/file.png",
            "Skin/foo.js",
            "Skin/other.exe",
        ):
            with self.subTest(name=name), self.assertRaises(ValueError):
                Skin(self.package(extra=[(name, b"")]))
        with self.assertRaises(ValueError):
            Skin(self.package(sheet=b"not a PNG"))

    def test_bento_combines_existing_modules_and_handles_fractional_zoom(self):
        w = self.w
        w.s.update(skin_scale=100, skin_floating=["library"])
        w.set_skin(MODERN)
        d = w.desk
        panels = d.panels.copy()
        engine = w.engine
        w.start(0)
        wait_for(lambda: w.engine.state == "Playing")
        deck = engine.current
        menu = QMenu(w)
        d.layout_menu(menu)
        next(a for a in menu.actions() if a.text() == "Bento").trigger()
        self.assertEqual(w.s["skin_layout"], BENTO)
        self.assertEqual(w.view, "Library")
        wait_for(w.table.isVisible)
        self.assertEqual(d.panels, panels)
        self.assertTrue(all(not p.isWindow() for p in panels.values()))
        for scale in (100, 125, 175):
            for width in (800, 1440, 1920):
                zone = QRect(0, 0, width, 900)
                _, rects, _ = fit(dict(w.s, skin_scale=scale), zone)
                player, library, playlist = (rects[key] for key in ("main", "library", "playlist"))
                self.assertEqual(player.bottom() + 1, library.top())
                self.assertEqual(library.top(), playlist.top())
                self.assertEqual(library.bottom(), playlist.bottom())
                self.assertEqual(library.right() + 1, playlist.left())
                self.assertEqual(player.right(), playlist.right())
                self.assertTrue(all(zone.contains(r) for r in rects.values()))
        d.detach("playlist")
        self.assertTrue(panels["playlist"].isWindow())
        d.dock("playlist")
        self.assertFalse(panels["playlist"].isWindow())
        self.assertIs(w.engine, engine)
        self.assertIs(w.engine.current, deck)
        self.assertEqual(self.reopen().s["skin_layout"], BENTO)
