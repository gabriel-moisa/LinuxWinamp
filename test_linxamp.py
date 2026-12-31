"""Integration checks with an isolated state directory and a silent audio sink."""

import base64
import json
import math
import os
import random
import subprocess
import sys
import tempfile
import unittest
import wave
import zipfile
from array import array
from itertools import pairwise
from pathlib import Path
from unittest.mock import Mock, patch

from PyQt6.QtCore import QEvent, QPoint, QRect, Qt, QTimer
from PyQt6.QtGui import QColor, QImage
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialogButtonBox,
    QDoubleSpinBox,
    QMenu,
    QMessageBox,
    QPushButton,
    QSlider,
    QSystemTrayIcon,
)

import desktop
import gnome_click
import install_deps
import launcher
import linux_session
import skin_render
import soak
import themes
from columns import DEFAULT_COLUMNS, FIELDS
from dialogs import PlayerDialog
from eq_dialog import EqualizerDialog
from equalizer import BANDS, ISO_BANDS, PRESETS, export_preset, import_presets, read_presets
from jump import Matches
from linxamp import LANGS, Window, application, classic_platform
from media import (
    AUDIO,
    DEMO,
    TRACKERS,
    VIDEO,
    VISUAL_MS,
    Deck,
    Gst,
    cover,
    expand,
    metadata,
    mutagen,
)
from panel_layout import extent, fit, seam, snap_target, tool_position
from playback_order import ShuffleOrder
from playlists import PlaylistWriter, export_list, read_playlist
from radio import StreamSession, configure_hls
from replaygain import Adjustment, choose_adjustment, comment_gains
from skin import MODERN, SHEETS, Skin
from skin_render import STYLES
from state import StateStore, config_path, defaults, layout_defaults, stage_playlists, validate
from tag_editor import signature, write_tags
from tray import Indicator


def wait_for(predicate, timeout=3000):
    for _ in range(timeout // 20):
        if predicate():
            return
        QTest.qWait(20)
    raise AssertionError("Timed out waiting for " + str(predicate))


class TestDesktop(unittest.TestCase):
    def test_gnome_tray_integration_owns_only_its_link_and_setting(self):
        helper = gnome_click
        uuid = helper.UUID
        manifest = json.loads((helper.SOURCE / "metadata.json").read_text())
        self.assertEqual(manifest["uuid"], uuid)
        settings = Mock()
        settings.get_boolean.return_value = False
        values = {
            "enabled-extensions": ["ubuntu-appindicators@ubuntu.com", "other"],
            "disabled-extensions": ["unrelated", uuid],
        }
        settings.get_strv.side_effect = values.__getitem__

        def change(key, ids):
            values[key] = ids
            return True

        settings.set_strv.side_effect = change
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, XDG_DATA_HOME=temp):
            path = helper.link_path()
            self.assertIs(helper.preference(), False)
            helper.configure_link(path, settings, True)
            self.assertEqual(path.readlink(), helper.SOURCE)
            self.assertTrue((path / "extension.js").is_file())
            helper.configure_link(path, settings, True)
            self.assertEqual(
                values["enabled-extensions"], ["ubuntu-appindicators@ubuntu.com", "other", uuid]
            )
            self.assertEqual(values["disabled-extensions"], ["unrelated"])
            helper.configure_link(path, settings, False)
            self.assertFalse(path.is_symlink())
            self.assertEqual(
                values["enabled-extensions"], ["ubuntu-appindicators@ubuntu.com", "other"]
            )
            self.assertEqual(values["disabled-extensions"], ["unrelated"])
            path.symlink_to("other-checkout")
            self.assertIsNone(helper.preference())
            for enabled in (True, False):
                with self.assertRaises(ValueError):
                    helper.configure_link(path, settings, enabled)
                self.assertEqual(path.readlink(), Path("other-checkout"))
            self.assertNotIn(uuid, values["enabled-extensions"])

    def test_gnome_tray_respects_extension_policy(self):
        settings = Mock()
        settings.get_strv.return_value = []
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / gnome_click.UUID
            for globally_disabled in (True, False):
                settings.get_boolean.return_value = globally_disabled
                settings.is_writable.return_value = False
                with self.assertRaises(ValueError):
                    gnome_click.configure_link(path, settings, True)
                settings.set_strv.assert_not_called()
                self.assertFalse(path.is_symlink())
            settings.is_writable.return_value = True
            settings.set_strv.return_value = False
            with self.assertRaises(ValueError):
                gnome_click.configure_link(path, settings, True)
            settings.revert.assert_called_once()
            self.assertFalse(path.is_symlink())

    def test_desktop_session_and_qt_backend_selection(self):
        for env in (
            {"XDG_CURRENT_DESKTOP": "XFCE"},
            {"DESKTOP_SESSION": "xubuntu"},
            {"XDG_SESSION_DESKTOP": "xfce4"},
        ):
            self.assertEqual(linux_session.desktop_name(env), "xfce")
        self.assertEqual(
            linux_session.desktop_name({"XDG_CURRENT_DESKTOP": "ubuntu:GNOME"}), "gnome"
        )
        self.assertEqual(linux_session.desktop_name({"XDG_CURRENT_DESKTOP": "KDE"}), "kde")
        self.assertEqual(linux_session.platforms({"DISPLAY": ":0"}), ("xcb",))
        wl = {"WAYLAND_DISPLAY": "wayland-0"}
        self.assertEqual(linux_session.platforms(wl, True), ("wayland",))
        dual = dict(wl, DISPLAY=":1")
        self.assertEqual(linux_session.platforms(dual), ("wayland", "xcb"))
        self.assertEqual(linux_session.platforms(dual, True), ("xcb", "wayland"))
        self.assertEqual(
            linux_session.platforms(dict(dual, QT_QPA_PLATFORM="wayland"), True), ("wayland",)
        )
        self.assertEqual(linux_session.platforms({}), ())

    def test_cli_info_needs_no_runtime_or_desktop(self):
        root = Path(__file__).resolve().parent
        control = (root / "packaging/control").read_text().splitlines()
        self.assertIn(f"Version: {launcher.VERSION}", control)
        with tempfile.TemporaryDirectory() as temp:
            for option in ("--version", "--help", "-h", "--status"):
                # Disable site packages to exercise the path before Qt, D-Bus and GStreamer.
                result = subprocess.run(
                    [sys.executable, "-BS", root / "linxamp.py", option],
                    env={"HOME": temp},
                    capture_output=True,
                    text=True,
                    timeout=5,
                    check=True,
                )
                self.assertIn(f"LinxAmp {launcher.VERSION}", result.stdout)
                self.assertIn(str(root / "linxamp.py"), result.stdout)
                self.assertEqual("--import-playlist" in result.stdout, option in ("--help", "-h"))
            self.assertFalse(list(Path(temp).iterdir()))

    def test_preview_profile_and_cli_stay_separate(self):
        script = Path(__file__).resolve().with_name("linxamp.py")
        with tempfile.TemporaryDirectory() as temp:
            for base in ("", "relative", temp + "/My Config"):
                result = subprocess.run(
                    [sys.executable, "-BS", script, "--preview", "--status"],
                    env={"HOME": temp, "XDG_CONFIG_HOME": base},
                    capture_output=True,
                    text=True,
                    timeout=5,
                    check=True,
                )
                profile = Path(base) if base.startswith("/") else Path(temp) / ".config"
                self.assertIn(f"LinxAmp Preview {launcher.VERSION}", result.stdout)
                self.assertIn(str(profile / "linxamp-windows-preview/linxamp"), result.stdout)
            for option in ("--enable-tray-click", "--disable-tray-click"):
                result = subprocess.run(
                    [sys.executable, "-BS", script, "--preview", option],
                    check=False,
                    env={"HOME": temp},
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                self.assertEqual(result.returncode, 1)
                self.assertIn("regular player", result.stderr)
            self.assertFalse(list(Path(temp).iterdir()))

    def test_checkout_reinstall_preserves_custom_menu_and_accepts_relocation(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            data = home / "local data"
            entry = install_deps.menu_entry(data)
            entry.parent.mkdir(parents=True)
            source = Path(__file__).resolve().with_name("linxamp.py")
            old = home / "previous checkout/linxamp.py"
            old.parent.mkdir()
            old.touch()
            original = launcher.desktop_entry(str(old))
            entry.write_text(original)
            with self.assertRaisesRegex(SystemExit, "another checkout"):
                install_deps.check_menu(entry, source, old)
            old.unlink()
            install_deps.check_menu(entry, source, old)
            custom = original + "# Keep my preferences"
            entry.write_text(custom)
            cmd = home / ".local/bin/linxamp"
            cmd.parent.mkdir(parents=True)
            cmd.symlink_to(old)
            result = subprocess.run(
                [source.with_name("install.sh"), "--no-deps"],
                env=dict(os.environ, HOME=temp, XDG_DATA_HOME=str(data)),
                check=False,
                capture_output=True,
                text=True,
                timeout=5,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("custom desktop entry", result.stderr)
            self.assertEqual(entry.read_text(), custom)
            self.assertEqual(cmd.readlink(), old)

    def test_system_launcher_switch_preserves_unmanaged_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "Acasă 100%/linxamp.py"
            user = root / "user"
            system = root / "usr"
            entry = install_deps.menu_entry(user)
            system_entry = install_deps.menu_entry(system / "share")
            program = system / "bin/linxamp"
            for folder in (user / "bin", entry.parent, program.parent, system_entry.parent):
                folder.mkdir(parents=True)
            command = user / "bin/linxamp"
            alias = user / "bin/lw"
            legacy = user / "bin/unda"
            command.symlink_to(source)
            alias.write_text("custom")
            legacy.symlink_to(source)
            generated = launcher.desktop_entry(str(source))
            entry.write_text(generated)

            def switch():
                install_deps.use_system(source, user, user / "bin", system)

            with self.assertRaisesRegex(SystemExit, "Install"):
                switch()
            program.touch(mode=0o755)
            system_entry.write_text(launcher.desktop_entry(str(program)))
            entry.write_text(generated + "# custom")
            with self.assertRaisesRegex(SystemExit, "desktop entry"):
                switch()
            self.assertEqual(command.readlink(), source)
            self.assertTrue(entry.read_text().endswith("# custom"))
            entry.write_text(generated)
            command.unlink()
            command.write_text("custom")
            with self.assertRaisesRegex(SystemExit, "command"):
                switch()
            self.assertTrue(entry.is_file())
            self.assertEqual(legacy.readlink(), source)
            command.unlink()
            command.symlink_to(source)
            with patch("install_deps.shutil.which", return_value=None):
                switch()
                switch()
            self.assertFalse(entry.exists())
            self.assertEqual(alias.read_text(), "custom")
            self.assertEqual(command.readlink(), program)
            self.assertEqual(legacy.readlink(), program)
            self.assertTrue(system_entry.is_file())

    def test_native_install_plans(self):
        for release, manager, qt, wl in (
            ({"ID": "ubuntu", "VERSION_ID": "24.04"}, "apt-get", "python3-pyqt6", "qt6-wayland"),
            (
                {"ID": "linuxmint", "ID_LIKE": "ubuntu debian"},
                "apt-get",
                "python3-pyqt6",
                "qt6-wayland",
            ),
            ({"ID": "fedora"}, "dnf", "python3-pyqt6", "qt6-qtwayland"),
            ({"ID": "arch"}, "pacman", "python-pyqt6", "qt6-wayland"),
        ):
            self.assertEqual(install_deps.manager(release), manager)
            self.assertFalse(install_deps.command(manager, set()))
            plan = install_deps.command(manager, {"qt", "svg", "xcb", "xfconf"})
            self.assertIn(qt, plan)
            self.assertIn("xfconf", plan)
            self.assertNotIn(wl, plan)
            self.assertIn(wl, install_deps.command(manager, {"wayland"}))
            self.assertEqual(plan.count(qt), 1)
        self.assertFalse(install_deps.command(install_deps.manager({"ID": "unknown"}), {"qt"}))
        self.assertIn("gstreamer1.0-x", install_deps.command("apt-get", {"subtitles"}))

    def test_svg_icon_plugins_handle_the_debian_package_split(self):
        for separate, expected, other in (
            (False, "libqt6svg6", "qt6-svg-plugins"),
            (True, "qt6-svg-plugins", "libqt6svg6"),
        ):
            with patch.object(install_deps, "apt_svg_plugins", return_value=separate):
                plan = install_deps.command("apt-get", {"svg", "svg-icons"})
            self.assertIn("python3-pyqt6.qtsvg", plan)
            self.assertIn(expected, plan)
            self.assertNotIn(other, plan)
        self.assertIn("qt6-qtsvg", install_deps.command("dnf", {"svg-icons"}))
        self.assertIn("qt6-svg", install_deps.command("pacman", {"svg-icons"}))
        with (
            patch("install_deps.has_module", return_value=True),
            patch.object(Path, "is_file", return_value=False),
        ):
            missing = set()
            install_deps.qt_probe(missing, [])
        self.assertEqual(missing, {"svg-icons"})

    def test_foreign_binary_bundle_is_skipped(self):
        from media import compatible_bundle

        with tempfile.TemporaryDirectory() as folder:
            version = Path(folder) / "VERSION"
            plugins = Path(folder) / "plugins"
            for value, expected in (
                ("bad", False),
                ("1.999.0", False),
                ("2.0", False),
                (f"{Gst.VERSION_MAJOR}.{Gst.VERSION_MINOR}.0", True),
            ):
                version.write_text(value)
                self.assertEqual(compatible_bundle(plugins), expected)

    def test_xfce_signal_and_cleanup(self):
        from unittest.mock import Mock

        changed = Mock()
        with (
            patch("desktop.desktop_name", return_value="xfce"),
            patch("desktop.dbus.SessionBus") as session,
        ):
            bus = session.return_value
            get = bus.get_object.return_value.get_dbus_method.return_value
            get.side_effect = ["Adwaita-dark", False]
            theme = desktop.DesktopTheme(changed)
            self.assertTrue(theme.dark)
            self.assertFalse(theme.composited)
            theme.xfce_changed("xsettings", "/Net/ThemeName", "Adwaita")
            theme.xfce_changed("xsettings", "/Net/ThemeName", "Adwaita")
            self.assertFalse(theme.dark)
            changed.assert_called_once()
            theme.xfce_changed("xfwm4", "/general/use_compositing", True)
            self.assertTrue(theme.composited)
            theme.close()
            theme.close()
            bus.add_signal_receiver.return_value.remove.assert_called_once()

    def test_single_owner_receives_unicode_and_empty_activations(self):
        with (
            patch.dict(os.environ, XDG_ACTIVATION_TOKEN=""),
            patch("desktop.dbus.SessionBus") as bus,
            patch(
                "desktop.service.BusName",
                side_effect=desktop.dbus.exceptions.NameExistsException(desktop.NAME),
            ),
            patch("desktop.dbus.Interface") as interface,
        ):
            bus.return_value.name_has_owner.return_value = False
            for paths in (["/muzică/Șoapte.mp3", "/muzică/Șoapte.mp3"], []):
                self.assertIs(desktop.connect(paths), True)
                activation = interface.return_value.Activate.call_args.args[0]
                self.assertEqual(list(activation), paths)
                self.assertEqual(activation.signature, "s")
            bus.return_value.name_has_owner.assert_called_with(launcher.legacy_bus_name())

    def test_existing_player_receives_launch_token_and_falls_back_only_for_old_builds(self):
        with (
            patch.dict(os.environ, XDG_ACTIVATION_TOKEN="test-activation"),
            patch("desktop.dbus.Interface") as interface,
        ):
            proxy = interface.return_value
            items = ["/muzică/Șoapte.mp3"]
            desktop.activate_owner(Mock(), items)
            proxy.ActivateWithToken.assert_called_once_with(items, "test-activation")
            proxy.Activate.assert_not_called()
            proxy.ActivateWithToken.side_effect = desktop.dbus.DBusException(
                "Old player", name="org.freedesktop.DBus.Error.UnknownMethod"
            )
            desktop.activate_owner(Mock(), items)
            proxy.Activate.assert_called_once_with(items)
            proxy.ActivateWithToken.side_effect = desktop.dbus.DBusException("Busy")
            with self.assertRaises(desktop.dbus.DBusException):
                desktop.activate_owner(Mock(), items)
            proxy.Activate.assert_called_once()

    def test_activation_token_lasts_only_for_wayland_focus(self):
        service = Mock()
        observed = []
        key = "XDG_ACTIVATION_TOKEN"
        with patch.dict(os.environ):
            os.environ.pop(key, None)
            service.w.reveal.side_effect = lambda: observed.append(os.getenv(key))
            service.w.open_items.side_effect = lambda _: observed.append(os.getenv(key))
            for wayland in (True, False):
                service.w.wayland = wayland
                desktop.Mpris.ActivateWithToken(service, [DEMO], "temporary")
                self.assertNotIn(key, os.environ)
            service.w.wayland = True
            service.w.reveal.side_effect = RuntimeError("Window closed")
            with self.assertRaises(RuntimeError):
                desktop.Mpris.ActivateWithToken(service, [], "temporary")
            self.assertNotIn(key, os.environ)
        self.assertEqual(observed, ["temporary", None, None, None])

    def test_retry_only_if_owner_has_exited(self):
        owner = object()
        conflict = desktop.dbus.exceptions.NameExistsException(desktop.NAME)
        with (
            patch.dict(os.environ, XDG_ACTIVATION_TOKEN=""),
            patch("desktop.dbus.SessionBus") as bus,
            patch("desktop.service.BusName", side_effect=[conflict, owner, conflict]) as claim,
            patch("desktop.dbus.Interface") as interface,
        ):
            interface.return_value.Activate.side_effect = desktop.dbus.DBusException("Busy")
            bus.return_value.name_has_owner.return_value = False
            self.assertIs(desktop.connect([]), owner)
            self.assertEqual(claim.call_count, 2)
            bus.return_value.name_has_owner.side_effect = lambda name: name == desktop.NAME
            with self.assertRaises(desktop.dbus.DBusException):
                desktop.connect([])
            self.assertEqual(claim.call_count, 3)

    def test_desktop_unavailable(self):
        with patch("desktop.dbus.SessionBus", side_effect=desktop.dbus.DBusException("Offline")):
            self.assertIsNone(desktop.connect([]))


class TestPlaylistFormats(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.album = self.root / "Muzică" / "Été"
        self.album.mkdir(parents=True)
        self.song = self.album / "Un cântec.mp3"
        self.song.touch()

    def parse(self, suffix, content, encoding="utf-8"):
        path = self.root / ("list." + suffix)
        raw = content.encode(encoding)
        path.write_bytes(raw)
        tracks = list(expand([str(path)]))
        self.assertEqual(raw, path.read_bytes())
        return tracks

    def test_windows_encodings_casing_and_directories(self):
        variants = [
            r"C:\Users\Me\muzică\ÉTÉ\un cântec.MP3",
            r'"Muzică\Été\Un cântec.mp3"',
            "file:///E:/Archive/Muzic%C4%83/%C3%89t%C3%A9/Un%20c%C3%A2ntec.mp3",
            r"\\media\share\muzică\été\un cântec.mp3",
            self.song.as_uri(),
        ]
        for enc in ("utf-16", "utf-8-sig", "cp1250"):
            text = "#EXTM3U\r\n#EXTENC:CP1250\r\n" + "\r\n".join(variants)
            self.assertEqual(self.parse("M3U", text, enc), [str(self.song)] * len(variants))
        adjacent = self.root / "Café.mp3"
        adjacent.touch()
        self.assertEqual(self.parse("m3u", "Café.mp3", "cp1252"), [str(adjacent)])

    def test_ambiguous_names_and_pls_order(self):
        for name in ("Test.mp3", "TEST.mp3"):
            (self.root / name).touch()
        lines = "[playlist]\n File2 = https://example.com/p?q=3\nFile1=test.mp3\nFile3=Test.mp3\n"
        self.assertEqual(
            self.parse("pls", lines),
            [str(self.root / "test.mp3"), "https://example.com/p?q=3", str(self.root / "Test.mp3")],
        )

    def test_station_labels_keep_commas_after_quoted_m3u_attributes(self):
        playlist = self.root / "radio.m3u8"
        first = "https://radio.example/live?feed=1&name=hits"
        second = "http://[::1]:8000/fm"
        playlist.write_bytes(
            (
                '#EXTM3U\r#EXTINF:-1 tvg-name="News, Europe" group-title="A, B",Știri, sport\r'
                f"#EXTVLCOPT:network-caching=1000\r{first}\r"
                f'#EXTINF:0,Rock "live", 90s\r{second}\r'
            ).encode("utf-32")
        )
        names = {}
        self.assertEqual(list(read_playlist(playlist, station_names=names)), [first, second])
        self.assertEqual(names, {first: "Știri, sport", second: 'Rock "live", 90s'})
        self.assertEqual(
            self.parse("m3u8", "#EXTM3U\r  #EXT-X-STREAM-INF:BANDWIDTH=200\rlo.m3u8\r"),
            [str(self.root / "list.m3u8")],
        )

    def test_pls_with_legacy_newlines_mixed_case_and_bad_indices(self):
        playlist = self.root / "list.pls"
        stream = "https://radio.example/fm?channel=1&title=a=b"
        playlist.write_text(
            "[playlist]\rTitle02 = Știri, sport\rfile01=first.mp3\r"
            f"File{'9' * 5000}=bad.mp3\r  fIle2 = {stream}\r"
        )
        names = {}
        self.assertEqual(
            list(read_playlist(playlist, station_names=names)),
            [str(self.root / "first.mp3"), stream],
        )
        self.assertEqual(names, {stream: "Știri, sport"})

    def test_malformed_streams_are_skipped_and_cannot_replace_a_playlist(self):
        invalid = [
            "https://",
            "http://[::1",
            "http://radio.invalid:400000/live",
            "http://bad port.invalid/live",
            "https://radio.invalid:a/fm",
            "https://radio.invalid/li\tve",
        ]
        valid = [
            "https://radio.example/FM%20Plus?x=5&station=2",
            "HTTP://[::1]:8999/live#station",
            "https://știri.example/fm",
        ]
        self.assertEqual(self.parse("m3u", "\n".join(invalid + valid)), valid)
        path = self.root / "radio.pls"
        path.write_text("unchanged")
        for src in invalid:
            with self.subTest(src=src), self.assertRaises(ValueError):
                export_list(path, [src])
            self.assertEqual(path.read_text(), "unchanged")

    def test_xml_and_adaptive_playlists(self):
        wpl = '<smil><body><seq><media src="Muzică\\Été\\Un cântec.mp3"/></seq></body></smil>'
        b4s = f'<WinampXML><playlist><entry Playstring="{self.song.as_uri()}"/></playlist></WinampXML>'
        xspf = '<playlist xmlns="http://xspf.org/ns/0/"><trackList><track><location>Muzică/Été/Un%20cântec.mp3</location></track></trackList></playlist>'
        for suffix, xml in [("wpl", wpl), ("b4s", b4s), ("xspf", xspf)]:
            self.assertEqual(self.parse(suffix, xml), [str(self.song)])
        self.assertEqual(
            self.parse(
                "asx", '<ASX><Entry><Ref HREF="http://example.org/a?b=1&c=2"/></Entry></ASX>'
            ),
            ["http://example.org/a?b=1&c=2"],
        )
        self.assertEqual(
            self.parse("m3u8", "#EXTM3U\n#EXT-X-VERSION:3\nsegment.ts"),
            [str(self.root / "list.m3u8")],
        )
        with self.assertRaises(ValueError):
            self.parse("asx", "<asx><broken>")

    def test_xspf_relative_bases_and_alternate_locations(self):
        playlist = self.root / "stations.xspf"
        stream = "https://radio.example/listen/ro/fm?x=a%26b&feed=1"
        playlist.write_text(
            '<playlist xmlns="http://xspf.org/ns/0/" xml:base="./Muzic%C4%83/">'
            '<trackList><track xml:base="%C3%89t%C3%A9/">'
            "<location>missing.mp3</location><location>Un%20c%C3%A2ntec.mp3</location>"
            "</track><track><location>not_here.mp3</location></track>"
            '<track xml:base="https://radio.example/listen/">'
            "<location>unsupported://files.invalid/source</location>"
            "<location>https://[broken</location>"
            '<location xml:base="ro/">fm?x=a%26b&amp;feed=1</location>'
            "<location>alternate</location><title>Info &amp; jazz</title></track>"
            "<track><location>archive.mp3</location></track></trackList></playlist>"
        )
        names = {}
        self.assertEqual(
            list(read_playlist(playlist, station_names=names)),
            [
                str(self.song),
                str(self.album.parent / "not_here.mp3"),
                stream,
                str(self.album.parent / "archive.mp3"),
            ],
        )
        self.assertEqual(names, {stream: "Info & jazz"})

    def test_legacy_xml_stream_names_encodings_and_alternates(self):
        first, second = "https://radio.example/live", "https://radio.example/news"
        header = '<?xml version="1.0" encoding="windows-1250"?>'
        fixtures = {
            "asx": (
                f'<ASX><TITLE>List</TITLE><Entry><Ref HREF="mms://example.invalid/a"/>'
                f'<Ref HREF="{first}"/><TITLE>Muzică</TITLE><Ref HREF="{second}"/></Entry>'
                f'<Entry><Ref HREF="{second}"/></Entry></ASX>'
            ),
            "b4s": (
                f'<WinampXML><playlist><entry Playstring="{first}"><Name>Muzică</Name>'
                f'</entry><entry Playstring="{second}"/></playlist></WinampXML>'
            ),
            "wpl": (
                f'<smil><body><seq><media src="{first}" title="Muzică"/>'
                f'<media src="{second}"/></seq></body></smil>'
            ),
        }
        for suffix, body in fixtures.items():
            with self.subTest(suffix=suffix):
                path = self.root / f"radio.{suffix}"
                raw = (header + body).encode("cp1250")
                path.write_bytes(raw)
                names = {}
                self.assertEqual(list(read_playlist(path, station_names=names)), [first, second])
                self.assertEqual(names, {first: "Muzică"})
                self.assertEqual(path.read_bytes(), raw)

    def test_truncated_xml_never_enqueues_partial_tracks_or_changes_station_names(self):
        track = "<track><location>https://radio.example/a</location><title>New</title></track>"
        path = self.root / "broken.xspf"
        for content in (
            "<playlist>" + track * 1200 + "<track>",
            "<!DOCTYPE playlist><playlist>" + track + "</playlist>",
        ):
            path.write_text(content)
            names = {"https://radio.example/a": "Old"}
            with self.assertRaises(ValueError):
                next(read_playlist(path, station_names=names))
            self.assertEqual(names, {"https://radio.example/a": "Old"})

    def test_portable_export_survives_moving_the_folder_with_station_names(self):
        source = self.root / "source"
        source.mkdir()
        names = ["#1 🎧.mp3", "a:b 20%.ogg", "Știri & noutăți.flac"]
        for name in names:
            (source / name).touch()
        station = "https://example.org/live?channel=2&name=radio"
        tracks = [str(source / name) for name in names] + [station, str(self.song), station]
        tags = {
            station: {"title": "Jazz, știri & cultură", "length": 0},
            tracks[0]: {"title": "First\n#EXT-X-STREAM-INF", "artist": "Artist", "length": 9.5},
        }
        for suffix in ("m3u8", "m3u", "pls", "xspf"):
            playlist = source / f"radio.{suffix}"
            export_list(playlist, tracks, tags)
            content = playlist.read_text()
            self.assertNotIn(str(source), content)
            self.assertNotIn("\n#EXT-X-STREAM-INF", content)
            if suffix == "pls":
                self.assertIn("NumberOfEntries=6", content)
                self.assertIn("Length1=10", content)
            elif suffix == "xspf":
                self.assertIn("<duration>9500</duration>", content)
                self.assertIn("<creator>Artist</creator>", content)
            else:
                self.assertIn("#EXTINF:10,Artist - First", content)
        moved = self.root / "folder nou"
        source.rename(moved)
        for suffix in ("m3u8", "m3u", "pls", "xspf"):
            with self.subTest(suffix=suffix):
                titles = {}
                imported = list(read_playlist(moved / f"radio.{suffix}", station_names=titles))
                self.assertEqual(imported, [str(moved / name) for name in names] + tracks[3:])
                self.assertEqual(titles, {station: "Jazz, știri & cultură"})

    def test_move_with_unusual_linux_names_and_sibling_path_prefix(self):
        source = self.root / "Audio"
        sibling = self.root / "Audio-archive"
        source.mkdir()
        sibling.mkdir()
        names = [
            "a\nb.mp3",
            "a%0Ab.mp3",
            "abc\rdef.mp3",
            "trailing space.flac ",
            "A\u2028B♫.ogg",
            "a\\lone?file#.mp3",
            "é.txt.mp3",
        ]
        outside = sibling / "outside.mp3"
        outside.touch()
        for name in names:
            (source / name).touch()
        kinds = ("m3u8", "m3u", "pls", "xspf")
        tracks = [str(source / name) for name in names] + [str(outside)]
        for kind in kinds:
            export_list(source / f"demo.{kind}", tracks)
        moved = self.root / "Moved"
        source.rename(moved)
        for kind in kinds:
            with self.subTest(format=kind):
                self.assertEqual(
                    list(read_playlist(moved / f"demo.{kind}")),
                    [str(moved / name) for name in names] + [str(outside)],
                )

    def test_station_titles_follow_entries_and_do_not_leak_between_rows(self):
        first, second = "https://radio.example/one", "https://radio.example/two"
        fixtures = {
            "m3u": f"#EXTINF:-1,Wrong\ninvalid:ignored\n{first}\n#EXTINF:0,Știri\n#comment\n{second}",
            "pls": f"Title2=Știri\r\nFile2={second}\r\nFile1={first}\r\nTitle5=Unused",
            "xspf": f"<playlist><track><location>{first}</location></track><track><title>Știri</title><location>{second}</location></track></playlist>",
        }
        for kind, body in fixtures.items():
            path = self.root / ("radio." + kind)
            path.write_text(body)
            names = {}
            self.assertEqual(list(read_playlist(path, station_names=names)), [first, second])
            self.assertEqual(names, {second: "Știri"})
            with self.assertRaises(ValueError):
                export_list(path, [first + "\n" + second])
            self.assertEqual(path.read_bytes(), body.encode())

    def test_partial_export_or_concurrent_edit_keeps_destination(self):
        target = self.root / "station.m3u8"
        target.write_text("before")
        # Fail after more than one output block has already been written.
        with self.assertRaises(ValueError):
            export_list(target, [str(self.song)] * 6000 + ["https://example.org/a\nb"])
        self.assertEqual(target.read_text(), "before")
        writer = PlaylistWriter(target, [str(self.song)], {})
        target.write_text("changed outside LinxAmp")
        writer.run()
        self.assertEqual(writer.error, "File changed")
        self.assertEqual(target.read_text(), "changed outside LinxAmp")
        target.unlink()
        writer = PlaylistWriter(target, [str(self.song)], {})
        target.write_text("created during export")
        writer.run()
        self.assertEqual(writer.error, "File changed")
        self.assertEqual(target.read_text(), "created during export")

    def test_unicode_and_escaped_paths_roundtrip(self):
        tracks = [
            str(self.root / "#1&2 🎧.mp3"),
            str(self.root / "line\nbreak.flac"),
            "https://example.com/abc?a=b&c=2",
            str(self.song),
        ]
        for kind in ("xspf", "m3u", "m3u8", "pls"):
            path = str(self.root / ("list." + kind))
            export_list(path, tracks)
            self.assertEqual(list(expand([path])), tracks)


class TestPresets(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "winamp.q1"

    def test_external_layout_names_and_import_collisions(self):
        header = b"Winamp EQ library file v1.1\x1a!--"
        first = b"Rock".ljust(257, b"\0") + bytes([0] + [31] * 8 + [63, 31])
        second = b"caf\xe9".ljust(257, b"\0") + bytes([31] * 10 + [63])
        self.path.write_bytes(header + first + second + first)
        target = {"Café": [1] * 11}
        names = import_presets(target, read_presets(self.path), "Custom")
        self.assertEqual(names, ["Rock (2)", "café (2)", "Rock (3)"])
        self.assertEqual(target["Rock (2)"], [0, 12] + [0] * 8 + [-12])
        self.assertEqual(target["café (2)"], [-12] + [0] * 10)
        self.assertEqual(target["Café"], [1] * 11)
        self.assertEqual(self.path.read_bytes(), header + first + second + first)

    def test_roundtrip_all_64_steps_and_unicode(self):
        header = b"Winamp EQ library file v1.1\x1a!--"
        name = "Студио 🎧"
        for level in range(64):
            raw = header + name.encode().ljust(257, b"\0") + bytes([level] * 11)
            self.path.write_bytes(raw)
            ((imported, gains),) = read_presets(self.path)
            self.assertEqual(imported, name)
            export_preset(self.path, imported, gains)
            self.assertEqual(self.path.read_bytes(), raw)
        export_preset(self.path, name, [-12, 12] + [0] * 9)
        self.assertEqual(self.path.read_bytes()[-11:], bytes([0] + [31] * 9 + [63]))

    def test_reject_invalid_legacy_data_and_unsafe_export(self):
        header = b"Winamp EQ library file v1.1\x1a!--"
        for content in (b"", header, b"other", header + b"A" * 267, header + b"A" * 268):
            self.path.write_bytes(content)
            with self.assertRaises(ValueError):
                read_presets(self.path)
        before = self.path.read_bytes()
        for name, gains in (("x" * 257, [0] * 11), ("A", [15] * 11), ("B", [float("nan")] * 11)):
            with self.assertRaises(ValueError):
                export_preset(self.path, name, gains)
            self.assertEqual(self.path.read_bytes(), before)


class TestCodecs(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        env = patch.dict(os.environ, LINXAMP_TEST_SINK="1", XDG_CONFIG_HOME=temp.name)
        env.start()
        self.addCleanup(env.stop)

    def decode(self, path, *, video=False, audio=True):
        deck = Deck(str(path), defaults())
        try:
            sink = deck.audio.get_by_name("test-output")
            self.assertIsNotNone(sink)
            sink.props.sync = False
            deck.video.props.sync = False
            deck.visuals("waveform")
            deck.pipe.set_state(Gst.State.PLAYING)
            msg = deck.bus.timed_pop_filtered(
                5 * Gst.SECOND, Gst.MessageType.ERROR | Gst.MessageType.EOS
            )
            self.assertIsNotNone(msg)
            if msg.type == Gst.MessageType.ERROR:
                self.fail(str(msg.parse_error()))
            sample = sink.props.last_sample
            self.assertEqual(bool(sample), audio)
            if audio:
                self.assertGreater(sample.get_buffer().get_size(), 0)
                self.assertTrue(deck.waveform())
            frame = deck.video.emit("try-pull-sample", 0)
            self.assertEqual(bool(frame), video)
            if video:
                self.assertGreaterEqual(frame.get_buffer().get_size(), 160 * 96 * 4)
        finally:
            deck.close()

    def test_audio_and_video_containers(self):
        # Use the included demo and synthetic video. FFmpeg has no APE encoder.
        options = {
            "oga": "-c:a libvorbis",
            "m4b": "-f ipod",
            "aac": "-c:a aac",
            "mka": "-c:a flac",
            "aif": "-f aiff",
            "wav": "-c:a pcm_s24le",
            "w64": "-c:a pcm_s16le -f w64",
            "snd": "-c:a pcm_s16be -f au",
            "voc": "-c:a pcm_u8 -ar 22050 -ac 1",
            "asf": "-c:v wmv2 -c:a wmav2",
            "m2v": "-an -c:v mpeg2video -f mpeg2video",
            "m4v": "-f mp4 -c:v mpeg4 -c:a aac",
            "mpg": "-c:v mpeg1video -c:a mp2",
            "mpeg": "-c:v mpeg2video -c:a mp2",
            "webm": "-c:v libvpx-vp9 -c:a libopus",
            "mp4": "-c:v libx264 -c:a aac",
            "ogv": "-c:v libtheora -c:a libvorbis",
            "mov": "-c:v mpeg4 -c:a aac",
            "avi": "-c:v mpeg4 -c:a mp3",
            "mkv": "-c:v libx264 -c:a flac",
            "ts": "-c:v mpeg2video -c:a mp2",
            "flv": "-c:v flv -c:a mp3",
        }
        for fmt in sorted((AUDIO | VIDEO) - TRACKERS - {"ape"}):
            with self.subTest(fmt=fmt):
                path = self.root / ("test." + fmt)
                args = ["ffmpeg", "-nostdin", "-v", "error", "-i", DEMO]
                if fmt in VIDEO:
                    args.extend(
                        [
                            "-f",
                            "lavfi",
                            "-i",
                            "testsrc2=size=160x96:rate=25",
                            "-map",
                            "1:v",
                            "-map",
                            "0:a",
                        ]
                    )
                else:
                    args.append("-vn")
                args.extend(soak.demo_encoder_options(fmt))
                subprocess.run(
                    [*args, "-t", "0.35", "-threads", "1", *options.get(fmt, "").split(), path],
                    timeout=10,
                    check=True,
                )
                self.decode(path, video=fmt in VIDEO, audio=fmt != "m2v")

    def test_winamp_file_discovery_and_audio_only_asf(self):
        names = ["voice.VOC", "disc.W64", "unix.snd", "video.M2V", "radio.AsF"]
        for name in [*names, "notes.txt"]:
            (self.root / name).touch()
        self.assertCountEqual(list(expand([str(self.root)])), [str(self.root / n) for n in names])
        self.assertTrue(
            {"audio/x-voc", "audio/x-w64", "application/vnd.ms-asf"} <= set(launcher.MIME_TYPES)
        )
        # ASF can also contain audio without a video stream.
        path = self.root / "station.asf"
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=850:duration=0.5",
                "-c:a",
                "wmav2",
                str(path),
            ],
            timeout=10,
            check=True,
        )
        self.decode(path)

    def test_silent_tracker_module(self):
        path = self.root / "silent.mod"
        # One empty pattern, with no samples or notes.
        header = b"LinxAmp silence".ljust(20, b"\x00") + (bytes(29) + b"\x01") * 31
        order = bytes([1, 0]) + bytes(128)
        path.write_bytes(header + order + b"M.K." + bytes(1024))
        self.assertIn(str(path), list(expand([str(self.root)])))
        self.decode(path)


class TestReplayGain(unittest.TestCase):
    def test_preference_fallback_and_mixed_tags(self):
        settings = defaults()
        tags = {"replaygain-track-gain": -3, "r128-album-gain": -15}
        self.assertEqual(choose_adjustment(tags, settings), Adjustment("Off", 0, 0))
        settings.update(replaygain="Track", rg_preamp=-1.5)
        self.assertEqual(choose_adjustment(tags, settings), Adjustment("Track", -4.5, -4.5))
        del tags["replaygain-track-gain"]
        self.assertEqual(choose_adjustment(tags, settings), Adjustment("Album", -11.5, -11.5))
        settings.update(rg_strict=True, rg_untagged=-8)
        self.assertEqual(choose_adjustment(tags, settings), Adjustment("Untagged", -9.5, -9.5))

    def test_peak_protection_and_reference(self):
        settings = dict(defaults(), replaygain="Album")
        tags = {"replaygain-album-gain": 3, "replaygain-reference-level": 86}
        self.assertEqual(choose_adjustment(tags, settings), Adjustment("Album", 6, 0))
        tags["replaygain-album-peak"] = 0.8
        self.assertAlmostEqual(choose_adjustment(tags, settings).applied, 1.9382, places=4)
        settings["rg_protect"] = False
        self.assertEqual(choose_adjustment(tags, settings), Adjustment("Album", 6, 6))

    def test_reject_invalid_settings_and_tags(self):
        for value in (True, "5", -13, 30, float("nan"), float("inf")):
            s = validate({"replaygain": "bogus", "rg_preamp": value, "rg_untagged": value})
            self.assertEqual((s["replaygain"], s["rg_preamp"], s["rg_untagged"]), ("Off", 0, -6))
        tags = {
            "WM/REPLAYGAIN_TRACK_GAIN": ["-3.5 dB"],
            "R128_ALBUM_GAIN": ["-2816"],
            "REPLAYGAIN_TRACK_PEAK": ["0"],
            "REPLAYGAIN_ALBUM_PEAK": ["NaN"],
            "REPLAYGAIN_ALBUM_GAIN": ["invalid"],
        }
        self.assertEqual(
            comment_gains(tags), {"replaygain-track-gain": -3.5, "r128-album-gain": -11}
        )


class TestSignalPath(unittest.TestCase):
    """Measure samples after the EQ, balance, limiter and application volume."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        env = patch.dict(os.environ, LINXAMP_TEST_SINK="1", XDG_CONFIG_HOME=temp.name)
        env.start()
        self.addCleanup(env.stop)

    def tone(self, frequency=1000, amplitude=0.1):
        path = self.root / "calibration.wav"
        samples = array("h")
        for i in range(12000):
            sample = round(32767 * amplitude * math.sin(2 * math.pi * frequency * i / 48000))
            samples.extend([sample, sample])
        with wave.open(str(path), "wb") as file:
            file.setnchannels(2)
            file.setsampwidth(2)
            file.setframerate(48000)
            file.writeframes(samples.tobytes())
        return path

    def test_waveform_uses_latest_stereo_samples_at_master_level(self):
        source = self.tone(750, amplitude=0.35)
        for gain, balance in ((1.0, 0), (0.3, 0), (1.0, 100), (1.0, -100), (0.0, 0)):
            with self.subTest(gain=gain, balance=balance):
                deck = Deck(str(source), {**defaults(), "balance": balance})
                try:
                    deck.audio.get_by_name("test-output").props.sync = False
                    deck.master.props.amplification = gain
                    deck.visuals("waveform")
                    deck.pipe.set_state(Gst.State.PLAYING)
                    msg = deck.bus.timed_pop_filtered(
                        3 * Gst.SECOND, Gst.MessageType.ERROR | Gst.MessageType.EOS
                    )
                    self.assertIsNotNone(msg)
                    self.assertEqual(msg.type, Gst.MessageType.EOS)
                    values = deck.waveform()
                    self.assertTrue(0 < len(values) <= 1024)
                    expected = 32767 * 0.35 * gain / (2 if balance else 1)
                    self.assertAlmostEqual(max(map(abs, values)), expected, delta=2)
                    self.assertFalse(deck.waveform())
                    deck.visuals(None)
                    self.assertIsNone(deck.wave_probe)
                finally:
                    deck.close()

    def test_long_waveform_buffers_follow_the_display_and_drop_old_samples(self):
        deck = Deck(DEMO, defaults())
        self.addCleanup(deck.close)
        deck.visuals("waveform")

        def chunk(values):
            samples = array("f")
            for value in values:
                samples.extend([value] * (48 * VISUAL_MS * 2))
            return Gst.Buffer.new_wrapped(samples.tobytes())

        deck.wave.append(chunk([0.25, 0.5, 0.75]))
        self.assertEqual(deck.waveform()[0], 8192)
        self.assertEqual(deck.waveform()[0], 16384)
        deck.wave.append(chunk([-0.5, -0.75]))
        self.assertEqual(deck.waveform()[0], -16384)
        deck.visuals(None)
        self.assertFalse(deck.waveform())

    def test_spectrum_bursts_are_bounded_and_flushed_on_mode_change(self):
        deck = Deck(DEMO, defaults())
        self.addCleanup(deck.close)
        deck.visuals("spectrum")
        for value in range(5):
            st = Gst.Structure.new_from_string(f"spectrum, magnitude=(float){{-{value}, -45}};")
            deck.spectra.append(Gst.Message.new_element(deck.analyzer, st))
        self.assertEqual(len(deck.spectra), 3)
        self.assertEqual(deck.spectrum(True), [-2, -45])
        self.assertEqual(deck.spectrum(False), [-4, -45])
        self.assertFalse(deck.spectra)
        for mode in ("waveform", None):
            deck.spectra.append(Gst.Message.new_element(deck.analyzer, st))
            deck.visuals(mode)
            self.assertFalse(deck.spectra)
            self.assertFalse(deck.analyzer.props.post_messages)
            self.assertFalse(deck.analyzer.props.message_magnitude)
            self.assertEqual(deck.analyzer.props.interval, 20 * Gst.MSECOND)
            deck.visuals("spectrum")
            self.assertTrue(deck.analyzer.props.message_magnitude)
            self.assertTrue(deck.analyzer.props.post_messages)
            self.assertEqual(deck.analyzer.props.interval, VISUAL_MS * Gst.MSECOND)

    def measure(self, path, level=1, **options):
        deck = Deck(str(path), {**defaults(), **options}, metadata(str(path)).get("replaygain"))
        sink = deck.audio.get_by_name("test-output")
        self.assertIsNotNone(sink)
        sink.props.sync = False
        deck.master.props.amplification = level
        samples = array("f")

        def capture(_pad, info):
            data = info.get_buffer()
            samples.frombytes(data.extract_dup(0, data.get_size()))
            return Gst.PadProbeReturn.OK

        pad = deck.analyzer.get_static_pad("src")
        probe = pad.add_probe(Gst.PadProbeType.BUFFER, capture)
        try:
            deck.pipe.set_state(Gst.State.PLAYING)
            msg = deck.bus.timed_pop_filtered(
                3 * Gst.SECOND, Gst.MessageType.ERROR | Gst.MessageType.EOS
            )
            self.assertIsNotNone(msg)
            if msg.type == Gst.MessageType.ERROR:
                self.fail(str(msg.parse_error()))
            self.assertGreater(len(samples), 12000)
            # Ignore the filter startup and measure the final eighth of a second.
            channels = [samples[-12000 + offset :: 2] for offset in range(2)]
            rms = [math.sqrt(sum(x * x for x in channel) / len(channel)) for channel in channels]
            return rms, max(map(abs, samples))
        finally:
            deck.close()
            pad.remove_probe(probe)

    def test_replaygain_tagged_audio(self):
        source = self.tone()
        tags = {"replaygain_track_gain": "-6 dB", "replaygain_album_gain": "-12 dB"}
        for fmt in ("mp3", "flac", "ogg", "m4a", "opus", "wma", "wv"):
            with self.subTest(fmt=fmt):
                path = self.root / ("tagged." + fmt)
                args = ["ffmpeg", "-nostdin", "-v", "error", "-i", source]
                for key, value in tags.items():
                    args.extend(["-metadata", f"{key.upper()}={value}"])
                subprocess.run([*args, path], check=True, timeout=10)
                if fmt == "m4a":
                    audio = mutagen.File(path)
                    for key, value in tags.items():
                        audio["----:com.apple.iTunes:" + key] = [value.encode()]
                    audio.save()
                before = path.read_bytes()
                reference, peak = self.measure(path)
                for mode, expected in (("Track", -6), ("Album", -12)):
                    rms, adjusted_peak = self.measure(path, replaygain=mode)
                    for actual, base in zip([*rms, adjusted_peak], [*reference, peak], strict=True):
                        self.assertAlmostEqual(20 * math.log10(actual / base), expected, delta=0.1)
                self.assertEqual(path.read_bytes(), before)

    def test_r128_and_untagged_gain(self):
        source = self.tone()
        path = self.root / "r128.flac"
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-i",
                source,
                "-metadata",
                "R128_TRACK_GAIN=-2816",
                path,
            ],
            check=True,
            timeout=10,
        )
        for file, gain in ((path, -6), (source, -9)):
            base, _ = self.measure(file)
            rms, _ = self.measure(file, replaygain="Track", rg_untagged=-9, rg_preamp=-1)
            self.assertAlmostEqual(20 * math.log10(rms[0] / base[0]), gain - 1, delta=0.1)

    def test_equalizer_center_frequencies(self):
        for layout, bands in (("Classic", BANDS), ("ISO", ISO_BANDS)):
            for i, frequency in enumerate(bands, 1):
                path = self.tone(frequency)
                reference, _ = self.measure(path, eq_layout=layout)
                for gain in (-6, 6):
                    with self.subTest(frequency=frequency, gain=gain):
                        settings = [0] * 11
                        settings[i] = gain
                        rms, _ = self.measure(path, eq=settings, eq_layout=layout)
                        for output, initial in zip(rms, reference, strict=True):
                            self.assertAlmostEqual(
                                20 * math.log10(output / initial), gain, delta=0.1
                            )

    def test_preset_tone_balance_in_classic_and_iso(self):
        # Compare actual post-filter output. Neighboring bands interact differently
        # on the two grids, so compare levels rather than individual sliders.
        tones = (63, 1000, 12000)
        for layout in ("Classic", "ISO"):
            for name, strongest, weakest in (
                ("Deep House", 63, 1000),
                ("Clear Vocals", 1000, 63),
                ("Full Treble", 12000, 63),
                ("Treble Cut", 1000, 12000),
                ("Late Night", 1000, 12000),
            ):
                with self.subTest(layout=layout, preset=name):
                    levels = {}
                    for hz in tones:
                        path = self.tone(hz)
                        rms, _ = self.measure(path, eq=PRESETS[name], eq_layout=layout)
                        self.assertAlmostEqual(rms[0], rms[1], places=5)
                        levels[hz] = rms[0]
                    self.assertGreater(20 * math.log10(levels[strongest] / levels[weakest]), 2.5)

    def test_preamp_balance_and_limiter_obey_master_level(self):
        path = self.tone()
        reference, _ = self.measure(path)
        boosted, _ = self.measure(path, eq=[6] + [0] * 10, level=0.5)
        self.assertAlmostEqual(boosted[0] / reference[0], 10 ** (6 / 20) / 2, delta=0.001)
        bypass, _ = self.measure(path, eq=[6] * 11, enabled=False)
        self.assertAlmostEqual(bypass[0], reference[0], delta=0.0001)
        for pan, silent in ((-100, 1), (100, 0)):
            rms, _ = self.measure(path, balance=pan)
            self.assertEqual(rms[silent], 0)
            self.assertAlmostEqual(rms[1 - silent], reference[0], delta=0.0001)
        path = self.tone(amplitude=0.8)
        _, peak = self.measure(path, eq=[12] + [0] * 10, level=0.03)
        self.assertAlmostEqual(peak, 0.03 * 0.98, delta=0.00001)
        _, muted_peak = self.measure(path, eq=[12] * 11, level=0.0)
        self.assertEqual(muted_peak, 0)


class TestStreamSession(unittest.TestCase):
    @staticmethod
    def tags(**fields):
        tags = Gst.TagList.new_empty()
        for key, value in fields.items():
            tags.add_value(Gst.TagMergeMode.REPLACE, key.replace("_", "-"), value)
        return tags

    def test_icy_title_reset_ignores_partial_tags_and_other_streams(self):
        session = StreamSession("https://example.org/station")
        response = Gst.Structure.new_empty("response-headers")
        response.set_value("Icy-MetaInt", "8192")
        response.set_value("Icy-Name", "Radio local")
        header = Gst.Structure.new_empty("http-headers")
        header.set_value("http-status-code", 200)
        header.set_value("response-headers", response)
        self.assertTrue(session.headers(header))
        tags = self.tags(title="DJ Alpha – One — Remix", audio_codec="MP3")
        self.assertTrue(session.read_tags(tags))
        self.assertFalse(session.read_tags(tags))
        partial = self.tags(genre="Jazz")
        self.assertTrue(session.read_tags(partial))
        self.assertFalse(session.read_tags(self.tags(audio_codec="AAC")))
        info = session.display({})
        self.assertEqual((info["artist"], info["title"]), ("DJ Alpha", "One — Remix"))
        empty = self.tags(audio_codec="MP3")
        self.assertTrue(session.read_tags(empty))
        self.assertFalse(session.read_tags(empty))
        self.assertEqual(session.display({})["title"], "Radio local")
        self.assertEqual(session.tags, {"station": "Radio local", "genre": "Jazz"})
        session.begin()
        self.assertTrue(session.read_tags(tags))
        self.assertFalse(session.read_tags(empty))
        self.assertIn("title", session.tags)

    def test_stream_metadata_does_not_mix_successive_tracks(self):
        session = StreamSession("https://example.org/live")
        session.live = True
        self.assertTrue(session.read_tags(self.tags(title="Mix", artist="Host", album="Old")))
        self.assertTrue(session.read_tags(self.tags(title="Gazda — Program")))
        self.assertEqual(session.display({}), {"artist": "Gazda", "title": "Program"})
        self.assertTrue(session.read_tags(self.tags(title="AC-DC - Live - Part 2")))
        self.assertEqual(session.display({}), {"artist": "AC-DC", "title": "Live - Part 2"})
        session.live = False
        self.assertEqual(session.display({})["title"], "AC-DC - Live - Part 2")
        self.assertFalse(session.read_tags(self.tags(audio_codec="MP3")))

    def test_idle_deadline_tracks_real_progress_and_protects_http_files(self):
        with patch("radio.time.monotonic", return_value=100) as now:
            session = StreamSession("https://example.org/station")
            now.return_value += 10
            session.buffering(50)
            now.return_value += 10
            session.buffering(20)
            session.buffering(50)
            session.progress(0, 0)
            self.assertFalse(session.timed_out)
            now.return_value += 3
            session.progress(0, 0)
            self.assertTrue(session.timed_out)
            session.progress(1, 0)
            self.assertFalse(session.timed_out)
            now.return_value += 20
            session.progress(1, 1)
            self.assertFalse(session.timed_out)
            session.live = True
            session.progress(1, 1)
            self.assertTrue(session.timed_out)
            session.begin()
            self.assertFalse(session.timed_out)
            self.assertTrue(session.ever_started)

    def test_retry_after_limits_and_stable_playback(self):
        stream = StreamSession("https://example.org/station")
        stream.http_status = 503
        stream.server_delay = 9
        with patch("radio.time.monotonic", return_value=100):
            self.assertTrue(stream.schedule())
            self.assertEqual(stream.retry_at, 109)
        stream.begin()
        stream.live = True
        self.assertTrue(stream.schedule(disconnected=True))
        stream.begin()
        self.assertTrue(stream.schedule(disconnected=True))
        stream.begin()
        self.assertFalse(stream.schedule(disconnected=True))
        with patch("radio.time.monotonic", return_value=100) as now:
            stream.resume()
            for second in range(1, 31):
                now.return_value += 1
                stream.progress(second, second - 1)
        self.assertTrue(stream.schedule(disconnected=True))
        stream.begin()
        stream.server_delay = 600
        self.assertFalse(stream.schedule(disconnected=True))

    def test_retry_after_parsing_and_non_radio_disconnect(self):
        from radio import retry_after

        self.assertEqual(retry_after("5"), 5)
        self.assertEqual(retry_after("Sun, 06 Nov 1994 08:49:37 GMT"), 0)
        self.assertIsNone(retry_after("unknown"))
        stream = StreamSession("https://example.org/sample.mp3")
        stream.progress(2, 1)
        self.assertFalse(stream.schedule(disconnected=True))
        self.assertFalse(stream.schedule(network_error=True))

    def test_sliding_hls_window_does_not_restore_retries_on_clock_jumps_or_eos(self):
        with patch("radio.time.monotonic", return_value=100) as now:
            stream = StreamSession("https://example.org/live.m3u8")
            stream.hls_live = True
            stream.attempts = 2
            now.return_value += 0.1
            stream.progress(7200, 0)
            self.assertEqual(stream.attempts, 2)
            self.assertFalse(stream.schedule(disconnected=True))
            now.return_value += 100
            stream.resume()
            now.return_value += 0.1
            stream.progress(7300, 7200)
            self.assertEqual(stream.attempts, 2)
            now.return_value += 13
            stream.progress(7300, 7300)
            self.assertTrue(stream.timed_out)
            self.assertTrue(stream.schedule(network_error=True))
            stream.begin()
            self.assertFalse(stream.hls_live)
            self.assertFalse(stream.schedule(network_error=True))

    def test_adaptive_download_backoff_is_optional_on_older_plugins(self):
        element = Mock()
        element.find_property.return_value = None
        configure_hls(None, element, {"reconnect": True})
        element.set_property.assert_not_called()
        element.find_property.return_value = True
        for enabled, count in ((True, 3), (False, 0)):
            configure_hls(None, element, {"reconnect": enabled})
            element.set_property.assert_any_call("retry-backoff-factor", 1.0)
            element.set_property.assert_any_call("max-retries", count)


class TestState(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "linxamp" / "state.json"
        self.store = StateStore(self.path)
        self.initial = self.store.load()

    def test_validate_nested_settings_and_preserve_order(self):
        data = {
            "lang": "bogus",
            "repeat": "bogus",
            "theme": "bogus",
            "volume": True,
            "fade": -10,
            "balance": 500,
            "shuffle": 1,
            "eq": [None] * 11,
            "presets": {"valid": [1] * 11, "wrong": [10] * 10, "bad": [""] * 11},
            "queue": [DEMO, 15, DEMO, "\x00", None, {}, [], "", "one", "\ud800"],
            "library": [None, "two", "one", "two"],
            "index": 200,
            "playlist": "missing",
            "playlists": {"Valid": [DEMO, None, DEMO], "bad": {}, " ": []},
            "history": list(map(str, range(550))),
        }
        state = validate(data)
        for key in ("lang", "theme", "repeat", "shuffle", "eq", "volume"):
            self.assertEqual(state[key], self.initial[key])
        self.assertEqual(state["balance"], 100)
        self.assertEqual(state["fade"], 0)
        self.assertEqual(state["presets"], {"valid": [1] * 11})
        self.assertEqual(state["queue"], [DEMO, DEMO, "one"])
        self.assertEqual(state["library"], ["two", "one"])
        self.assertEqual(state["index"], 2)
        self.assertEqual(state["playlist"], "Valid")
        self.assertEqual(state["playlists"], {"Valid": [DEMO, DEMO]})
        self.assertEqual(len(state["history"]), 500)

    def test_only_new_profiles_receive_modern_silver_and_its_palette(self):
        self.assertTrue(self.store.fresh)
        self.assertEqual(self.initial["skin"], MODERN)
        self.assertEqual(self.initial["color_theme"], "Good Ol' Winamp")
        self.assertEqual(self.initial["skin_scale"], 0)
        for raw, skin, colors in (
            ({"volume": 45}, "", ""),
            ({"skin": "", "color_theme": "Forest"}, "", "Forest"),
            ({"skin": MODERN}, MODERN, ""),
            ({"skin": MODERN, "color_theme": "Blues"}, MODERN, "Blues"),
            ({"skin": "/music/silver.wsz"}, "/music/silver.wsz", ""),
        ):
            settings = validate(dict(raw, skin_scale=130))
            self.assertEqual((settings["skin"], settings["color_theme"]), (skin, colors))
            self.assertEqual(settings["skin_scale"], 130)
        self.path.parent.mkdir()
        self.store.backup.write_text('{"skin":"","skin_scale":125}')
        recovered = self.store.load()
        self.assertTrue(self.store.recovered)
        self.assertFalse(self.store.fresh)
        self.assertEqual((recovered["skin"], recovered["color_theme"]), ("", ""))
        self.assertEqual(recovered["skin_scale"], 125)

    def test_recover_backup_without_losing_damaged_file(self):
        self.initial["queue"] = [DEMO, DEMO, "你好"]
        self.store.write(self.initial)
        newer = {**self.initial, "queue": [DEMO]}
        self.store.write(newer)
        self.assertEqual(self.path.stat().st_mode & 0o077, 0)
        self.assertEqual(self.store.backup.stat().st_mode & 0o077, 0)
        self.assertEqual(json.loads(self.store.backup.read_bytes()), self.initial)
        self.path.write_bytes(b'{"queue":[')
        recovered = StateStore(self.path)
        self.assertEqual(recovered.load(), self.initial)
        self.assertTrue(recovered.recovered)
        self.assertTrue(recovered.damaged)
        recovered.write(newer)
        self.assertEqual(json.loads(recovered.backup.read_bytes()), self.initial)
        (damaged,) = self.path.parent.glob("state-damaged-*.json")
        self.assertEqual(damaged.read_bytes(), b'{"queue":[')
        self.assertEqual(StateStore(self.path).load(), newer)

    def test_first_save_and_missing_or_invalid_files(self):
        self.path.parent.mkdir()
        self.path.write_bytes(b"not valid JSON")
        self.assertEqual(self.store.load(), defaults(fresh=False))
        self.assertTrue(self.store.damaged)
        self.assertFalse(self.store.recovered)
        self.store.write(self.initial)
        self.path.unlink()
        fresh = StateStore(self.path)
        self.assertEqual(fresh.load(), self.initial)
        self.assertTrue(fresh.recovered)
        self.assertFalse(fresh.damaged)

    def test_interrupted_replace_leaves_complete_session(self):
        self.store.write(self.initial)
        before = self.path.read_bytes()
        original = os.replace

        def fail_final_replace(src, dest):
            if Path(dest) == self.path:
                raise OSError("disk full")
            return original(src, dest)

        with patch("os.replace", side_effect=fail_final_replace), self.assertRaises(OSError):
            self.store.write({**self.initial, "queue": ["another"]})
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(StateStore(self.path).load(), self.initial)
        self.assertFalse(list(self.path.parent.glob(".saving-*")))

    @patch("state.CATALOG_MIN", 2)
    def test_station_catalog_reuse_and_recovery(self):
        state = self.initial
        urls = ["https://example.org/a", "https://example.org/b"]
        state["station_names"] = dict(zip(urls, ["Unu", "Doi"]))
        state["playlists"] = {"Radio": urls * 2, "Music": [DEMO]}
        state["playlist"] = "Radio"
        state["queue"] = urls.copy()
        self.store.write(state)
        first = self.store.catalog_path
        self.assertEqual(first.stat().st_mode & 0o077, 0)
        self.assertNotIn(urls[0], self.path.read_text())
        self.assertEqual(self.store.load(), state)
        state["volume"] = 23
        with patch("state.saved_stations", side_effect=AssertionError):
            self.store.write(state)
        self.assertEqual(self.store.catalog_path, first)
        self.assertEqual(StateStore(self.path).load(), state)
        state["station_names"][urls[1]] = "Nou"
        state["queue"].reverse()
        self.store.write(state)
        second = self.store.catalog_path
        self.assertNotEqual(second, first)
        self.assertTrue(first.exists())
        self.assertEqual(StateStore(self.path).load(), state)
        second.unlink()
        restored = self.store.load()
        self.assertTrue(self.store.recovered)
        self.assertTrue(self.store.damaged)
        self.assertEqual(restored["queue"], urls)
        self.assertEqual(restored["station_names"][urls[1]], "Doi")
        self.store.write(restored)
        self.assertEqual(StateStore(self.path).load(), restored)

    @patch("state.CATALOG_MIN", 2)
    def test_shared_catalog_recovers_after_valid_json_corruption(self):
        state = self.initial
        urls = ["https://example.org/a", "https://example.org/b"]
        state["station_names"] = dict(zip(urls, ["Unu", "Doi"]))
        state["playlist"] = "Radio"
        state["playlists"] = {"Radio": urls * 2}
        self.store.write(state)
        path = self.store.catalog_path
        mirror = path.with_suffix(".json.bak")
        self.assertNotEqual(path.stat().st_ino, mirror.stat().st_ino)
        self.assertFalse(mirror.stat().st_mode & 0o077)
        before = mirror.stat().st_mtime_ns
        with patch("state.saved_stations", side_effect=AssertionError):
            for url in urls:
                state["history"].insert(0, url)
                self.store.write(state)
        self.assertEqual(mirror.stat().st_mtime_ns, before)
        path.write_text(path.read_text().replace("Unu", "Alt"))
        recovered = self.store.load()
        self.assertTrue(self.store.damaged and self.store.recovered)
        self.assertEqual(recovered["station_names"], state["station_names"])
        self.assertEqual(recovered["playlists"], state["playlists"])
        self.assertEqual(recovered["history"], urls[:1])
        self.store.write(recovered)
        self.assertNotEqual(path, self.store.catalog_path)
        self.assertEqual(StateStore(self.path).load(), recovered)

    @patch("state.CATALOG_MIN", 2)
    def test_history_only_station_drops_after_last_reference(self):
        state = self.initial
        urls = ["https://example.org/" + name for name in ("a", "b", "c")]
        state["queue"] = urls[:2]
        state["history"] = urls[2:]
        state["station_names"] = dict(zip(urls, ["A", "B", "C"]))
        self.store.write(state)
        self.assertEqual(self.store.load(), state)
        state["history"].clear()
        self.store.write(state)
        self.assertNotIn(urls[2], self.store.load()["station_names"])

    @patch("state.CATALOG_MIN", 2)
    def test_failed_radio_saves_leave_no_partial_catalogs_or_stale_cache(self):
        state = self.initial
        urls = ["https://example.org/a", "https://example.org/b"]
        state.update(station_names=dict(zip(urls, ["Unu", "Doi"])), queue=urls)
        self.store.write(state)
        first = self.store.catalog_path
        saved = self.path.read_bytes()
        files = set(self.path.parent.iterdir())
        replace = Path.replace

        for target in (self.store.backup, self.path):

            def no_space(path, dest, blocked=target):
                if dest == blocked:
                    raise OSError("No space left")
                return replace(path, dest)

            with patch.object(Path, "replace", no_space):
                for title in ("Trei", "Patru"):
                    state["station_names"][urls[0]] = title
                    with self.assertRaises(OSError):
                        self.store.write(state)
                    self.assertEqual(self.path.read_bytes(), saved)
                    self.assertEqual(self.store.catalog_path, first)
                    self.assertEqual(set(self.path.parent.iterdir()), files)
                    self.assertEqual(StateStore(self.path).load()["station_names"][urls[0]], "Unu")

        self.store.write(state)
        self.assertEqual(StateStore(self.path).load(), state)

    @patch("state.CATALOG_MIN", 2)
    def test_interrupted_first_save_keeps_the_catalog_referenced_by_its_backup(self):
        state = self.initial
        urls = ["https://example.org/a", "https://example.org/b"]
        state.update(station_names=dict(zip(urls, ["Unu", "Doi"])), queue=urls)
        replace = Path.replace

        def no_space(path, dest):
            if dest == self.path:
                raise OSError("No space left")
            return replace(path, dest)

        with patch.object(Path, "replace", no_space), self.assertRaises(OSError):
            self.store.write(state)
        self.assertFalse(self.path.exists())
        self.assertEqual(self.store.load(), state)
        self.assertTrue(self.store.recovered)
        self.store.write(state)
        self.assertEqual(StateStore(self.path).load(), state)

    @patch("state.CATALOG_MIN", 2)
    def test_unreferenced_catalog_expires_only_after_backup_rotates(self):
        state = self.initial
        urls = ["https://example.org/a", "https://example.org/b"]
        state["station_names"] = dict(zip(urls, ["Unu", "Doi"]))
        state["playlists"] = {"Radio": urls.copy()}
        state["playlist"] = "Radio"
        self.store.write(state)
        first = self.store.catalog_path
        state["playlists"]["Radio"].reverse()
        self.store.write(state)
        second = self.store.catalog_path
        self.assertTrue(first.exists())
        self.assertNotEqual(first, second)
        state["playlists"]["Radio"].pop()
        self.store.write(state)
        self.assertFalse(first.exists())
        self.assertFalse(first.with_suffix(".json.bak").exists())
        self.assertTrue(second.exists())
        self.assertEqual(StateStore(self.path).load()["station_names"], {urls[1]: "Doi"})
        self.store.write(state)
        self.assertFalse(second.exists())

    def test_reject_unsafe_catalog_references(self):
        self.store.write(self.initial)
        for token in ("../outside", 42, "a" * 31, "a" * 33):
            self.path.write_text(json.dumps({"catalog": token, "queue": ["bad"]}))
            self.assertEqual(self.store.load(), self.initial)
            self.assertTrue(self.store.recovered)


class TestTags(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def sample(self, suffix):
        path = self.root / ("Piesă 🎧." + suffix)
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-i",
                DEMO,
                "-t",
                "0.35",
                "-vn",
                "-metadata",
                "title=Țară 🎧",
                "-metadata",
                "genre=Electronic",
                "-metadata",
                "album_artist=Various Artists",
                "-metadata",
                "date=2026",
                *soak.demo_encoder_options(suffix),
                str(path),
            ],
            check=True,
        )
        return path

    def test_unicode_tag_roundtrip(self):
        fields = {
            "title": "Cântec 🎧",
            "artist": "عربي",
            "album": "東京",
            "albumartist": "Tiến",
            "genre": "Jazz",
            "date": "2026-03-17",
            "tracknumber": "03/12",
            "discnumber": "2/2",
        }
        for fmt in ("mp3", "flac", "m4a", "ogg", "opus"):
            with self.subTest(fmt=fmt):
                path = self.sample(fmt)
                self.assertEqual(metadata(str(path))["albumartist"], "Various Artists")
                write_tags(path, fields, signature(path))
                info = metadata(str(path))
                for field, value in fields.items():
                    expected = "3/12" if field == "tracknumber" and fmt == "m4a" else value
                    self.assertEqual(info[field], expected)
                self.assertGreater(info["length"], 0.3)
                write_tags(path, {"genre": "", "artist": ""}, signature(path))
                info = metadata(str(path))
                self.assertFalse(info.get("genre"))
                self.assertFalse(info["artist"])
                self.assertEqual(info["album"], fields["album"])

    def test_alac_audio_bitrate_and_existing_cache(self):
        from mutagen.mp4 import MP4, MP4Cover

        from media import TagCache

        path = self.root / "lossless.m4a"
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "anoisesrc=duration=2:sample_rate=44100:seed=9",
                "-ac",
                "2",
                "-c:a",
                "alac",
                str(path),
            ],
            check=True,
        )
        audio = MP4(path)
        # A large cover must not count towards the audio stream's bitrate.
        audio["covr"] = [MP4Cover(b"\xff\xd8" + bytes(150_000) + b"\xff\xd9")]
        audio.save()
        stream = json.loads(
            subprocess.check_output(
                [
                    "ffprobe",
                    "-v",
                    "quiet",
                    "-select_streams",
                    "a:0",
                    "-show_entries",
                    "stream=bit_rate",
                    "-of",
                    "json",
                    str(path),
                ]
            )
        )["streams"][0]
        expected = round(int(stream["bit_rate"]) / 1000)
        self.assertGreater(expected, 0)
        src = str(path)
        # Some muxers write an average bitrate into the ALAC descriptor.
        # Reproduce a file where the entry is missing on any FFmpeg version.
        audio.info.bitrate = 0
        with patch("media.mutagen.File", return_value=audio):
            info = metadata(src)
            self.assertEqual(info["bitrate"], expected)
            self.assertEqual(info["rate"], 44100)
            self.assertEqual(info["channels"], 2)
            cache = TagCache(self.root / "old.sqlite3")
            self.addCleanup(cache.close)
            stat = path.stat()
            cache.db.execute(
                "INSERT INTO tags VALUES (?,?,?,?)",
                (
                    src,
                    stat.st_mtime_ns,
                    stat.st_size,
                    json.dumps({"version": 4, "tags": dict(info, bitrate=0)}),
                ),
            )
            self.assertEqual(cache.read(src), info)
            cache.flush()
        with patch("media.metadata") as read_tags:
            self.assertEqual(cache.read(src), info)
            read_tags.assert_not_called()

    def test_mp4_missing_or_invalid_sample_table_preserves_tags(self):
        from mutagen.mp4 import MP4Info

        from media import cached_tags

        path = self.root / "broken.m4a"
        path.write_bytes(b"\0\0\0\x0cftypM4A ")
        tag = Mock(info=Mock(spec=MP4Info, length=5, bitrate=0, sample_rate=44100, channels=2))
        tag.get.side_effect = lambda key, *_: ["Title"] if key == "title" else []
        with patch("media.mutagen.File", return_value=tag):
            info = metadata(str(path))
        self.assertEqual(info["bitrate"], 0)
        self.assertEqual(info["title"], "Title")
        self.assertEqual(info["rate"], 44100)
        for fmt, bitrate in [("M4A", 320), ("FLAC", 0), ("MP3", 128)]:
            tags = dict(info, fmt=fmt, bitrate=bitrate)
            self.assertEqual(cached_tags({"version": 4, "tags": tags}), tags)

    def test_malformed_cache_records_are_rebuilt(self):

        from media import CACHE_VERSION, TagCache

        path = self.sample("mp3")
        cache = TagCache(self.root / "cache.sqlite3")
        self.addCleanup(cache.close)
        expected = cache.read(str(path))
        cache.flush()
        for bad in [
            {"genre": [123]},
            {"length": "0"},
            {"rate": None},
            {"bitrate": float("nan")},
            {"replaygain": []},
            {"replaygain": {"replaygain-track-peak": -1}},
        ]:
            with self.subTest(bad=bad):
                cache.db.execute(
                    "UPDATE tags SET data = ?",
                    (json.dumps({"version": CACHE_VERSION, "tags": {**expected, **bad}}),),
                )
                self.assertEqual(cache.read(str(path)), expected)
                cache.flush()
        with patch("media.metadata") as read_tags:
            self.assertEqual(cache.read(str(path)), expected)
            read_tags.assert_not_called()

    def test_read_only_formats(self):
        for fmt in ("wma", "wav", "wv", "mp4"):
            with self.subTest(fmt=fmt):
                path = self.sample(fmt)
                info = metadata(str(path))
                self.assertEqual(info["title"], "Țară 🎧")
                self.assertEqual(info["artist"], "LinxAmp Studio")
                self.assertEqual(info["genre"], "Electronic")
                self.assertEqual(info["date"], "2026")
                with self.assertRaises(PermissionError):
                    write_tags(path, {"title": "Changed"}, signature(path))

    def test_artwork_preserved_and_preferred_over_sidecar(self):
        from mutagen.flac import Picture
        from mutagen.id3 import APIC
        from mutagen.mp4 import MP4Cover

        (self.root / "Folder.jpg").write_bytes(b"folder")
        for fmt in ("mp3", "flac", "m4a", "opus", "ogg"):
            with self.subTest(fmt=fmt):
                path = self.sample(fmt)
                self.assertEqual(cover(str(path)), b"folder")
                audio = mutagen.File(path)
                if fmt == "mp3":
                    audio.tags.add(APIC(mime="image/jpeg", type=4, desc="back", data=b"back"))
                    audio.tags.add(APIC(mime="image/jpeg", type=3, desc="front", data=b"front"))
                elif fmt == "m4a":
                    audio["covr"] = [MP4Cover(b"front")]
                else:
                    pic = Picture()
                    pic.mime, pic.type, pic.data = "image/jpeg", 3, b"front"
                    if fmt == "flac":
                        audio.add_picture(pic)
                    else:
                        audio["metadata_block_picture"] = [base64.b64encode(pic.write()).decode()]
                audio.save()
                self.assertEqual(cover(str(path)), b"front")
                write_tags(path, {"artist": "New artist"}, signature(path))
                self.assertEqual(cover(str(path)), b"front")

    def test_original_survives_cancelled_or_conflicting_edits(self):
        path = self.sample("m4a")
        original = path.read_bytes()
        before = signature(path)
        for changes in ({"invalid": "x"}, {"tracknumber": "10000000"}, {"discnumber": "x"}):
            with self.assertRaises(ValueError):
                write_tags(path, changes, before)
            self.assertEqual(path.read_bytes(), original)
        alias = self.root / "link.m4a"
        alias.symlink_to(path)
        write_tags(alias, {"artist": "Another writer"}, before)
        self.assertTrue(alias.is_symlink())
        with self.assertRaises(FileExistsError):
            write_tags(path, {"title": "Stale edit"}, before)
        self.assertEqual(metadata(str(path))["artist"], "Another writer")
        self.assertEqual(metadata(str(path))["title"], "Țară 🎧")
        self.assertFalse(list(self.root.glob(".linxamp-*")))

    def test_changed_during_copy_and_no_disk_space(self):
        path = self.sample("mp3")
        original = path.read_bytes()
        with (
            patch("tag_editor.shutil.copy2", side_effect=OSError("disk full")),
            self.assertRaises(OSError),
        ):
            write_tags(path, {"artist": "new"}, signature(path))
        self.assertEqual(path.read_bytes(), original)
        from shutil import copy2

        def edited_by_someone_else(src, dst):
            copy2(src, dst)
            path.write_bytes(b"another version")

        with (
            patch("tag_editor.shutil.copy2", side_effect=edited_by_someone_else),
            self.assertRaises(FileExistsError),
        ):
            write_tags(path, {"artist": "new"}, signature(path))
        self.assertEqual(path.read_bytes(), b"another version")
        self.assertFalse(list(self.root.glob(".linxamp-*")))


class TestShuffleOrder(unittest.TestCase):
    def test_permutations_and_rewind(self):
        for size in (1, 2, 3, 10, 31):
            for seed in range(10):
                order = ShuffleOrder(random.Random(seed))
                current = seed % size
                self.assertEqual(order.previous(current), current)
                for _ in range(6):
                    sequence = [current]
                    for _ in range(size - 1):
                        current = order.next(current, size, wrap=False)
                        sequence.append(current)
                    self.assertEqual(sorted(sequence), list(range(size)))
                    self.assertIsNone(order.next(current, size, wrap=False))
                    for target in reversed(sequence[:-1]):
                        current = order.previous(current)
                        self.assertEqual(current, target)
                    for target in sequence[1:]:
                        current = order.next(current, size, wrap=False)
                        self.assertEqual(current, target)
                    next_start = order.next(current, size, wrap=True)
                    if size > 1:
                        self.assertNotEqual(current, next_start)
                    current = next_start

    def test_priorities_survive_edits_without_drawing_twice(self):
        order = ShuffleOrder(random.Random(8))
        order.prioritize([5, 2])
        self.assertEqual(order.next(0, 6, wrap=False), 5)
        order.remap({0: 3, 2: 2, 3: 1, 5: 0})
        order.appended(4, 2)
        order.prioritize([5, 4, 5])
        current = 0
        remaining = []
        while (current := order.next(current, 6, wrap=False)) is not None:
            remaining.append(current)
        self.assertEqual(remaining, [5, 4, 2, 1])
        self.assertEqual(order.previous(1), 2)
        self.assertEqual(order.previous(2), 4)
        self.assertEqual(order.previous(4), 5)
        self.assertEqual(order.previous(5), 0)
        self.assertEqual(order.previous(0), 3)


class TestPanelLayout(unittest.TestCase):
    def test_classic_scale_shared_edges_with_no_rounding_gaps(self):
        settings = layout_defaults()
        settings.update(
            skin_panels=["eq", "playlist", "library"],
            skin_scale=100,
            skin_wide=True,
            skin_aligned=True,
            skin_sizes={"playlist": [405, 357]},
        )
        for width in range(500, 681):
            _, panels, _ = fit(settings, QRect(0, 0, width, 640))
            main, eq, editor, library = (panels[k] for k in ("main", "eq", "playlist", "library"))
            self.assertEqual(extent(panels)[0], width)
            self.assertEqual(library.width(), width)
            self.assertEqual(main.right(), eq.right())
            self.assertEqual(main.bottom() + 1, eq.top())
            self.assertEqual(eq.right() + 1, editor.left())
            self.assertEqual(editor.right(), library.right())
            self.assertEqual(eq.bottom(), editor.bottom())
            self.assertEqual(editor.bottom() + 1, library.top())

    def test_classic_place_tools_next_to_a_detached_library(self):
        area = QRect(-1400, 31, 1400, 783)
        host = QRect(-1400, 31, 275, 348)
        library = QRect(-1400, 387, 680, 290)
        size = QRect(0, 0, 510, 365).size()
        self.assertEqual(
            tool_position(host, size, area, [host], side_first=True), QPoint(-1117, 31)
        )
        self.assertEqual(
            tool_position(host, size, area, [host], side_first=False), QPoint(-1400, 387)
        )
        pos = tool_position(host, size, area, [host, library], side_first=True)
        tool = QRect(pos, size)
        self.assertTrue(area.contains(tool))
        self.assertFalse(tool.intersects(host))
        self.assertFalse(tool.intersects(library))

    def test_classic_place_tools_in_a_tight_gap(self):
        area = QRect(0, 0, 1024, 400)
        host = QRect(0, 0, 250, 400)
        other = QRect(760, 0, 264, 400)
        for width in (510, 525):
            size = QRect(0, 0, width, 365).size()
            pos = tool_position(host, size, area, [host, other], side_first=True)
            tool = QRect(pos, size)
            self.assertTrue(area.contains(tool))
            self.assertEqual(
                tool.intersected(host).width() + tool.intersected(other).width(), width - 510
            )


class WindowCase(unittest.TestCase):
    fresh_profile = False

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        os.environ["LINXAMP_TEST_SINK"] = "1"
        # All window test classes share Qt's one application for this process.
        # Creating another can crash during interpreter shutdown.
        cls.app = QApplication.instance() or application()

    def setUp(self):
        # A Python error inside a Qt callback may only reach sys.excepthook
        # while the surrounding Qt operation still reports success.
        hook = patch("sys.excepthook", side_effect=sys.excepthook)
        self.addCleanup(hook.stop)
        self.addCleanup(hook.start().assert_not_called)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        env = patch.dict(os.environ, HOME=temp.name, XDG_CONFIG_HOME=temp.name)
        env.start()
        self.addCleanup(env.stop)
        if not self.fresh_profile:
            # Start regular-window tests in an existing single-window profile.
            path = config_path()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('{"skin":"","color_theme":""}')
        self.w = Window()
        self.w.show()
        # A standalone Xvfb display has no window manager to grant focus.
        if self.app.platformName() == "xcb":
            self.w.activateWindow()
        QTest.qWait(50)

    def tearDown(self):
        self.w.shutdown()
        self.w.hide()
        self.w.deleteLater()
        QTest.qWait(30)

    def classic_skin(self):
        path = self.root / "sample.wsz"
        bitmap = self.root / "sheet.bmp"
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
            image = QImage(344, 433, QImage.Format.Format_RGB32)
            image.fill(QColor("#243586"))
            image.save(str(bitmap))
            for sheet in SHEETS:
                archive.write(bitmap, "skin/" + sheet.upper() + ".BMP")
            archive.writestr("skin/PLEDIT.TXT", "[Text]\nNormal=#abc123\nNormalBG=#000000")
            archive.writestr(
                "skin/REGION.TXT", "[Normal]\nNumPoints=4\nPointList=1,0 275,0 275,116 1,116"
            )
            archive.writestr("../ignore.html", "ignored")
        return str(path)

    def reopen(self):
        self.w.shutdown()
        self.w.hide()
        self.w.deleteLater()
        QTest.qWait(20)
        self.w = Window()
        self.w.show()
        return self.w


class TestFirstSkin(WindowCase):
    fresh_profile = True

    def test_new_window_and_restart_then_choose_regular(self):
        w = self.w
        self.assertEqual(w.desk.skin.path, MODERN)
        self.assertEqual(w.colors, themes.MODERN_PRESETS["Good Ol' Winamp"])
        self.assertEqual(w.s["skin_scale"], 0)
        self.assertTrue(all(w.desk.panels[k].isVisible() for k in ("main", "eq", "playlist")))
        w = self.reopen()
        self.assertEqual(w.desk.skin.path, MODERN)
        self.assertEqual(w.s["color_theme"], "Good Ol' Winamp")
        w.desk.change("skin_scale", 130)
        w.set_skin("")
        w.set_colors("")
        w = self.reopen()
        self.assertIsNone(w.desk)
        self.assertIsNone(w.colors)
        self.assertEqual(w.s["skin_scale"], 130)

    def test_launch_with_archive_uses_its_original_colors(self):
        path = self.classic_skin()
        self.w.open_items([path], startup=True)
        self.assertEqual(self.w.desk.skin.path, path)
        self.assertIsNone(self.w.colors)
        self.w.set_colors("Forest")
        w = self.reopen()
        w.open_items([path], startup=True)
        self.assertEqual(w.colors, themes.BUILTIN["Forest"])

    def test_first_platform_matches_saved_skin_and_honors_overrides(self):
        with patch.dict(
            os.environ,
            QT_QPA_PLATFORM="",
            WAYLAND_DISPLAY="wayland-test",
            XDG_SESSION_TYPE="wayland",
            DISPLAY=":9",
        ):
            self.assertEqual(classic_platform([]), ["-platform", "xcb;wayland"])
            self.w.save()
            self.assertEqual(classic_platform([]), ["-platform", "xcb;wayland"])
            self.w.config.unlink()
            self.w.config.with_suffix(".json.bak").write_text('{"skin":""}')
            self.assertEqual(classic_platform([]), ["-platform", "wayland;xcb"])
            self.w.config.with_suffix(".json.bak").unlink()
            os.environ["DISPLAY"] = ""
            self.assertEqual(classic_platform([]), ["-platform", "wayland"])
            os.environ["QT_QPA_PLATFORM"] = "wayland"
            self.assertEqual(classic_platform([]), [])


class TestLinxAmp(WindowCase):
    def test_relative_saved_track_can_play_and_publish_an_absolute_uri(self):
        w = self.w
        src = os.path.relpath(DEMO)
        w.queue[:] = [src, src]
        w.start(0)
        wait_for(lambda: w.engine.position > 0.1)
        remote = Mock(w=w)
        remote.track_id.return_value = desktop.dbus.ObjectPath("/org/linxamp/track/1")
        props = desktop.Mpris.GetAll(remote, desktop.PLAYER)
        self.assertEqual(props["Metadata"]["xesam:url"], Path(src).absolute().as_uri())
        self.assertEqual(w.queue, [src, src])

    def test_native_window_moves_are_independent_of_track_order(self):
        w = self.w
        w.queue[:] = [DEMO, "https://radio.example/test"]
        w.refresh()
        original = w.queue.copy()
        for use_skin in (False, True):
            if use_skin:
                w.set_skin(self.classic_skin())
            w.move(50, 30)
            w.move(QPoint(30, 50))
            self.assertIs(w.find(int(w.winId())), w)
            self.assertEqual(w.queue, original)
        w.move_tracks([1], -1)
        self.assertEqual(w.queue, original[::-1])

    def test_classic_align_edges_and_restore_custom_split(self):
        w = self.w
        layout = "h+0 v+0 v v main thinger library eq playlist"
        w.s.update(
            skin_layout=layout,
            skin_scale=100,
            skin_sizes={"playlist": [405, 357], "main": [275, 116], "eq": [290, 122]},
        )
        w.set_skin(self.classic_skin())
        d = w.desk
        main, eq, editor, library = (d.panels[k] for k in ("main", "eq", "playlist", "library"))
        before = [p.geometry() for p in (main, eq, editor)]
        d.align_panels()
        self.assertTrue(d.side_by_side())
        self.assertEqual(main.width(), eq.width())
        width = min(680, w.screen().availableGeometry().width())
        split = round(275 * width / 680)
        height = round(232 * width / 680)
        self.assertEqual(editor.geometry(), QRect(split, 0, width - split, height))
        d.toggle("eq")
        self.assertEqual(editor.height(), main.height())
        d.toggle("eq")
        d.library()
        self.assertEqual(
            library.geometry(), QRect(0, height, width, round(522 * width / 680) - height)
        )
        d.toggle("library")
        self.assertTrue(validate(w.s)["skin_aligned"])
        d.align_panels()
        self.assertEqual(w.s["skin_layout"], layout)
        self.assertEqual([p.geometry() for p in (main, eq, editor)], before)
        d.align_panels(False)
        self.assertEqual(main.width(), editor.width())
        self.assertEqual(editor.y(), main.height() + eq.height())
        d.resize_panel("playlist", 400, 190)
        self.assertFalse(w.s["skin_aligned"])
        self.assertEqual(editor.y(), main.height() + eq.height())
        self.assertEqual(editor.width(), 400)

    def test_classic_alignment_fractional_zoom_and_floating_tools(self):
        w = self.w
        w.set_skin(self.classic_skin())
        d = w.desk
        d.change("skin_scale", 125)
        d.align_panels(True)
        d.change("skin_panels", ["eq", "playlist", "thinger"])
        editor = d.panels["playlist"]

        def stack():
            return sum(
                d.panels[key].height()
                for key in ("main", "eq", "thinger")
                if not d.panels[key].isWindow()
            )

        self.assertEqual(editor.height(), stack())
        d.shade("eq")
        self.assertEqual(editor.height(), stack())
        d.shade("eq")
        d.detach("eq")
        d.resize_panel("eq", 400, 169)
        self.assertEqual(d.panels["eq"].width(), 400)
        self.assertTrue(w.s["skin_aligned"])
        self.assertEqual(editor.height(), stack())
        d.dock("eq")
        self.assertEqual(editor.height(), stack())
        d.detach("playlist")
        d.attach_at("playlist", "eq", "bottom")
        self.assertFalse(w.s["skin_aligned"])
        self.assertEqual(editor.y(), d.panels["eq"].geometry().bottom() + 1)

    def test_classic_library_is_styled_once_at_its_fitted_size(self):
        w = self.w
        w.s.update(skin_panels=["library"], skin_scale=150)
        with patch.object(w.bottom, "setStyleSheet", wraps=w.bottom.setStyleSheet) as apply:
            w.set_skin(self.classic_skin())
            apply.assert_called_once()
            scale = w.desk.panels["library"].scale
            font = max(11, min(16, round(10 * scale)))
            self.assertEqual(w.table.verticalHeader().defaultSectionSize(), font + 10)
            self.assertIn(f"font-size:{font}px", w.bottom.styleSheet())
            w.set_colors("Forest")
            self.assertEqual(apply.call_count, 2)
            self.assertIn("#8ff7a0", w.bottom.styleSheet())

    def test_classic_palette_follows_library_and_dialogs(self):
        w = self.w
        app = QApplication.instance()
        original = app.styleSheet()
        w.s["skin_scale"] = 100
        w.set_skin(self.classic_skin())
        d = w.desk
        d.toggle("library")
        w.set_colors("Forest")
        for color in ("#071e19", "#8ff7a0"):
            self.assertIn(color, app.styleSheet())
            self.assertIn(color, w.bottom.styleSheet())
        self.assertEqual(w.search.height(), w.columns_btn.height())
        self.assertEqual(w.table.model().accent.name(), "#8ff7a0")
        w.jump()
        dlg = w.jump_dialog
        d.place_tool(dlg, QRect(0, 0, 2300, 1600))
        self.assertFalse(dlg.geometry().intersects(w.frameGeometry()))
        dlg.reject()
        w.set_colors("")
        self.assertIn("#abc123", app.styleSheet())
        w.set_skin("")
        self.assertEqual(app.styleSheet(), original)
        self.assertEqual(w.columns_btn.height(), 34)
        self.assertFalse(w.bottom.styleSheet())

    def test_classic_brand_and_colors_across_renderers(self):
        w = self.w
        w.set_skin(self.classic_skin())
        w.set_transparency(0)
        d = w.desk
        d.change("skin_scale", 175)
        w.set_colors("Forest")
        for style in STYLES:
            d.skin.artwork = style
            for smooth in (False, True):
                d.change("skin_smooth", smooth)
                main = d.panels["main"]
                for shaded in (["main"], []):
                    d.change("skin_shaded", shaded)
                    with patch("skin_render.label", wraps=skin_render.label) as draw:
                        main.grab()
                    self.assertIn("LinxAmp", [c.args[2] for c in draw.call_args_list])
                for panel, x, y in ((main, 74, 56), (d.panels["playlist"], 80, 60)):
                    image = panel.grab().toImage()
                    color = image.pixelColor(round(x * panel.scale), round(y * panel.scale))
                    self.assertEqual(color.name(), themes.BUILTIN["Forest"][1])

    def test_classic_eq_labels_match_actual_frequencies_with_smoothing_on_or_off(self):
        w = self.w
        w.set_skin(self.classic_skin())
        d = w.desk
        for style in STYLES:
            d.skin.artwork = style
            for smooth in (False, True):
                d.change("skin_smooth", smooth)
                for layout, bands in (("Classic", BANDS), ("ISO", ISO_BANDS)):
                    w.option("eq_layout", layout)
                    panel = d.panels["eq"]
                    with patch("skin_render.label", wraps=skin_render.label) as draw:
                        panel.grab()
                    captions = {call.args[2] for call in draw.call_args_list}
                    for hz in bands:
                        caption = f"{hz / 1000:g}K" if hz >= 1000 else f"{hz:g}"
                        self.assertIn(caption, captions, (style, smooth, layout))
                        self.assertIn(f"{hz:g} Hz", panel.controls)

    def test_classic_fixed_controls_keep_number_and_time_columns_in_rtl(self):
        w = self.w
        w.set_skin(self.classic_skin())
        d = w.desk
        d.skin.artwork = skin_render.SILVER
        d.change("skin_scale", 150)
        eq, editor = d.panels["eq"], d.panels["playlist"]
        before = [p.grab().toImage() for p in (eq, editor)]
        w.s["lang"] = "ar"
        w.build()
        self.assertTrue(w.isRightToLeft())
        for panel, image in zip((eq, editor), before):
            self.assertEqual(panel.grab().toImage(), image, panel.key)

    def test_classic_custom_colors_preview_cancel_save_restore(self):
        w = self.w
        w.set_skin(self.classic_skin())
        engine = w.engine
        w.set_colors("Forest")
        name = "Radio & Blue"

        def preview(dialog):
            dialog.name.setText("Forest")
            self.assertFalse(dialog.save.isEnabled())
            dialog.name.setText(name)
            dialog.fields[3].setText("bad")
            self.assertFalse(dialog.save.isEnabled())
            dialog.fields[3].setText("#1122FF")
            self.assertTrue(dialog.save.isEnabled())
            self.assertEqual(w.colors[3], "#1122ff")
            self.assertEqual(w.s["color_theme"], "Forest")
            return accepted

        for accepted in (False, True):
            with patch.object(themes.ColorEditor, "exec", new=preview):
                themes.edit(w)
            if not accepted:
                self.assertEqual(w.colors, themes.BUILTIN["Forest"])
                self.assertFalse(w.s["custom_themes"])
        w.save()
        stored = StateStore(w.config).load()
        self.assertEqual(stored["color_theme"], name)
        self.assertEqual(stored["custom_themes"][name][3], "#1122ff")
        self.assertEqual(
            validate(dict(stored, custom_themes={name: ["invalid"]}))["color_theme"], ""
        )
        w.set_skin("")
        self.assertIs(w.engine, engine)
        self.assertEqual(w.c["accent"], "#1122ff")
        menu = QMenu()
        w.colors_menu(menu)
        actions = menu.actions()[0].menu().actions()
        actions[0].trigger()
        self.assertIsNone(w.colors)
        next(a for a in actions if a.text() == "Radio && Blue").trigger()
        self.assertEqual(w.colors[3], "#1122ff")
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            actions[-1].menu().actions()[0].trigger()
        self.assertIsNone(w.colors)
        self.assertFalse(w.s["custom_themes"])

    def test_classic_vector_panels_at_fractional_zoom(self):
        w = self.w
        w.set_skin(self.classic_skin())
        d = w.desk
        d.change("skin_panels", ["eq", "playlist", "thinger", "library"])
        d.change("skin_floating", ["eq", "playlist", "library", "thinger"])
        d.skin.parts.clear()
        for style in STYLES:
            d.skin.artwork = style
            for scale in (100, 175, 300):
                d.change("skin_scale", scale)
                for panel in d.panels.values():
                    self.assertFalse(panel.grab().isNull())
                    self.assertTrue(panel.vector)
                    self.assertTrue(panel.mask().isEmpty())
                main = d.panels["main"]
                self.assertEqual(main.hit(QPoint(50, 96)), "Play")
                self.assertIn("Presets", d.panels["eq"].controls)
            d.change("skin_shaded", ["main", "eq", "playlist"])
            for key in ("main", "eq", "playlist"):
                self.assertFalse(d.panels[key].grab().isNull())
            d.change("skin_shaded", [])
        self.assertFalse(d.skin.parts)
        d.change("skin_smooth", False)
        self.assertFalse(main.grab().isNull())
        self.assertFalse(main.vector)
        self.assertFalse(main.mask().isEmpty())

    def test_classic_display_updates_preserve_controls_and_background(self):
        w = self.w
        w.set_skin(self.classic_skin())
        d = w.desk
        d.skin.artwork = skin_render.SILVER
        d.change("skin_scale", 125)
        main = d.panels["main"]
        w.engine.duration = 0
        w.draw_time(0, 0)
        QTest.qWait(50)
        self.assertNotIn("Jump to time", main.controls)
        w.engine.duration = 42.5
        w.draw_time(0, 42.5)
        QTest.qWait(30)
        self.assertIn("Jump to time", main.controls)
        for smooth in (True, False):
            d.change("skin_smooth", smooth)
            QTest.qWait(30)
            key = main.backdrop.cacheKey()
            with (
                patch.object(main, "draw", wraps=main.draw) as rebuild,
                patch.object(main, "draw_seek", wraps=main.draw_seek) as seek,
                patch.object(main, "spectrum", wraps=main.spectrum) as spectrum,
            ):
                d.scroll_title()
                main.update_display("spectrum")
                QTest.qWait(30)
                self.assertTrue(spectrum.called)
                self.assertFalse(seek.called)
                w.engine.position += 1.5
                w.draw_time(w.engine.position, w.engine.duration)
                QTest.qWait(30)
                self.assertTrue(seek.called)
                self.assertFalse(rebuild.called)
            self.assertEqual(main.backdrop.cacheKey(), key)
            self.assertEqual(main.hit(QPoint(50, 96)), "Play")
            self.assertEqual(main.hit(QPoint(100, 74)), "Jump to time")
            main.update()
            QTest.qWait(30)
            self.assertNotEqual(main.backdrop.cacheKey(), key)
        w.engine.duration = 0
        w.draw_time(0, 0)
        QTest.qWait(30)
        self.assertNotIn("Jump to time", main.controls)
        d.change("skin_shaded", ["main"])
        QTest.qWait(30)
        self.assertIsNone(main.backdrop)

    def test_playlist_clock_keeps_hours_without_rebuilding_rows(self):
        w = self.w
        w.set_skin(self.classic_skin())
        d = w.desk
        d.skin.artwork = skin_render.BASE
        d.change("skin_scale", 125)
        playlist = d.panels["playlist"]
        w.s["remaining_time"] = True
        w.engine.duration = 3800
        w.draw_time(0, 3800)
        QTest.qWait(50)
        for smooth in (True, False):
            d.change("skin_smooth", smooth)
            QTest.qWait(30)
            controls = playlist.controls.copy()
            self.assertIn("Queue", controls)
            with (
                patch.object(playlist, "row_text", wraps=playlist.row_text) as rows,
                patch.object(playlist, "text", wraps=playlist.text) as labels,
            ):
                w.engine.position += 1
                w.draw_time(w.engine.position, 3800)
                QTest.qWait(30)
                self.assertFalse(rows.called)
                label, limit = labels.call_args.args[2:]
                self.assertEqual(label, w.elapsed.text())
                self.assertTrue(label.startswith("−1:03:"))
                self.assertGreaterEqual(limit, len(label))
            self.assertEqual(playlist.controls, controls)

    def test_shortcuts_identify_running_copy(self):
        from PyQt6.QtWidgets import QLabel

        w = self.w
        seen = []

        def inspect():
            dialog = self.app.activeModalWidget()
            for item in dialog.findChildren(QLabel):
                if launcher.VERSION in item.text():
                    seen.append((item.text(), item.toolTip()))
            dialog.reject()

        QTimer.singleShot(0, inspect)
        w.help()
        self.assertEqual(self.app.applicationVersion(), launcher.VERSION)
        self.assertEqual(len(seen), 1)
        self.assertIn(self.app.platformName(), seen[0][0])
        self.assertEqual(Path(seen[0][1]), Path(__file__).resolve().with_name("linxamp.py"))

    def test_classic_jump_preserves_panel_layout(self):
        w = self.w
        w.queue[:] = [
            "https://example.test/one",
            "https://example.test/two",
            "https://example.test/one",
        ]
        w.lookup.stations.update({w.queue[0]: "Radio România Actualități", w.queue[1]: "Digi FM"})
        w.s.update(
            skin_layout="v+0 v v h main playlist thinger library eq",
            skin_scale=100,
            skin_sizes={"playlist": [429, 454]},
        )
        w.set_skin(self.classic_skin())
        panels = w.desk.panels

        def layout():
            return {k: p.geometry() for k, p in panels.items() if p.isVisible()}

        before = layout()
        self.assertNotIn("library", before)
        QTest.keyClick(w, Qt.Key.Key_J)
        dlg = w.jump_dialog
        self.assertIsNotNone(dlg)
        self.assertEqual(layout(), before)
        dlg.query.setText("absent")
        self.assertFalse(dlg.play.isEnabled())
        dlg.query.setText("actualitati romania")
        self.assertEqual(dlg.model.indices, [0, 2])
        QTest.keyClick(dlg.query, Qt.Key.Key_Down)
        with patch.object(w, "start") as play:
            QTest.keyClick(dlg.query, Qt.Key.Key_Return)
            play.assert_called_once_with(2)
        self.assertIsNone(w.jump_dialog)
        w.jump()
        QTest.keyClick(w.jump_dialog.query, Qt.Key.Key_Escape)
        self.assertIsNone(w.jump_dialog)
        self.assertEqual(layout(), before)
        self.assertEqual(w.s["skin_panels"], ["eq", "playlist"])

    def test_jump_opens_at_a_late_track_without_visiting_the_entire_queue(self):
        w = self.w
        w.queue[:] = [DEMO] * 20000
        w.index = 19910
        w.set_skin(self.classic_skin())
        calls = 0
        original = Matches.rowCount

        def count(model, parent=None):
            nonlocal calls
            calls += 1
            return original(model, parent)

        with patch.object(Matches, "rowCount", count):
            w.jump()
            dlg = w.jump_dialog
            wait_for(dlg.query.hasFocus)
            view = dlg.results
            self.assertEqual(view.currentIndex().row(), w.index)
            self.assertTrue(view.viewport().rect().intersects(view.visualRect(view.currentIndex())))
        self.assertLess(calls, len(w.queue) // 2)
        dlg.query.setText("#4096")
        QTest.qWait(40)
        position = view.visualRect(view.currentIndex()).center()
        with patch.object(w, "start") as play:
            QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=position)
            QTest.mouseDClick(view.viewport(), Qt.MouseButton.LeftButton, pos=position)
            play.assert_called_once_with(4095)
        self.assertIsNone(w.jump_dialog)

    def test_jump_delayed_match_and_keyboard_navigation(self):
        w = self.w
        w.queue[:] = [f"https://example.test/{i}" for i in range(300)]
        w.lookup.stations[w.queue[-1]] = "Radio România Actualități"
        w.set_skin(self.classic_skin())
        w.jump()
        dlg = w.jump_dialog
        wait_for(dlg.query.hasFocus)
        QTest.keyClick(dlg.query, Qt.Key.Key_PageDown)
        self.assertGreater(dlg.results.currentIndex().row(), 1)
        QTest.keyClick(dlg.query, Qt.Key.Key_PageUp)
        self.assertEqual(dlg.results.currentIndex().row(), 0)
        # Force the first scan to yield after 128 rows, independent of CPU speed.
        with patch("jump.monotonic", side_effect=[0, 1]):
            dlg.query.setText("actualitati radio romania")
        self.assertEqual(dlg.model.rowCount(), 0)
        self.assertTrue(dlg.model.timer.isActive())
        with patch.object(w, "start") as play:
            QTest.keyClick(dlg.query, Qt.Key.Key_Return)
            wait_for(lambda: w.jump_dialog is None)
            play.assert_called_once_with(299)

    def test_jump_delayed_play_next_does_not_interrupt_playback(self):
        w = self.w
        w.queue[:] = [DEMO] + [f"https://example.test/{i}" for i in range(300)]
        w.set_skin(self.classic_skin())
        w.jump()
        dlg = w.jump_dialog
        wait_for(dlg.query.hasFocus)
        with patch("jump.monotonic", side_effect=[0, 1]):
            dlg.query.setText("/299")
        with patch.object(w, "start") as play:
            QTest.keyClick(dlg.query, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
            wait_for(lambda: w.jump_dialog is None)
            play.assert_not_called()
        self.assertEqual(w.index, 0)
        self.assertEqual(w.queue[:2], [DEMO, "https://example.test/299"])

    def test_jump_pending_enter_cancelled_by_edit_or_escape(self):
        w = self.w
        w.queue[:] = [f"https://example.test/{i}" for i in range(300)]
        w.set_skin(self.classic_skin())
        w.jump()
        dlg = w.jump_dialog
        with patch.object(w, "start") as play:
            for edit in (True, False):
                with patch("jump.monotonic", side_effect=[0, 1]):
                    dlg.query.setText("/299")
                QTest.keyClick(dlg.query, Qt.Key.Key_Return)
                if edit:
                    dlg.query.setText("#2")
                    self.assertEqual(dlg.model.indices, [1])
                else:
                    QTest.keyClick(dlg.query, Qt.Key.Key_Escape)
                QTest.qWait(30)
            play.assert_not_called()
        self.assertIsNone(w.jump_dialog)

    def test_jump_refines_after_metadata_arrives(self):
        w = self.w
        src = "https://example.test/stream"
        w.queue[:] = [src, DEMO, src]
        w.set_skin(self.classic_skin())
        w.jump()
        dlg = w.jump_dialog
        dlg.query.setText("romani")
        self.assertFalse(dlg.model.indices)
        w.lookup.stations[src] = "Radio România"
        w.lookup.station_changed(src)
        dlg.query.setText("romania")
        self.assertEqual(dlg.model.indices, [0, 2])
        dlg.reject()

    def test_open_jump_follows_new_titles_and_appended_rows_with_duplicates(self):
        w = self.w
        one, two = "https://example.test/a", "https://example.test/b"
        w.queue[:] = [DEMO, one, two, one]
        w.lookup.update_stations({one: "Radio România"})
        w.set_skin(self.classic_skin())
        w.jump()
        dlg = w.jump_dialog
        dlg.query.setText("radio")
        self.assertEqual(dlg.model.indices, [1, 3])
        dlg.results.setCurrentIndex(dlg.model.index(1))
        w.lookup.update_stations({two: "Radio Moldova"})
        w.refresh_background()
        self.assertEqual(dlg.model.indices, [1, 2, 3])
        self.assertEqual(dlg.results.currentIndex().row(), 2)
        w.queue.append(two)
        w.refresh_background()
        self.assertEqual(dlg.model.indices, [1, 2, 3, 4])
        self.assertEqual(dlg.results.currentIndex().row(), 2)
        dlg.query.setText("moldova")
        self.assertEqual(dlg.model.indices, [2, 4])
        w.lookup.update_stations({two: "Știri"})
        w.refresh_background()
        self.assertFalse(dlg.model.indices)
        self.assertFalse(dlg.play.isEnabled())
        dlg.reject()

    def test_jump_reindex_keeps_late_selection_and_cancels_stale_enter(self):
        w = self.w
        urls = [f"https://example.test/old/{i:04d}" for i in range(500)]
        w.queue[:] = urls
        w.set_skin(self.classic_skin())
        w.jump()
        dlg = w.jump_dialog
        wait_for(dlg.query.hasFocus)
        dlg.query.setText("old")
        wait_for(lambda: not dlg.model.timer.isActive())
        dlg.results.setCurrentIndex(dlg.model.index(496))
        w.lookup.update_stations({urls[0]: "Radio"})
        with patch("jump.monotonic", side_effect=[0, 1]):
            w.refresh_background()
        self.assertTrue(dlg.model.timer.isActive())
        wait_for(lambda: not dlg.model.timer.isActive())
        self.assertEqual(dlg.results.currentIndex().row(), 496)
        with patch.object(w, "start") as play:
            with patch("jump.monotonic", side_effect=[0, 1]):
                dlg.query.setText("0499")
            QTest.keyClick(dlg.query, Qt.Key.Key_Return)
            self.assertIsNotNone(dlg.pending_action)
            w.queue[:] = ["https://example.test/new/0499"]
            w.refresh_background()
            wait_for(lambda: not dlg.model.timer.isActive())
            self.assertIsNone(dlg.pending_action)
            play.assert_not_called()
            self.assertEqual(dlg.model.indices, [0])
            self.assertIs(w.jump_dialog, dlg)
        dlg.reject()

    def test_classic_jump_number_and_play_next(self):
        w = self.w
        w.queue[:] = [
            DEMO,
            "https://example.test/a",
            "https://example.test/b",
            "https://example.test/a",
        ]
        w.set_skin(self.classic_skin())
        w.jump()
        dlg = w.jump_dialog
        wait_for(dlg.query.hasFocus)
        dlg.query.setText("#3")
        self.assertEqual(dlg.model.indices, [2])
        self.assertTrue(dlg.next_up.isEnabled())
        with patch.object(w, "start") as play:
            QTest.keyClick(dlg.query, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
            play.assert_not_called()
        self.assertIsNone(w.jump_dialog)
        self.assertEqual(w.index, 0)
        self.assertEqual(
            w.queue,
            [DEMO, "https://example.test/b", "https://example.test/a", "https://example.test/a"],
        )
        w.jump()
        dlg = w.jump_dialog
        dlg.query.setText("#2")
        w.queue.pop(1)
        with patch.object(w, "start") as play:
            dlg.accept()
            play.assert_not_called()
            self.assertIs(w.jump_dialog, dlg)
            self.assertEqual(dlg.model.sources, w.queue)
        dlg.reject()

    def test_classic_saved_layout_preserves_queue_and_settings(self):
        w = self.w
        w.set_skin(self.classic_skin())
        d = w.desk
        d.change("skin_scale", 125)
        d.detach("eq")
        d.resize_panel("playlist", 421, 253)
        with patch("classic.QInputDialog.getText", return_value=("  Radio & EQ ", True)):
            d.save_layout()
        d.reset()
        w.set_transparency(38)
        d.load_layout("Radio & EQ")
        self.assertTrue(d.panels["eq"].isWindow())
        self.assertEqual(d.panels["playlist"].width(), 421)
        self.assertEqual(w.transparency, 38)
        self.assertEqual(w.queue, [DEMO])
        d.resize_panel("playlist", 431, 268)
        w.save()
        copy = StateStore(w.config).load()
        self.assertEqual(copy["layouts"]["Radio & EQ"]["skin_sizes"]["playlist"], [421, 253])
        with patch.object(d, "confirm_layout", return_value=True):
            d.delete_layout("Radio & EQ")
        self.assertFalse(w.s["layouts"])
        self.assertEqual(
            validate(
                {"layouts": {"bad": {"skin_panels": [], "queue": ["ignored"], "skin_scale": -12}}}
            )["layouts"]["bad"]["skin_scale"],
            0,
        )
        self.assertEqual(
            validate({"skin_positions": {"eq": [1, True], "main": [-600, 400]}})["skin_positions"],
            {"main": [-600, 400]},
        )

    def test_classic_row_menu_and_select_all(self):
        w = self.w
        w.queue[:] = [DEMO, DEMO, "https://example.test/a"]
        w.set_skin(self.classic_skin())
        editor = w.desk.panels["playlist"]
        editor.setFocus()
        w.run_key("Ctrl+A")
        self.assertEqual(list(editor.selection), [0, 1, 2])
        editor.select([2])
        with patch.object(w, "menu") as menu:
            w.run_key("Shift+F10")
            items = menu.call_args.args[0]
            options = {entry[0]: entry[1] for entry in items if isinstance(entry, tuple)}
            self.assertNotIn("Edit tags", options)
            options["Favorites"]()
            self.assertIn(w.queue[2], w.s["favorites"])
            options["Play next"]()
        self.assertEqual(w.queue, [DEMO, "https://example.test/a", DEMO])

    def test_classic_transparency_preview_and_restore(self):
        w = self.w
        self.assertEqual(w.windowTitle(), "LinxAmp")
        self.assertEqual(QApplication.applicationName(), "LinxAmp")
        self.assertEqual(QApplication.applicationDisplayName(), "LinxAmp")
        self.assertEqual(QApplication.desktopFileName(), "linxamp")
        w.set_transparency(0)
        self.assertEqual(w.centralWidget().transparency, 0)
        w.set_skin(self.classic_skin())
        w.desk.detach("eq")

        def alpha(panel):
            return panel.grab().toImage().pixelColor(100, 50).alpha()

        def adjust(dlg, layout):
            dlg.findChild(QSlider, "transparency").setValue(40)
            for k in ("main", "eq", "playlist"):
                self.assertEqual(alpha(w.desk.panels[k]), 153)
            return False

        with patch.object(w, "accept_dialog", side_effect=adjust):
            w.preferences()
        self.assertEqual(w.transparency, 0)
        self.assertEqual(alpha(w.desk.panels["main"]), 255)
        w.set_transparency(25)
        w.set_skin("")
        self.assertEqual(w.centralWidget().transparency, 25)
        self.assertEqual(validate(w.s)["transparency"], 25)
        self.assertEqual(validate({"transparency": 999})["transparency"], 70)

    def test_classic_scale_button_names_its_action(self):
        w = self.w
        w.set_skin(self.classic_skin())
        w.desk.change("skin_scale", 100)
        main = w.desk.panels["main"]
        main.grab()
        self.assertEqual(main.hit(QPoint(14, 53)), "Scale")
        QTest.mouseClick(main, Qt.MouseButton.LeftButton, pos=QPoint(14, 53))
        self.assertEqual(w.s["skin_scale"], 200)

    def test_classic_skin_playback_and_controls(self):
        w = self.w
        size = w.size()
        w.play()
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current
        w.open_items([self.classic_skin()])
        d = w.desk
        self.assertIsNotNone(d)
        main, eq = d.panels["main"], d.panels["eq"]
        QTest.qWait(40)
        self.assertEqual(d.skin.colors["normal"].name(), "#abc123")
        self.assertFalse(main.mask().isEmpty())
        self.assertFalse((self.root / "ignore.html").exists())
        self.assertEqual(main.width(), round(275 * d.scale))

        def press(widget, x, y):
            QTest.mouseClick(
                widget,
                Qt.MouseButton.LeftButton,
                pos=QPoint(round(x * d.scale), round(y * d.scale)),
            )
            QTest.qWait(15)

        press(main, 115, 60)
        self.assertLess(w.s["volume"], 10)
        press(main, 207, 60)
        self.assertGreater(w.s["balance"], 50)
        press(eq, 51, 23)
        self.assertTrue(w.s["eq_auto"])
        press(eq, 85, 44)
        self.assertGreater(w.s["eq"][1], 10)
        self.assertEqual(w.s["track_eq"][w.src], w.s["eq"])
        press(main, 228, 62)
        self.assertFalse(eq.isVisible())
        press(main, 228, 62)
        self.assertTrue(eq.isVisible())
        press(main, 71, 98)
        wait_for(lambda: w.engine.state == "Paused")
        self.assertFalse(d.timer.isActive())
        press(main, 49, 98)
        wait_for(lambda: w.engine.state == "Playing")
        w.set_skin("")
        QTest.qWait(30)
        self.assertIs(w.engine.current, deck)
        self.assertTrue(w.bottom.isVisible())
        self.assertEqual(w.size(), size)

    def test_classic_library_shortcuts_do_not_reflow_custom_layout(self):
        w = self.w
        w.s.update(
            skin_layout="h+0 v+0 v v main thinger library eq playlist",
            skin_scale=100,
            skin_sizes={"playlist": [430, 455], "main": [275, 116], "eq": [275, 116]},
        )
        w.set_skin(self.classic_skin())
        d = w.desk
        library = d.panels["library"]

        def geometry():
            return [d.panels[k].geometry() for k in ("main", "eq", "playlist")]

        before = geometry()
        for key in ("Ctrl+F", "Alt+L", "Alt+P", "Ctrl+H"):
            w.run_key(key)
            QTest.qWait(20)
            self.assertTrue(library.isWindow(), key)
            self.assertTrue(library.isVisible())
            self.assertEqual(geometry(), before)
            if key == "Ctrl+F":
                w.search.setText("abc")
                QTest.keyClick(w.search, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
                self.assertEqual(w.search.selectedText(), "abc")
                QTest.keyClick(w.search, Qt.Key.Key_Escape)
                self.assertEqual(w.search.text(), "")
                self.assertTrue(library.isVisible())
                QTest.keyClick(w.search, Qt.Key.Key_Escape)
            else:
                d.toggle("library")
            self.assertFalse(library.isVisible())
            self.assertEqual(geometry(), before)
        d.library()
        d.attach_at("library", "main", "top")
        self.assertFalse(library.isWindow())

    def test_classic_panels_and_queue_are_independent(self):
        w = self.w
        path = self.classic_skin()
        w.queue.extend(["https://example.org/a", "https://example.org/b"])
        w.refresh()
        w.set_skin(path)
        d = w.desk
        d.toggle("library")
        d.change("skin_wide", True)
        QTest.qWait(40)
        editor = d.panels["playlist"]
        self.assertEqual(editor.x(), d.panels["main"].width())
        self.assertTrue(w.bottom.isVisible())
        self.assertEqual(w.view, "Library")
        before = w.collection().copy()
        w.table.selectAll()
        QTest.mouseClick(editor, Qt.MouseButton.LeftButton, pos=QPoint(40, 40) * d.scale)
        self.assertEqual(list(editor.selection), [1])
        QTest.keyClick(editor, Qt.Key.Key_Delete)
        self.assertEqual(w.queue, [DEMO, "https://example.org/b"])
        self.assertEqual(w.collection(), before)
        d.detach("eq")
        d.shade("main")
        eq = d.panels["eq"]
        self.assertTrue(eq.isWindow())
        self.assertEqual(d.panels["main"].height(), round(14 * d.scale))
        w.hide()
        self.assertFalse(eq.isVisible())
        w.reveal()
        self.assertTrue(eq.isVisible())
        w.s["theme"] = "Light"
        w.build()
        self.assertTrue(w.desk.panels["eq"].isWindow())
        w.shutdown()
        w.hide()
        other = Window()
        try:
            other.show()
            QTest.qWait(45)
            self.assertEqual(other.s["skin"], path)
            self.assertTrue(other.desk.panels["main"].shaded)
            self.assertTrue(other.desk.panels["eq"].isWindow())
            other.desk.reset()
            self.assertFalse(other.desk.panels["eq"].isWindow())
            self.assertEqual(other.queue, w.queue)
        finally:
            other.shutdown()
            other.hide()
            other.deleteLater()

    def test_classic_resize_each_panel_and_restore(self):
        w = self.w
        w.set_skin(self.classic_skin())
        d = w.desk
        d.change("skin_scale", 100)
        main, eq, editor = (d.panels[k] for k in ("main", "eq", "playlist"))

        def resize(panel, dx, dy):
            start = panel.rect().bottomRight() - QPoint(9, 9)
            end = start + QPoint(dx, dy)
            QTest.mousePress(panel, Qt.MouseButton.LeftButton, pos=start)
            QTest.mouseMove(panel, end)
            QTest.mouseRelease(panel, Qt.MouseButton.LeftButton, pos=end)
            QTest.qWait(20)

        resize(main, 55, 18)
        self.assertEqual(main.width(), 330)
        self.assertEqual(eq.width(), 275)
        resize(eq, 70, 20)
        self.assertEqual(eq.width(), 345)
        resize(editor, 90, 84)
        self.assertEqual(editor.width(), 365)
        self.assertGreater(editor.rows, 4)
        d.attach_at("playlist", "main", "right")
        self.assertEqual(editor.x(), main.width())
        self.assertEqual(editor.y(), main.y())
        before = w.s["skin_sizes"].copy()
        d.detach("eq")
        d.detach("playlist")
        QTest.qWait(20)
        QTest.mouseClick(eq, Qt.MouseButton.LeftButton, pos=QPoint(10, 6))
        self.assertFalse(eq.isWindow())
        self.assertTrue(editor.isWindow())
        w.run_key("Ctrl+Shift+D")
        self.assertFalse(editor.isWindow())
        self.assertEqual(before, w.s["skin_sizes"])
        w.save()
        settings = StateStore(w.config).load()
        self.assertEqual(settings["skin_sizes"], before)
        self.assertEqual(settings["skin_layout"], w.s["skin_layout"])
        self.assertTrue(settings["skin_layout"])
        d.reset()
        self.assertEqual(w.s["skin_sizes"], {})
        self.assertEqual(w.s["skin_layout"], "")

    def test_classic_platform_and_full_title_drag(self):
        w = self.w
        path = self.classic_skin()
        with patch.dict(
            os.environ,
            QT_QPA_PLATFORM="",
            WAYLAND_DISPLAY="wayland-test",
            XDG_SESSION_TYPE="wayland",
            DISPLAY=":9",
            XDG_CURRENT_DESKTOP="ubuntu:GNOME",
        ):
            self.assertEqual(classic_platform([]), ["-platform", "wayland;xcb"])
            self.assertEqual(classic_platform([path]), ["-platform", "xcb;wayland"])
            w.set_skin(path)
            w.save()
            self.assertEqual(classic_platform([]), ["-platform", "xcb;wayland"])
            os.environ["QT_QPA_PLATFORM"] = "wayland"
            self.assertEqual(classic_platform([]), [])
        d = w.desk
        d.change("skin_scale", 100)
        d.resize_panel("playlist", 507, 149)
        d.detach("playlist")
        p = d.panels["playlist"]
        for x in (24, 73, 253, 378, 480):
            self.assertTrue(p.docking_zone(QPoint(x, 7)))
        self.assertFalse(p.docking_zone(QPoint(73, 24)))

    def test_classic_snap_without_pointer_crossing_edge(self):
        target = QRect(540, 320, 275, 116)
        panels = {"eq": target}
        for edge, x, y in (
            ("top", 540, 160),
            ("bottom", 540, 447),
            ("left", 22, 320),
            ("right", 826, 320),
        ):
            rect = QRect(x, y, 507, 149)
            pointer = rect.topLeft() + QPoint(73, 7)
            self.assertFalse(target.contains(pointer))
            self.assertEqual(snap_target(rect, pointer, panels), ("eq", edge))
        self.assertEqual(
            snap_target(QRect(540, 510, 507, 149), QPoint(620, 517), panels), (None, None)
        )
        panels["playlist"] = QRect(815, 320, 275, 116)
        self.assertEqual(
            snap_target(QRect(314, 411, 507, 149), QPoint(674, 418), panels), ("eq", "bottom")
        )

    def test_classic_dock_across_shared_sides(self):
        stack = {"eq": QRect(22, 201, 275, 116), "main": QRect(22, 85, 275, 116)}
        moving = QRect(301, 84, 308, 554)
        hit = snap_target(moving, QPoint(374, 92), stack)
        self.assertEqual(hit, ("main", "right"))
        self.assertEqual(
            seam(moving, "right", "main", stack), (0, {"main": (0, 116), "eq": (0, 116)})
        )
        w = self.w
        w.set_skin(self.classic_skin())
        d = w.desk
        d.change("skin_scale", 100)
        d.resize_panel("playlist", 308, 554)
        main, eq, editor = (d.panels[k] for k in ("main", "eq", "playlist"))
        for edge, x, y in (("right", 301, -1), ("left", -290, 47), ("right", 299, -40)):
            moving.moveTo(x, 85 + y)
            target, side = snap_target(moving, moving.topLeft() + QPoint(73, 8), stack)
            self.assertEqual(side, edge)
            offset, _ = seam(moving, side, target, stack, match=False)
            d.detach("playlist")
            d.attach_at("playlist", target, side, offset, match=False)
            self.assertEqual(editor.y() - main.y(), 0 if y == -1 else y)
            self.assertEqual(eq.pos(), main.pos() + QPoint(0, 116))
            self.assertEqual(editor.x() - main.x(), 275 if edge == "right" else -308)
        self.assertEqual(validate(w.s)["skin_layout"], w.s["skin_layout"])
        d.change("skin_scale", 110)
        self.assertEqual(editor.y() - main.y(), -44)

    def test_classic_match_docked_panel_to_highlight(self):
        w = self.w
        w.set_skin(self.classic_skin())
        d = w.desk
        d.change("skin_scale", 100)
        main, eq, editor = (d.panels[k] for k in ("main", "eq", "playlist"))
        left = Qt.MouseButton.LeftButton

        def drop(x, y, modifier=Qt.KeyboardModifier.NoModifier):
            d.detach("playlist")
            d.resize_panel("playlist", 308, 554)
            QTest.qWait(20)
            grip = QPoint(73, 8)
            dest = main.mapToGlobal(QPoint(x, y) + grip)
            QTest.mousePress(editor, left, modifier, grip)
            QTest.mouseMove(editor, editor.mapFromGlobal(dest))
            QTest.mouseRelease(editor, left, modifier, editor.mapFromGlobal(dest))
            QTest.qWait(20)
            self.assertFalse(editor.isWindow())

        with patch.object(QApplication, "platformName", return_value="xcb"):
            drop(279, -1)
            self.assertEqual(editor.geometry(), QRect(275, 0, 308, 232))
            drop(-315, 47)
            self.assertEqual(editor.geometry(), QRect(0, 0, 308, 232))
            self.assertEqual(main.x(), 308)
            drop(279, 112)
            self.assertEqual(editor.geometry(), QRect(275, 116, 308, 116))
            self.assertEqual(eq.geometry(), QRect(0, 116, 275, 116))
            drop(279, 47, Qt.KeyboardModifier.ControlModifier)
            self.assertEqual(editor.geometry(), QRect(275, 47, 308, 554))
        d.detach("playlist")
        d.resize_panel("playlist", 308, 280)
        d.resize_panel("main", 351, 148)
        d.attach_at("playlist", "main", "top")
        self.assertEqual(editor.width(), 351)
        self.assertEqual(editor.height(), 280)
        d.resize_panel("playlist", 308, 150)
        d.attach_at("eq", "main", "bottom")
        self.assertEqual(eq.size(), main.size())
        self.assertEqual(validate(w.s)["skin_sizes"]["eq"], [351, 148])

    def test_classic_match_row_and_skip_gaps(self):
        row = {
            "main": QRect(20, 50, 275, 116),
            "eq": QRect(295, 50, 275, 116),
            "thinger": QRect(590, 50, 275, 116),
        }
        self.assertEqual(
            seam(QRect(90, 170, 700, 140), "bottom", "eq", row),
            (0, {"main": (0, 275), "eq": (0, 275)}),
        )
        self.assertEqual(
            seam(QRect(282, 170, 290, 140), "bottom", "eq", row), (275, {"eq": (0, 275)})
        )

    def test_classic_mouse_detach_and_snap_repeatedly(self):
        w = self.w
        w.set_skin(self.classic_skin())
        d = w.desk
        d.change("skin_scale", 100)
        editor, eq = d.panels["playlist"], d.panels["eq"]
        left = Qt.MouseButton.LeftButton

        def drag(grip, destination, modifier=Qt.KeyboardModifier.NoModifier):
            QTest.mousePress(editor, left, modifier, grip)
            QTest.mouseMove(editor, editor.mapFromGlobal(destination))
            QTest.mouseRelease(editor, left, modifier, editor.mapFromGlobal(destination))
            QTest.qWait(20)

        with patch.object(QApplication, "platformName", return_value="xcb"):
            for x in (74, 377):
                d.resize_panel("playlist", 507, 149)
                grip = QPoint(x, 8)
                drag(grip, eq.mapToGlobal(QPoint(380, 50) + grip))
                self.assertTrue(editor.isWindow())
                near = eq.mapToGlobal(QPoint(0, eq.height() + 11) + grip)
                drag(grip, near, Qt.KeyboardModifier.ShiftModifier)
                self.assertTrue(editor.isWindow())
                drag(grip, eq.mapToGlobal(QPoint(20, eq.height() + 9) + grip))
                self.assertFalse(editor.isWindow())
                self.assertEqual(editor.y(), eq.y() + eq.height())
                self.assertEqual(
                    editor.geometry(), QRect(eq.x(), eq.y() + eq.height(), eq.width(), 149)
                )
                self.assertIsNone(editor.down)
                self.assertFalse(eq.drop_target)

    def test_classic_dock_at_each_edge(self):
        w = self.w
        w.set_skin(self.classic_skin())
        d = w.desk
        d.change("skin_scale", 125)
        main, eq, editor = (d.panels[k] for k in ("main", "eq", "playlist"))
        for edge, x, y in (
            ("left", 5, 40),
            ("right", 330, 40),
            ("top", 150, 5),
            ("bottom", 150, 110),
        ):
            d.detach("eq")
            self.assertEqual(main.drop_edge(QPoint(x, y)), edge)
            d.attach_at("eq", "main", edge)
            self.assertFalse(eq.isWindow())
            self.assertFalse(eq.geometry().intersects(main.geometry()))
            self.assertFalse(editor.geometry().intersects(eq.geometry()))
            a, b = (eq, main) if edge in ("left", "top") else (main, eq)
            if edge in ("left", "right"):
                self.assertEqual(a.x() + a.width(), b.x())
            else:
                self.assertEqual(a.y() + a.height(), b.y())
        d.change("skin_smooth", False)
        self.assertFalse(w.grab().isNull())
        d.change("skin_smooth", True)
        d.attach_at("playlist", "main", "right")
        d.resize_panel("playlist", 350, 305)
        self.assertEqual(eq.y(), main.height())
        self.assertEqual(editor.y(), 0)
        self.assertEqual(editor.x(), main.width())
        _, small, _ = fit(w.s, QRect(0, 0, 640, 640))
        self.assertEqual(small["eq"].width(), small["main"].width())
        self.assertEqual(small["eq"].top(), small["main"].bottom() + 1)
        self.assertEqual(small["playlist"].left(), small["main"].right() + 1)

    def test_classic_exit_with_floating_tools(self):
        # Exercise the real event loop without shutting down the test runner.
        path = self.classic_skin()
        code = """
import sys
from PyQt6 import sip
from PyQt6.QtCore import QTimer
from linxamp import application, Window, run_player
from state import StateStore
app=application()
w=Window()
w.set_skin(sys.argv[1])
w.show()
w.desk.detach("eq")
w.desk.detach("playlist")
w.play()
path=w.config
QTimer.singleShot(100,w.exit_app)
QTimer.singleShot(2500,lambda:app.exit(9))
assert run_player(app,w)==0
assert sip.isdeleted(w) and sip.isdeleted(w.video) and sip.isdeleted(w.engine)
settings=StateStore(path).load()
assert set(settings["skin_panels"])==set(settings["skin_floating"])=={"eq","playlist"}
"""
        subprocess.run(
            [sys.executable, "-c", code, path],
            env=dict(
                os.environ,
                XDG_CONFIG_HOME=str(self.root / "exit"),
                QT_QPA_PLATFORM="offscreen",
                LINXAMP_TEST_SINK="1",
            ),
            check=True,
            timeout=10,
        )

    def test_classic_large_radio_scroll_and_custom_fields(self):
        w = self.w
        stations = [f"https://example.org/{i}" for i in range(55646)]
        w.queue[:] = stations
        w.lookup.stations.update(dict.fromkeys(stations, "[RO] Post · MP3 128 kbps"))
        w.s["columns"] = ["title", "length", "country"]
        w.refresh()
        w.set_skin(self.classic_skin())
        editor = w.desk.panels["playlist"]
        QTest.qWait(20)
        with patch.object(w.lookup, "get", wraps=w.lookup.get) as read:
            editor.shift(len(stations))
            editor.grab()
            self.assertLessEqual(read.call_count, editor.rows)
        self.assertEqual(editor.top, len(stations) - editor.rows)
        self.assertEqual(
            editor.row_text(0, stations[0], w.lookup.get(stations[0])),
            ("[RO] Post · MP3 128 kbps · RO", ""),
        )
        self.assertFalse(w.desk.timer.isActive())
        w.s["columns"] = ["number", "title", "length"]
        self.assertEqual(
            editor.row_text(6, stations[6], {"title": "Test", "length": 125}), ("7. Test", "2:05")
        )

    def test_classic_invalid_archives_keep_the_active_window(self):
        w = self.w
        normal = w.centralWidget()
        bad = self.root / "broken.wsz"
        for content in (b"", b"PK\x03\x04"):
            bad.write_bytes(content)
            with self.assertRaises(ValueError):
                Skin(bad)
        with zipfile.ZipFile(bad, "w") as archive:
            archive.writestr("main.bmp", b"BM")
        with patch.object(QMessageBox, "warning") as warn:
            w.set_skin(str(bad))
            warn.assert_called_once()
        self.assertIs(w.centralWidget(), normal)
        w.s["skin"] = str(bad)
        w.build()
        self.assertIsNone(w.desk)
        self.assertEqual(w.s["skin"], "")
        self.assertTrue(w.notice.isActive())

    def test_wayland_keyboard_menus_keep_qt_navigation_without_a_pointer_grab(self):
        w = self.w
        menu = QMenu(w)
        child = menu.addMenu("Submenu")
        for surface in (menu, child):
            surface.winId()
        w.keyboard_input = True
        w.prepare_wayland_menu(menu)
        w.keyboard_input = False
        w.prepare_wayland_menu(child)
        for surface in (menu, child):
            self.assertEqual(surface.windowType(), Qt.WindowType.Popup)
            self.assertEqual(surface.windowHandle().type(), Qt.WindowType.ToolTip)
        for surface in (menu, child):
            w.prepare_wayland_menu(surface)
            self.assertEqual(surface.windowHandle().type(), Qt.WindowType.Popup)

    def test_keyboard_menu_positions_follow_toolbar_and_classic_selection(self):
        w = self.w
        w.queue[:] = [DEMO] * 100
        with patch.object(QMenu, "exec", return_value=None) as show:
            for key, button in (("Alt+F", w.menu_btn), ("Ctrl+Alt+W", w.skins_btn)):
                w.run_key(key)
                self.assertEqual(
                    show.call_args.args[-1], button.mapToGlobal(button.rect().bottomLeft())
                )
            w.set_skin(self.classic_skin())
            desk = w.desk
            main, editor = desk.panels["main"], desk.panels["playlist"]
            QTest.qWait(50)
            for key in ("Alt+F", "Alt+Space", "Ctrl+Alt+W"):
                w.run_key(key)
                self.assertTrue(main.rect().contains(main.mapFromGlobal(show.call_args.args[-1])))
            editor.select([92])
            editor.setFocus()
            for detached in (False, True):
                if detached:
                    desk.detach("playlist")
                    QTest.qWait(60)
                editor.shift(-100)
                show.reset_mock()
                with patch.object(w, "exec_menu", wraps=w.exec_menu) as execute:
                    QTest.keyClick(editor, Qt.Key.Key_Menu)
                    self.assertIs(execute.call_args.args[0].parentWidget(), editor.window())
                show.assert_called_once()
                point = editor.mapFromGlobal(show.call_args.args[-1])
                self.assertTrue(editor.rect().contains(point))
                self.assertEqual(editor.row(point / editor.scale), 92)
            self.assertEqual(list(editor.selection), [92])

    def test_menus_and_settings(self):
        w = self.w
        seen = []

        def close_menu():
            popup = self.app.activePopupWidget()
            if popup:
                seen.extend(action.text() for action in popup.actions())
                popup.close()

        QTimer.singleShot(60, close_menu)
        QTest.keyClick(w, Qt.Key.Key_F, Qt.KeyboardModifier.AltModifier)
        self.assertIn("Quit\tCtrl+Q", seen)

        def apply_settings():
            dialog = self.app.activeModalWidget()
            language = dialog.findChild(QComboBox, "language")
            theme = dialog.findChild(QComboBox, "theme")
            language.setCurrentIndex(language.findData("ro"))
            theme.setCurrentIndex(theme.findData("Light"))
            dialog.accept()

        w.play()
        wait_for(lambda: w.engine.position > 0.1)
        tray_actions = w.tray_menu.actions()
        QTimer.singleShot(80, apply_settings)
        w.preferences()
        self.assertEqual(w.s["lang"], "ro")
        self.assertEqual(w.s["theme"], "Light")
        self.assertEqual(w.tray_menu.actions(), tray_actions)
        self.assertEqual(tray_actions[-1].text(), w.t("Quit"))
        self.assertEqual(w.tray_play.text(), "Pauză")
        self.assertEqual(w.engine.state, "Playing")
        w.shutdown()
        other = Window()
        self.assertEqual(other.s["lang"], "ro")
        self.assertEqual(other.engine.state, "Stopped")
        other.shutdown()
        other.deleteLater()

    def test_background_save_coalesces_pending_updates_and_flushes_on_exit(self):
        from threading import Event

        w = self.w
        store = w.state_writer.store
        write = store.write
        entered, release = Event(), Event()
        snapshots = []

        def slow_writer(state):
            snapshots.append(state)
            entered.set()
            release.wait(5)
            write(state)

        w.s["playlists"] = {"Commuting": [DEMO]}
        w.s["presets"] = {"Gentle": [0] * 11}
        with patch.object(store, "write", side_effect=slow_writer):
            try:
                w.autosave()
                wait_for(entered.is_set)
                w.queue.append(DEMO)
                w.s["presets"]["Gentle"][1] = -3
                w.s["playlists"]["Commuting"].append(DEMO)
                for i in range(10):
                    w.set_volume(i)
                    w.autosave()
                self.assertEqual(w.volume.value(), 9)
                self.assertEqual(snapshots[0]["queue"], [DEMO])
                self.assertEqual(snapshots[0]["playlists"]["Commuting"], [DEMO])
                self.assertEqual(snapshots[0]["presets"]["Gentle"][1], 0)
            finally:
                release.set()
            wait_for(lambda: not w.state_writer.busy)
        self.assertEqual(len(snapshots), 2)
        self.assertEqual(json.loads(w.config.read_bytes()), snapshots[1])
        w.set_volume(11)
        w = self.reopen()
        self.assertEqual(w.s["volume"], 11)
        self.assertEqual(w.queue, [DEMO, DEMO])
        self.assertEqual(w.s["presets"]["Gentle"][1], -3)
        self.assertEqual(w.s["playlists"]["Commuting"], [DEMO, DEMO])

    def test_persistent_library_and_cache(self):
        album = self.root / "Muzică"
        album.mkdir()
        original = self.root / "sample.mp3"
        original.write_bytes(Path(DEMO).read_bytes())
        tracks = [str(album / f"Înregistrare {i:04d}.mp3") for i in range(1024)]
        for src in tracks:
            os.link(original, src)
        w = self.w
        w.add([str(album), tracks[0]])
        wait_for(lambda: not w.workers, 8000)
        self.assertEqual(w.queue, [DEMO, *tracks, tracks[0]])
        self.assertEqual(w.s["library"], [DEMO, *tracks])
        self.assertTrue(w.cache_path.exists())
        w.favorite(tracks[127])
        w.remove([128])
        w.switch("Library")
        w.remove([5])
        self.assertNotIn(tracks[4], w.s["library"])
        w.add([tracks[4]])
        wait_for(lambda: not w.workers)
        self.assertEqual(w.s["library"][-1], tracks[4])
        self.assertEqual(len(w.s["library"]), 1025)
        expected_queue = list(w.queue)
        with patch("media.metadata", wraps=metadata) as tagged:
            w = self.reopen()
            w.switch("Library")
            w.select_rows([7, 9])
            wait_for(lambda: w.restorer is None)
            self.assertEqual(w.selected(), [7, 9])
            tagged.assert_not_called()
        self.assertEqual(w.queue, expected_queue)
        self.assertEqual(w.s["favorites"], [tracks[127]])
        self.assertEqual(w.lookup[tracks[127]]["title"], "Midnight Circuit")
        self.assertGreater(w.lookup[tracks[0]]["length"], 35)
        self.assertEqual(len(w.s["library"]), 1025)
        # Replace one link without altering its siblings.
        src = tracks[1]
        Path(src).unlink()
        Path(src).write_bytes(original.read_bytes())
        tags = mutagen.File(src, easy=True)
        tags["title"] = ["Schimbat după import"]
        tags.save()
        Path(tracks[2]).unlink()
        with patch("media.metadata", wraps=metadata) as tagged:
            w = self.reopen()
            wait_for(lambda: w.restorer is None)
            tagged.assert_called_once_with(src)
        self.assertEqual(w.lookup[src]["title"], "Schimbat după import")
        self.assertEqual(w.lookup[tracks[2]]["title"], Path(tracks[2]).stem)
        self.assertEqual(w.queue, expected_queue)

    def test_missing_index_and_background_restore(self):
        import threading

        src = str(self.root / "sample.mp3")
        Path(src).write_bytes(Path(DEMO).read_bytes())
        self.w.add([src])
        wait_for(lambda: not self.w.workers)
        self.w.cache_path.write_bytes(b"damaged")
        started = threading.Event()
        resume = threading.Event()

        def slow_tag_read(path):
            started.set()
            resume.wait(2)
            return metadata(path)

        with patch("media.metadata", side_effect=slow_tag_read):
            w = self.reopen()
            try:
                wait_for(started.is_set)
                w.switch("Library")
                self.assertEqual(w.table.model().index(1, 1).data(), "sample")
                w.search.setText("circuit")
                self.assertEqual(w.visible, [0])
            finally:
                resume.set()
            wait_for(lambda: w.restorer is None)
        self.assertEqual(w.visible, [0, 1])
        self.assertEqual(w.info(src)["title"], "Midnight Circuit")
        self.assertEqual(w.s["library"], [DEMO, src])

    def test_replacing_a_finished_import_discards_queued_results(self):
        w = self.w
        w.add(["https://example.org/cancelled"] * 300)
        self.assertTrue(w.workers[0].wait(5000))
        w.add([DEMO], replace=True)
        wait_for(lambda: not w.workers)
        self.assertEqual(w.queue, [DEMO])
        self.assertEqual(w.s["library"], [DEMO])

    def test_resizing_track_lists_keeps_whole_rows_including_the_last_result(self):
        w = self.w
        w.queue[:] = [DEMO] * 800
        w.refresh()
        for jump in (False, True):
            owner, table = w, w.table
            if jump:
                w.set_skin(self.classic_skin())
                w.jump()
                owner, table = w.jump_dialog, w.jump_dialog.results
                wait_for(w.jump_dialog.query.hasFocus)
            for change in (5, 14, 23):
                owner.resize(owner.width(), owner.height() + change)
                QTest.qWait(20)
                last = table.model().rowCount() - 1
                self.assertEqual(last, 799)
                for row in (0, last, 414):
                    table.selectRow(row)
                    table.scrollTo(table.model().index(row, 0), table.ScrollHint.PositionAtCenter)
                    self.app.processEvents()
                    view = table.viewport()
                    rect = view.mask().boundingRect() if not view.mask().isEmpty() else view.rect()
                    first, end = table.rowAt(rect.top()), table.rowAt(rect.bottom())
                    self.assertLessEqual(first, row)
                    self.assertGreaterEqual(end, row)
                    self.assertEqual(table.rowViewportPosition(first), rect.top())
                    self.assertEqual(
                        table.rowViewportPosition(end) + table.rowHeight(end), rect.bottom() + 1
                    )
        w.jump_dialog.reject()

    def test_select_all_uses_row_ranges_and_keeps_header_sortable(self):
        w = self.w
        names = [f"/sample/{i}.mp3" for i in range(5000)]
        for i, src in enumerate(names):
            w.lookup[src] = {**w.info(), "title": f"Selection {i:05d}"}
        w.queue.extend(reversed(names))
        w.refresh()
        w.table.setFocus()
        model = w.table.model()
        flags = type(model).flags
        calls = 0

        def counted_flags(model, index):
            nonlocal calls
            calls += 1
            return flags(model, index)

        with patch.object(type(model), "flags", counted_flags):
            QTest.keyClick(w.table, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
            self.app.processEvents()
            self.assertEqual(w.selected(), list(range(5001)))
            self.assertLess(calls, 2000)  # Only visible cells should be inspected.
        w.invert_selection()
        self.assertEqual(w.selected(), [])
        w.select_rows([2, 4, 5, 6, 8])
        self.assertEqual(w.selected(), [2, 4, 5, 6, 8])
        w.invert_selection()
        self.assertEqual(w.selected()[:5], [0, 1, 3, 7, 9])
        w.invert_selection()
        self.assertEqual(w.selected(), [2, 4, 5, 6, 8])
        w.search.setText("Selection 0000")
        w.table.selectAll()
        self.assertEqual(w.selected(), list(range(4991, 5001)))
        header = w.table.horizontalHeader()
        center = QPoint(header.sectionViewportPosition(1) + 10, header.height() // 2)
        QTest.mouseClick(header.viewport(), Qt.MouseButton.LeftButton, pos=center)
        self.assertEqual(model.index(0, 1).data(), "Selection 00000")
        self.assertEqual(w.src, DEMO)

    def test_index_tracks_new_tags_and_filtered_durations_with_duplicates(self):
        w = self.w
        src = "/sample/Sun.mp3"
        w.queue.extend([src, src])
        info = {**w.info(), "length": 45, "albumartist": "Muzică din România"}
        w.lookup[src] = info
        w.refresh()
        self.assertIn("2:06", w.count.full)
        w.search.setText("ROMÂNIA")
        self.assertEqual(w.visible, [1, 2])
        self.assertIn("1:30", w.count.full)
        w.tags_saved(src, {**info, "albumartist": "Other", "genre": "Blues", "length": 5})
        self.assertFalse(w.visible)
        w.search.setText("blues")
        self.assertEqual(w.visible, [1, 2])
        self.assertIn("0:10", w.count.full)
        w.lookup.pop(src)
        w.pending_tags.add(src)
        w.search.setText("sun")
        self.assertEqual(w.visible, [1, 2])
        self.assertIn("0:00", w.count.full)
        self.assertEqual(w.table.model().index(0, 1).data(), "Sun")
        self.assertIn(src, w.pending_tags)

    def test_automatic_transition_keeps_selection_and_updates_duplicate_marker(self):
        w = self.w
        w.queue.extend([w.src] * 100)
        w.play()
        wait_for(lambda: w.engine.position > 0.1)
        w.focus_list(52)
        w.select_rows([55, 59])
        w.table.verticalScrollBar().setValue(50)
        model = w.table.model()
        resets = []
        model.modelReset.connect(lambda: resets.append(True))
        w.step(1, automatic=True, fade=0.5)
        wait_for(lambda: w.engine.position > 0.1)
        self.assertEqual(resets, [])
        self.assertEqual(w.index, 1)
        self.assertIsNone(model.index(0, 0).data(Qt.ItemDataRole.DecorationRole))
        self.assertIsNotNone(model.index(1, 0).data(Qt.ItemDataRole.DecorationRole))
        self.assertEqual(w.selected(), [52, 55, 59])
        self.assertEqual(w.table.currentIndex().row(), 52)
        self.assertEqual(w.table.verticalScrollBar().value(), 50)

    def test_history_selection_follows_the_file_when_recent_plays_move(self):
        w = self.w
        copy = self.root / "other.mp3"
        copy.write_bytes(Path(DEMO).read_bytes())
        w.queue.append(str(copy))
        w.play()
        wait_for(lambda: w.s["history"] == [DEMO])
        w.switch("History")
        w.focus_list(0)
        self.assertEqual(w.selected(), [0])
        w.step(1, automatic=True)
        wait_for(lambda: w.s["history"] == [str(copy), DEMO])
        self.assertEqual(w.selected(), [1])
        self.assertEqual(w.table.currentIndex().row(), 1)
        w.step(-1, automatic=True)
        wait_for(lambda: w.s["history"] == [DEMO, str(copy)])
        self.assertEqual(w.selected(), [0])
        self.assertEqual(w.table.currentIndex().row(), 0)

    def test_columns_adapt_to_visible_metadata_and_updates(self):
        w = self.w
        first, second = "/tmp/first.mp3", "/tmp/second.mp3"
        w.lookup[first] = dict(w.info(), title="Empty", artist=" ", album="", length=0)
        w.lookup[second] = dict(w.info(), title="Tagged", artist="One", album="", length=65)
        w.name_playlist("Metadata", [first, second])

        def shown():
            return [k for i, k in enumerate(FIELDS) if not w.table.isColumnHidden(i)]

        self.assertEqual(shown(), ["number", "title", "artist", "length"])
        w.search.setText("Empty")
        self.assertEqual(shown(), ["number", "title"])
        w.lookup[first] = dict(w.lookup[first], album="Collection")
        w.refresh_background()
        self.assertEqual(shown(), ["number", "title", "album"])
        w.search.clear()
        self.assertEqual(shown(), list(DEFAULT_COLUMNS))
        w.s.update(columns=["artist"], hide_empty_columns=True)
        w.search.setText("Empty")
        self.assertEqual(shown(), ["title"])
        w.s["hide_empty_columns"] = False
        w.refresh()
        self.assertEqual(shown(), ["artist"])
        self.assertEqual(w.table.anchor, 2)

    def test_mixed_list_checks_station_names_only_for_fields_they_can_supply(self):
        from columns import visible_fields

        w = self.w
        url = "https://example.org/radio"
        local = "/tmp/local.mp3"
        w.lookup[local] = dict(w.info(), artist="Singer", album="", length=0)
        rows = [local, url]
        stations = Mock(wraps={url: "[RO] News · AAC+ 192 kbps"})
        with patch.object(w.lookup, "stations", stations):
            fields = visible_fields(w.s, w.lookup, rows, range(2), False)
            self.assertEqual(fields, {"number", "title", "artist"})
            stations.get.assert_not_called()
            w.s["columns"] = ["artist", "bitrate", "country", "fmt"]
            fields = visible_fields(w.s, w.lookup, rows, range(2), False)
            self.assertEqual(fields, set(w.s["columns"]))
            stations.get.assert_called_once_with(url)

    def test_columns_dialog_radio_persistence_selection_and_reset(self):
        from PyQt6.QtWidgets import QDialogButtonBox

        w = self.w
        urls = ["https://example.org/a", "https://example.org/b"]
        w.s["station_names"].update(
            zip(urls, ["[RO] News · AAC+ 192 kbps", "[US] Jazz · MP3 64 kbps"])
        )
        w.name_playlist("Stations", urls)
        w.focus_list(0)
        role = QDialogButtonBox.ButtonRole

        def change():
            dlg = self.app.activeModalWidget()
            for key in ("number", "title", "country", "fmt", "bitrate"):
                dlg.findChild(QCheckBox, key).click()
            dlg.findChild(QPushButton, "saveColumns").click()

        QTimer.singleShot(40, change)
        w.columns_btn.click()
        self.assertEqual(w.selected(), [0])
        self.assertTrue(w.table.isColumnHidden(0))
        self.assertEqual(w.table.anchor, 10)
        self.assertEqual(
            [w.table.model().index(0, i).data() for i in (10, 11, 12)], ["RO", "AAC+", "192 kbps"]
        )
        w.sort(12)
        self.assertEqual(w.collection(), urls[::-1])
        self.assertEqual(w.selected(), [1])
        w.focus_list(0)
        self.assertEqual(w.selected(), [0])
        w.invert_selection()
        self.assertEqual(w.selected(), [1])
        w.table.selectAll()
        self.assertEqual(w.selected(), [0, 1])
        w.s.update(theme="Light", lang="ro")
        w.build()
        self.assertEqual(w.selected(), [0, 1])
        self.assertFalse(set(urls) & w.lookup.keys())
        w = self.reopen()
        w.select_playlist("Stations")
        self.assertEqual(w.table.anchor, 10)
        self.assertEqual(w.columns_btn.accessibleName(), "Coloane")

        def reset():
            dlg = self.app.activeModalWidget()
            buttons = dlg.findChild(QDialogButtonBox)
            next(b for b in buttons.buttons() if buttons.buttonRole(b) == role.ResetRole).click()
            dlg.findChild(QCheckBox, "hide_empty_columns").click()
            dlg.findChild(QPushButton, "saveColumns").click()

        QTimer.singleShot(40, reset)
        w.table.horizontalHeader().customContextMenuRequested.emit(QPoint(2, 2))
        self.assertEqual(w.s["columns"], list(DEFAULT_COLUMNS))
        self.assertTrue(all(not w.table.isColumnHidden(i) for i in range(5)))
        self.assertFalse(w.s["hide_empty_columns"])

    def test_window_caption_minimize_restore_and_geometry(self):
        w = self.w
        w.resize(711, 579)
        QTest.qWait(50)
        normal = w.size()
        self.assertLess(w.minimize_btn.x(), w.zoom_btn.x())
        self.assertLess(w.zoom_btn.x(), w.close_btn.x())
        self.assertEqual(w.centralWidget().edge(QPoint(2, 2)), Qt.Edge.TopEdge | Qt.Edge.LeftEdge)
        w.zoom_btn.click()
        QTest.qWait(50)
        self.assertTrue(w.isMaximized())
        self.assertEqual(w.zoom_btn.accessibleName(), w.t("Restore"))
        self.assertFalse(w.centralWidget().edge(QPoint(2, 2)))
        w.minimize_btn.click()
        self.assertTrue(w.isMinimized())
        w.reveal()
        self.assertTrue(w.isMaximized())
        w = self.reopen()
        wait_for(lambda: w.windowHandle().isExposed())
        self.assertTrue(w.isMaximized())
        QTest.mouseDClick(w.caption, Qt.MouseButton.LeftButton, pos=QPoint(130, 20))
        QTest.qWait(60)
        self.assertFalse(w.isMaximized())
        self.assertEqual(w.size(), normal)
        with patch.object(w, "menu") as menu:
            QTest.mouseClick(w.caption, Qt.MouseButton.RightButton, pos=QPoint(130, 20))
            menu.assert_called_once()
            self.assertEqual(menu.call_args.args[0][0][0], "Maximize")
        self.assertFalse(w.isMaximized())

    def test_maximized_skin_and_immediate_compact_restore_while_playing(self):
        w = self.w
        skin = self.classic_skin()
        w.play()
        wait_for(lambda: w.engine.position > 0.1)
        current = w.engine.current
        normal = w.size()
        w.zoom()
        QTest.qWait(90)
        self.assertTrue(w.isMaximized())
        w.set_skin(skin)
        QTest.qWait(90)
        self.assertFalse(w.isMaximized())
        self.assertTrue(w.desk.maximized)
        self.assertEqual(w.desk.normal_size, normal)
        w.set_skin("")
        QTest.qWait(90)
        self.assertTrue(w.isMaximized())
        # A second shortcut can arrive before the compositor has resized us.
        w.zoom()
        w.toggle_compact()
        QTest.qWait(90)
        self.assertFalse(w.isMaximized())
        self.assertTrue(w.compact)
        self.assertTrue(w.isVisible())
        w.toggle_compact()
        wait_for(lambda: w.size() == normal and w.windowHandle().isExposed())
        self.assertFalse(w.isMaximized())
        self.assertIs(w.engine.current, current)

    def test_large_queue_filter_and_sort(self):
        w = self.w
        original = w.info()
        for i in range(10000):
            src = f"/sample/{i}.mp3"
            w.queue.append(src)
            w.lookup[src] = {**original, "title": f"Song {i:05d}"}
        w.refresh()
        model = w.table.model()
        self.assertEqual(model.rowCount(), 10001)
        self.assertEqual(model.index(10000, 1).data(), "Song 09999")
        w.search.setText("Song 0999")
        self.assertEqual(model.rowCount(), 10)
        self.assertEqual(model.index(9, 1).data(), "Song 09999")
        w.select_rows([10000])
        self.assertEqual(w.selected(), [10000])
        w.sort(1)
        w.sort(1)
        self.assertEqual(model.index(0, 1).data(), "Song 09999")
        self.assertEqual(w.src, DEMO)
        w.search.clear()
        self.assertEqual(model.rowCount(), 10001)
        self.assertIsNotNone(model.index(w.index, 0).data(Qt.ItemDataRole.DecorationRole))

    def test_replaygain_settings_apply_on_save_and_preserve_mute(self):
        w = self.w
        w.option("mute", True)
        w.play()
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current
        visible = []

        def change_settings(save):
            dialog = self.app.activeModalWidget()
            mode = dialog.findChildren(QComboBox)[-1]
            preamp, untagged = dialog.findChildren(QDoubleSpinBox)
            visible.append(preamp.isVisible())
            mode.setCurrentIndex(mode.findData("Album"))
            visible.append(preamp.isVisible())
            preamp.setValue(-0.5)
            untagged.setValue(-8)
            for box in dialog.findChildren(QCheckBox):
                if box.text() == w.t("Use only the selected gain type"):
                    box.setChecked(True)
            dialog.accept() if save else dialog.reject()

        QTimer.singleShot(30, lambda: change_settings(False))
        w.preferences()
        self.assertEqual(w.s["replaygain"], "Off")
        self.assertEqual(deck.normalizer.props.amplification, 1)
        QTimer.singleShot(30, lambda: change_settings(True))
        w.preferences()
        self.assertEqual(visible, [False, True, False, True])
        self.assertIs(w.engine.current, deck)
        self.assertEqual(deck.master.props.amplification, 0)
        self.assertAlmostEqual(deck.normalizer.props.amplification, 10 ** (-8.5 / 20))
        self.assertIn("RG -8.5 dB", w.audio_info.full)
        w.save()
        saved = StateStore(w.config).load()
        self.assertEqual(saved["replaygain"], "Album")
        self.assertTrue(saved["rg_strict"])
        self.assertEqual(saved["rg_preamp"], -0.5)
        w.engine.stop()
        self.assertNotIn("RG ", w.audio_info.full)

    def test_crossfade_keeps_replaygain_separate_between_tracks(self):
        w = self.w
        path = self.root / "tagged.flac"
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-i",
                DEMO,
                "-t",
                "5",
                "-metadata",
                "REPLAYGAIN_TRACK_GAIN=-4 dB",
                "-metadata",
                "REPLAYGAIN_ALBUM_GAIN=-11 dB",
                path,
            ],
            check=True,
            timeout=10,
        )
        w.queue.append(str(path))
        w.set_volume(3)
        w.play()
        wait_for(lambda: w.engine.position > 0.1)
        first = w.engine.current
        w.start(1, fade=3)
        wait_for(lambda: w.engine.position > 0.1)
        self.assertIs(w.engine.outgoing, first)
        second = w.engine.current
        w.option("replaygain", "Track")
        self.assertEqual(second.adjustment, Adjustment("Track", -4, -4))
        self.assertEqual(first.adjustment, Adjustment("Untagged", -6, -6))
        w.option("replaygain", "Album")
        self.assertEqual(second.adjustment, Adjustment("Album", -11, -11))
        self.assertIn("RG -11.0 dB", w.audio_info.full)
        self.assertEqual(first.adjustment, Adjustment("Untagged", -6, -6))
        self.assertAlmostEqual(
            first.master.props.amplification + second.master.props.amplification, 0.03
        )
        w.option("replaygain", "Off")
        self.assertEqual(first.normalizer.props.amplification, 1)
        self.assertEqual(second.normalizer.props.amplification, 1)
        self.assertNotIn("RG ", w.audio_info.full)

    def test_live_equalizer_never_changes_master_volume_or_mute(self):
        w = self.w
        w.set_volume(3)
        w.play()
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current
        w.option("balance", 50)
        self.assertAlmostEqual(deck.master.props.amplification, 0.03, places=5)
        w.option("mute", True)
        w.option("eq", [6] + [0] * 10)
        self.assertEqual(deck.master.props.amplification, 0)
        self.assertAlmostEqual(deck.pre.props.amplification, 10 ** (6 / 20), places=5)
        w.option("mute", False)
        self.assertAlmostEqual(deck.master.props.amplification, 0.03, places=5)
        self.assertAlmostEqual(deck.pre.props.amplification, 10 ** (6 / 20), places=5)
        w.option("enabled", False)
        self.assertEqual(deck.pre.props.amplification, 1)
        self.assertAlmostEqual(deck.master.props.amplification, 0.03, places=5)

    def test_fade_stop_shortcuts_and_search_paste(self):
        w = self.w
        w.play()
        wait_for(lambda: w.engine.position > 0.15)
        self.assertFalse(w.stop_after)
        if self.app.platformName() == "offscreen":
            w.focus_search()
            self.app.clipboard().setText("circuit")
            QTest.keyClick(w.search, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
            self.assertEqual(w.search.text(), "circuit")
            self.assertFalse(w.stop_after)
            QTest.keyClick(w.search, Qt.Key.Key_Escape)
        w.engine.seek(12)
        QTest.keyClick(w, Qt.Key.Key_X)
        self.assertLess(w.engine.position, 0.4)
        QTest.keyClick(w, Qt.Key.Key_V, Qt.KeyboardModifier.ShiftModifier)
        self.assertIsNotNone(w.engine.fade_out_at)
        initial = w.engine.current.master.props.amplification
        QTest.qWait(260)
        self.assertGreater(w.engine.current.master.props.amplification, 0)
        self.assertLess(w.engine.current.master.props.amplification, initial)
        wait_for(lambda: w.engine.state == "Stopped")
        self.assertEqual(w.s["volume"], 55)
        w.play()
        wait_for(lambda: w.engine.position > 0.1)
        self.assertAlmostEqual(w.engine.current.master.props.amplification, 0.55, delta=0.001)

    def test_fade_stop_at_end_and_seek_cancellation(self):
        w = self.w
        w.queue.append(DEMO)
        w.play()
        wait_for(lambda: w.engine.position > 0.1)
        w.engine.fade_stop()
        w.engine.seek(8)
        self.assertIsNone(w.engine.fade_out_at)
        w.engine.seek(w.engine.duration - 0.25)
        w.engine.fade_stop()
        wait_for(lambda: w.engine.state == "Stopped")
        self.assertEqual(w.index, 0)

    def test_keyboard_playlist_controls(self):
        w = self.w
        w.queue[:] = [DEMO] + [f"/sample/song-{i}.mp3" for i in range(6)]
        w.refresh()
        QTest.keyClick(w, Qt.Key.Key_J)
        QTest.keyClicks(w.search, "song-")
        QTest.keyClick(w.search, Qt.Key.Key_Down)
        self.assertEqual(w.selected(), [1])
        QTest.keyClick(w.table, Qt.Key.Key_Down)
        self.assertEqual(w.selected(), [2])
        QTest.keyClick(w.table, Qt.Key.Key_I, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(w.selected(), [1, 3, 4, 5, 6])
        QTest.keyClick(w.table, Qt.Key.Key_I, Qt.KeyboardModifier.ControlModifier)
        QTest.keyClick(w.table, Qt.Key.Key_Q)
        self.assertEqual(w.queue[1], "/sample/song-1.mp3")
        w.focus_list(0)
        QTest.keyClick(w.table, Qt.Key.Key_R, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(w.selected(), [6])
        self.assertEqual(w.queue[0], DEMO)
        QTest.keyClick(w.table, Qt.Key.Key_Delete)
        self.assertNotIn("/sample/song-1.mp3", w.queue)
        self.assertEqual(w.selected(), [5])
        QTest.keyClick(w.table, Qt.Key.Key_Escape)
        self.assertEqual(w.search.text(), "")
        w.toggle_compact()
        QTest.qWait(50)
        QTest.keyClick(w, Qt.Key.Key_E, Qt.KeyboardModifier.AltModifier)
        self.assertFalse(w.compact)
        self.assertEqual(w.selected(), [0])

    def test_hotkeys_and_seek(self):
        w = self.w
        self.assertEqual(w.s["lang"], "en")
        self.assertEqual(w.engine.state, "Stopped")
        w.focus_search()
        QTest.keyClicks(w.search, "zxcvb j srl")
        self.assertEqual(w.search.text(), "zxcvb j srl")
        self.assertEqual(w.engine.state, "Stopped")
        QTest.keyClick(w.search, Qt.Key.Key_Escape)
        QTest.keyClick(w, Qt.Key.Key_Space)
        wait_for(lambda: w.engine.position > 0.15)
        self.assertTrue(any(w.scope.data))
        QTest.keyClick(w, Qt.Key.Key_C)
        self.assertEqual(w.engine.state, "Paused")
        QTest.mouseClick(w.seek, Qt.MouseButton.LeftButton, pos=QPoint(w.seek.width() // 2, 10))
        self.assertAlmostEqual(w.engine.position, 18, delta=0.5)
        QTest.keyClick(w, Qt.Key.Key_Right)
        self.assertAlmostEqual(w.engine.position, 23, delta=0.5)
        w.tray_play.trigger()
        self.assertEqual(w.engine.state, "Playing")
        QTest.keyClick(w, Qt.Key.Key_V)
        self.assertEqual(w.engine.state, "Stopped")

    def test_arrow_keys_seek_to_first_audio_frame_in_indexed_flac(self):
        path = self.root / "Indexed.FLAC"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "sine=duration=20",
                "-ac",
                "2",
                str(path),
            ],
            check=True,
        )
        packets = json.loads(
            subprocess.check_output(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-show_entries",
                    "packet=pts,pos,duration",
                    "-of",
                    "json",
                    str(path),
                ]
            )
        )["packets"]
        # Add a seek point near 10 s and legal binary APPLICATION data with
        # a false frame sync. Seeking from byte zero fails in flacparse 1.28.
        # The metadata also spans more than one 64 KiB pull.
        frame = packets[len(packets) // 2]
        point = (
            frame["pts"].to_bytes(8, "big")
            + (int(frame["pos"]) - int(packets[0]["pos"])).to_bytes(8, "big")
            + frame["duration"].to_bytes(2, "big")
        )
        data = path.read_bytes()
        self.assertEqual(data[:8], b"fLaC\x00\x00\x00\x22")
        binary = b"TEST\xff\xf8\xc9\x18\x00\x00" + bytes(65536)
        table = b"\x03\x00\x00\x12" + point
        block = b"\x02" + len(binary).to_bytes(3, "big") + binary
        path.write_bytes(data[:42] + table + block + data[42:])
        original = path.read_bytes()

        w = self.w
        w.queue[:] = [str(path), DEMO]
        w.set_skin(self.classic_skin(), startup=True)
        w.error = Mock()
        w.start(0)
        e = w.engine
        wait_for(lambda: e.position > 0.05 or w.error.called)
        w.error.assert_not_called()
        deck = e.current

        def check_seek(key, target, state):
            QTest.keyClick(w, key)
            wait_for(lambda: not e.seek_pending or w.error.called)
            w.error.assert_not_called()
            self.assertIs(e.current, deck)
            self.assertEqual(e.state, state)
            ok, actual = deck.pipe.query_position(Gst.Format.TIME)
            self.assertTrue(ok)
            self.assertAlmostEqual(actual / Gst.SECOND, target, delta=0.5)

        check_seek(Qt.Key.Key_Right, e.position + 5, "Playing")
        w.toggle()
        check_seek(Qt.Key.Key_Left, e.position - 5, "Paused")
        check_seek(Qt.Key.Key_Left, 0, "Paused")
        check_seek(Qt.Key.Key_Right, 5, "Paused")
        w.toggle()
        wait_for(lambda: e.position > 5.2)
        self.assertEqual(path.read_bytes(), original)

    def test_switch_and_stop_discard_pending_seek(self):
        w = self.w
        w.queue.extend([w.src] * 2)
        w.play()
        w.toggle_time()
        positions = []
        w.engine.seeked.connect(positions.append)

        def drag():
            wait_for(lambda: w.seek.isEnabled() and w.engine.duration > 0)
            point = QPoint(w.seek.width() // 2, 10)
            QTest.mousePress(w.seek, Qt.MouseButton.LeftButton, pos=point)
            self.assertTrue(w.seek.isSliderDown())
            self.assertTrue(w.elapsed.text().startswith("−0:1"))
            self.assertEqual(positions, [])
            return point

        for automatic in (False, True):
            point = drag()
            w.step(1, automatic=automatic)
            wait_for(lambda: w.engine.position > 0.1)
            QTest.mouseRelease(w.seek, Qt.MouseButton.LeftButton, pos=point)
            self.assertEqual(positions, [])
            self.assertLess(w.engine.position, 2)
        point = drag()
        w.engine.stop()
        QTest.mouseRelease(w.seek, Qt.MouseButton.LeftButton, pos=point)
        self.assertEqual(positions, [])
        self.assertEqual(w.elapsed.text(), "0:00")
        self.assertEqual(w.seek.value(), 0)
        self.assertFalse(w.seek.isSliderDown())
        w.play()
        wait_for(lambda: w.engine.position > 0.1)
        w.toggle()
        point = drag()
        QTest.mouseRelease(w.seek, Qt.MouseButton.LeftButton, pos=point)
        self.assertEqual(len(positions), 1)
        self.assertAlmostEqual(positions[0], 18, delta=0.5)
        self.assertEqual(w.engine.state, "Paused")

    def test_gnome_click_setting_is_opt_in_and_only_applied_on_change(self):
        w = self.w
        tray = Mock(spec=Indicator)
        tray.isVisible.return_value = True
        for initial, edited, saved in (
            (False, False, True),
            (False, True, False),
            (False, True, True),
            (True, False, True),
            (True, True, True),
            (None, None, True),
        ):
            tray.configure_click.reset_mock()
            tray.click_preference.return_value = initial

            def edit(dialog, layout, initial=initial, edited=edited, saved=saved):
                box = dialog.findChild(QCheckBox, "gnome_tray_click")
                if initial is None:
                    self.assertIsNone(box)
                else:
                    self.assertEqual(box.isChecked(), initial)
                    self.assertTrue(box.isEnabled())
                    self.assertTrue(box.toolTip())
                    box.setChecked(edited)
                return saved

            with patch.object(w, "tray", tray), patch.object(w, "accept_dialog", side_effect=edit):
                w.preferences()
            if saved and initial != edited:
                tray.configure_click.assert_called_once_with(edited)
            else:
                tray.configure_click.assert_not_called()
        self.assertNotIn("gnome_tray_click", w.s)

    def test_gnome_click_helper_reports_success_and_failure_without_stopping_audio(self):
        w = self.w
        w.play()
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current
        tray = Indicator.__new__(Indicator)
        tray.window = w
        tray.click_job = None
        (self.root / "linxamp.py").write_text(
            "import sys\n"
            "if sys.argv[1:] != ['--enable-tray-click']:\n"
            "    print('Setup failed')\n"
            "    sys.exit(1)\n"
        )
        with (
            patch("tray.ROOT", self.root),
            patch.object(w, "show_notice") as shown,
            patch.object(w, "error") as error,
        ):
            tray.configure_click(True)
            self.assertIsNotNone(tray.click_job)
            tray.configure_click(False)
            wait_for(lambda: tray.click_job is None)
            shown.assert_called_once_with(w.t("Sign out and back in to apply."))
            error.assert_not_called()
            tray.configure_click(False)
            wait_for(lambda: tray.click_job is None)
            error.assert_called_once_with("Setup failed")
        self.assertIs(w.engine.current, deck)
        self.assertEqual(w.engine.state, "Playing")

    def test_short_settings_window_keeps_save_and_the_focused_field_reachable(self):
        w = self.w
        w.s["replaygain"] = "Track"
        area = QRect(0, 0, 660, 450)
        measurements = {}

        def inspect():
            dialog = w.findChild(PlayerDialog, "preferences")
            fields = dialog.form
            buttons = dialog.findChild(QDialogButtonBox)
            measurements["height"] = dialog.height()
            measurements["footer"] = dialog.rect().contains(buttons.geometry())
            measurements["outside"] = not fields.isAncestorOf(buttons)
            measurements["scroll"] = fields.verticalScrollBar().maximum()
            last = fields.findChildren(QCheckBox)[-1]
            fields.reveal_field(None, last)
            pos = last.mapTo(fields.viewport(), QPoint())
            measurements["last"] = fields.viewport().rect().contains(QRect(pos, last.size()))
            mode = fields.findChildren(QComboBox)[-1]
            mode.setCurrentIndex(mode.findData("Off"))
            measurements["collapsed"] = not last.isVisible()
            measurements["new_height"] = dialog.height()
            dialog.reject()

        with patch.object(PlayerDialog, "work_area", return_value=area):
            QTimer.singleShot(100, inspect)
            w.preferences()
        self.assertLess(measurements["height"], area.height())
        self.assertTrue(measurements["footer"])
        self.assertTrue(measurements["outside"])
        self.assertGreater(measurements["scroll"], 0)
        self.assertTrue(measurements["last"])
        self.assertTrue(measurements["collapsed"])
        self.assertLessEqual(measurements["new_height"], measurements["height"])
        self.assertEqual(w.s["replaygain"], "Track")

    def test_settings_spin_buttons_step_both_ways_in_light_and_dark_themes(self):
        from PyQt6.QtWidgets import QSpinBox

        w = self.w
        w.s["replaygain"] = "Track"
        w.s["fade"] = 2
        results = []

        def step():
            dialog = w.findChild(PlayerDialog, "preferences")
            for field in (dialog.findChild(QSpinBox), dialog.findChild(QDoubleSpinBox)):
                dialog.form.ensureWidgetVisible(field)
                x, y = field.width() - 12, field.height() // 4
                initial = field.value()
                QTest.mouseClick(field, Qt.MouseButton.LeftButton, pos=QPoint(x, y))
                results.append(field.value() == initial + field.singleStep())
                QTest.mouseClick(
                    field, Qt.MouseButton.LeftButton, pos=QPoint(x, field.height() - y)
                )
                results.append(field.value() == initial)
            dialog.reject()

        for theme in ("Light", "Dark"):
            w.s["theme"] = theme
            w.apply_theme()
            QTimer.singleShot(100, step)
            w.preferences()
            QTest.qWait(20)
        self.assertEqual(results, [True] * 8)

    def test_settings_only_update_affected_controls(self):
        from PyQt6.QtWidgets import QSpinBox

        w = self.w
        w.play()
        wait_for(lambda: w.engine.position > 0.1)
        scope, table, deck = w.scope, w.table, w.engine.current
        initial = w.s["fade"]

        def change(dialog, layout):
            dialog.findChild(QSpinBox).setValue(initial + 1)
            dialog.findChild(QCheckBox, "closeToTray").setChecked(False)
            return True

        with (
            patch.object(w, "accept_dialog", side_effect=change),
            patch.object(w, "dirty", wraps=w.dirty) as dirty,
            patch.object(w, "configure_decks", wraps=w.configure_decks) as configure,
        ):
            w.preferences()
            self.assertEqual(w.s["fade"], initial + 1)
            self.assertFalse(w.s["tray"])
            self.assertEqual(w.close_btn.accessibleName(), w.t("Quit"))
            dirty.assert_called_once()
            dirty.reset_mock()
            w.preferences()
            dirty.assert_not_called()
            configure.assert_not_called()
            self.assertIs(w.scope, scope)
            self.assertIs(w.table, table)
            self.assertIs(w.engine.current, deck)

    def test_theme_preferences_keep_controls_search_and_compact_icon(self):
        w = self.w
        w.queue.extend([w.src] * 100)
        w.search.setText(w.info()["title"][:3])
        w.focus_list(52)
        w.select_rows([55, 59])
        table, search, glass = w.table, w.search, w.centralWidget()
        selected = w.selected()
        initial = glass.dark

        def change(dialog, layout):
            theme = dialog.findChildren(QComboBox)[1]
            theme.setCurrentIndex(theme.findData("Light" if glass.dark else "Dark"))
            return True

        with patch.object(w, "accept_dialog", side_effect=change):
            w.preferences()
            self.assertIs(w.table, table)
            self.assertIs(w.search, search)
            self.assertEqual(w.selected(), selected)
            self.assertIs(w.centralWidget(), glass)
            self.assertNotEqual(glass.dark, initial)
            self.assertEqual(table.model().accent, QColor(w.c["accent"]))
            w.toggle_compact()
            w.preferences()
            self.assertTrue(w.compact)
            self.assertEqual(w.compact_btn.property("iconSource"), "maximize-2")
            self.assertEqual(glass.dark, initial)
            w.toggle_compact()
            self.assertEqual(w.compact_btn.property("iconSource"), "minimize-2")

    def test_classic_theme_preserves_floating_panels_and_reuses_loaded_skin(self):
        w = self.w
        w.set_skin(self.classic_skin())
        desk = w.desk
        desk.detach("playlist")
        QTest.qWait(70)
        panel = desk.panels["playlist"]
        handle, geometry = panel.windowHandle(), panel.geometry()
        skin = desk.skin
        initial = desk.root.dark

        def change(dialog, layout):
            theme = dialog.findChildren(QComboBox)[1]
            theme.setCurrentIndex(theme.findData("Light" if initial else "Dark"))
            return True

        with (
            patch.object(w, "accept_dialog", side_effect=change),
            patch("linxamp.Skin", side_effect=AssertionError("Reloaded the active skin")),
        ):
            w.preferences()
            self.assertIs(w.desk, desk)
            self.assertIs(panel.windowHandle(), handle)
            self.assertEqual(panel.geometry(), geometry)
            self.assertNotEqual(desk.root.dark, initial)
            w.s["lang"] = "ro"
            w.build()
            self.assertIs(w.desk.skin, skin)
            self.assertTrue(w.desk.panels["playlist"].isWindow())
            self.assertEqual(w.search.accessibleName(), w.t("Search"))
            w.set_skin("")
            self.assertNotEqual(w.centralWidget().dark, initial)
            self.assertEqual(w.table.model().accent, QColor(w.c["accent"]))

    def test_background_cache_tracks_window_geometry_and_visibility(self):
        w = self.w
        glass = w.centralWidget()
        w.scope.cancel()
        w.resize(675, 600)
        QTest.qWait(170)
        w.grab()
        bg = glass.background
        self.assertIsNotNone(bg)
        self.assertEqual(bg.size(), glass.size() * glass.devicePixelRatioF())
        w.grab()
        self.assertIs(glass.background, bg)
        w.resize(712, 612)
        QTest.qWait(170)
        w.grab()
        self.assertIsNot(glass.background, bg)
        self.assertEqual(glass.background.size(), glass.size() * glass.devicePixelRatioF())
        w.hide()
        self.assertIsNone(glass.background)

    def test_visualizer_never_shows_a_separate_window(self):
        from PyQt6.QtCore import QEvent, QObject

        from widgets import Scope

        shown = []

        class Shows(QObject):
            def eventFilter(self, obj, event):
                if event.type() == QEvent.Type.Show and isinstance(obj, Scope):
                    shown.append(obj.window())
                return False

        w = self.w
        scope = w.scope
        observer = Shows()
        self.app.installEventFilter(observer)
        try:
            for language in ("ro", "en"):
                w.build()
                self.assertIs(w.scope, scope)
                w.toggle_compact()
                w.s["lang"] = language
                w.build()
                QTest.qWait(30)
                self.assertTrue(scope.isHidden())
                w.toggle_compact()
                wait_for(scope.isVisible)
                self.assertIs(w.scope, scope)
        finally:
            self.app.removeEventFilter(observer)
        self.assertTrue(w.scope.isVisible())
        self.assertGreaterEqual(len(shown), 2)
        self.assertTrue(all(window is w for window in shown))

    def test_theme_keeps_media_widgets_and_playing_deck(self):
        w = self.w
        art, scope = w.art, w.scope
        wait_for(lambda: bool(scope.envelope))
        preview = scope.envelope
        with patch.object(art, "load") as reload_art:
            w.s["theme"] = "Dark"
            w.build()
            QTest.qWait(50)
            self.assertIs(w.scope.envelope, preview)
            self.assertIs(w.art, art)
            self.assertTrue(art.isVisible())
            self.assertIs(art.window(), w)
            w.play()
            wait_for(lambda: w.engine.position > 0.1)
            deck = w.engine.current
            position = w.engine.position
            reload_art.reset_mock()
            w.s.update(theme="Light", lang="ro")
            w.build()
            wait_for(lambda: w.engine.position > position)
            self.assertIs(w.scope, scope)
            self.assertIs(w.engine.current, deck)
            self.assertTrue(art.isVisible())
            self.assertIs(scope.window(), w)
            self.assertEqual(w.engine.state, "Playing")
            reload_art.assert_not_called()
            before = w.s["waveform"]
            scope.clicked.emit()
            self.assertNotEqual(w.s["waveform"], before)

    def test_language_and_theme(self):
        w = self.w
        w.resize(1150, 720)
        for code in LANGS:
            w.s.update(lang=code, theme="Light" if code == "ro" else "Dark")
            w.build()
            QTest.qWait(15)
            self.assertEqual(w.isRightToLeft(), code == "ar")
            for widget, key in (
                (w.volume, "Volume"),
                (w.seek, "Jump to time"),
                (w.search, "Search"),
                (w.table, w.view),
            ):
                self.assertEqual(widget.accessibleName(), w.t(key))
            self.assertEqual(w.tabs["Library"].text().strip(), w.t("Library"))
            self.assertLess(w.grab().toImage().pixelColor(10, 25).alpha(), 255)
        w.s.update(lang="ro")
        w.save()
        self.assertIn('"ro"', w.config.read_text())

    def test_language_change_keeps_panels_queue_and_open_tools_in_place(self):
        w = self.w
        w.queue.extend([w.src] * 100)
        w.refresh()
        w.play()
        wait_for(lambda: w.engine.position > 0.1)
        w.set_skin(self.classic_skin())
        w.desk.detach("playlist")
        panel = w.desk.panels["playlist"]
        # A detached Wayland surface can receive its initial geometry later.
        wait_for(lambda: panel.windowHandle() and panel.windowHandle().isExposed())
        handle, geometry = panel.windowHandle(), panel.geometry()
        w.eq_dialog()
        eq = w.equalizer
        w.jump()
        jump = w.jump_dialog
        jump.query.setText("#79")
        wait_for(lambda: jump.model.indices == [78])
        table, model, deck = w.table, w.table.model(), w.engine.current
        w.select_rows([2, 6, 8])

        def language(dialog, layout):
            selector = dialog.findChildren(QComboBox)[0]
            selector.setCurrentIndex(selector.findData("ro"))
            return True

        with patch.object(w, "accept_dialog", side_effect=language):
            w.preferences()
        QTest.qWait(60)
        self.assertIs(w.table, table)
        self.assertIs(w.table.model(), model)
        self.assertEqual(model.headers[1], w.t("Title"))
        self.assertEqual(w.selected(), [2, 6, 8])
        self.assertIs(w.engine.current, deck)
        self.assertIs(w.desk.panels["playlist"], panel)
        self.assertIs(panel.windowHandle(), handle)
        self.assertEqual(panel.geometry(), geometry)
        self.assertEqual(panel.windowTitle(), "LinxAmp · " + w.t("Queue"))
        self.assertIs(w.equalizer, eq)
        self.assertEqual(eq.windowTitle(), w.t("Equalizer"))
        self.assertEqual(eq.balance.accessibleName(), w.t("Balance"))
        self.assertIs(w.jump_dialog, jump)
        self.assertEqual(jump.windowTitle(), w.t("Jump to track"))
        self.assertEqual(jump.query.accessibleName(), w.t("Search"))
        self.assertEqual(jump.query.text(), "#79")
        self.assertEqual(jump.model.indices, [78])
        self.assertEqual(jump.play.text(), w.t("Play"))
        self.assertEqual(w.tray_commands["Quit"].text(), w.t("Quit"))
        self.assertEqual(w.eq_btn.toolTip(), w.t("Equalizer"))
        self.assertEqual(w.play_btn.accessibleName(), w.t("Pause"))
        jump.reject()

    def test_browsing_survives_compact_theme_and_language_changes(self):
        w = self.w
        w.queue.extend([w.src] * 100)
        w.play()
        wait_for(lambda: w.engine.position > 0.1)
        current = w.engine.current
        query = w.info()["title"][:3]
        w.search.setText(query)
        w.search.setCursorPosition(2)
        w.focus_list(52)
        w.select_rows([55, 59])
        w.table.verticalScrollBar().setValue(50)
        w.sorted_by = (2, False)

        def verify():
            QTest.qWait(60)
            self.assertEqual(w.search.text(), query)
            self.assertEqual(w.search.cursorPosition(), 2)
            self.assertEqual(w.selected(), [52, 55, 59])
            self.assertEqual(w.table.currentIndex().row(), 52)
            self.assertEqual(w.table.verticalScrollBar().value(), 50)
            self.assertEqual(w.sorted_by, (2, False))
            self.assertIs(w.engine.current, current)

        size = w.size()
        w.toggle_compact()
        for key in ("Alt+Up", "Ctrl+Alt+Home", "Ctrl+I", "Del", "Q"):
            w.keys[key][1]()
        QTest.keyClick(w, Qt.Key.Key_Escape)
        w.toggle_compact()
        verify()
        self.assertEqual(w.size(), size)
        for code in ("ro", "ar", "en"):
            w.s.update(lang=code, theme="Light" if code == "ro" else "Dark")
            w.build()
            verify()
        w.showMaximized()
        QTest.qWait(50)
        w.toggle_compact()
        self.assertFalse(w.isMaximized())
        w.toggle_compact()
        self.assertTrue(w.isMaximized())

    def test_language_change_keeps_scroll_away_from_current_row(self):
        w = self.w
        w.queue.extend([w.src] * 100)
        w.refresh()
        w.focus_list(2)
        w.table.verticalScrollBar().setValue(50)
        w.s["lang"] = "ro"
        w.build()
        wait_for(w.table.isVisible)
        self.assertEqual(w.table.currentIndex().row(), 2)
        self.assertEqual(w.table.verticalScrollBar().value(), 50)
        self.assertTrue(w.table.hasAutoScroll())
        w.focus_list(0)
        self.assertEqual(w.table.verticalScrollBar().value(), 0)

    def test_named_playlist_storage_and_queue_independence(self):
        w = self.w
        copy = self.root / "Muzică.mp3"
        copy.write_bytes(Path(DEMO).read_bytes())
        src = str(copy)
        self.assertTrue(w.name_playlist("  Cafea & Ceai  ", [DEMO, src, DEMO]))
        self.assertEqual(w.s["playlist"], "Cafea & Ceai")
        self.assertFalse(w.name_playlist("CAFEA & CEAI"))
        self.assertFalse(w.name_playlist("   "))
        self.assertEqual(w.queue, [DEMO])
        w.activate(1)
        self.assertEqual(w.queue, [DEMO, src, DEMO])
        self.assertEqual(w.index, 1)
        wait_for(lambda: w.engine.position > 0.1)
        w.move_tracks([1], -1)
        self.assertEqual(w.collection(), [src, DEMO, DEMO])
        w.remove([0])
        self.assertEqual(w.queue, [DEMO, src, DEMO])
        self.assertEqual(w.src, src)
        self.assertTrue(w.name_playlist("Seară", rename=True))
        self.assertEqual(w.collection(), [DEMO, DEMO])
        self.assertTrue(w.name_playlist("夜", [src]))
        w.select_playlist("Seară")
        self.assertEqual(w.engine.state, "Playing")
        w = self.reopen()
        self.assertEqual(w.s["playlist"], "Seară")
        self.assertEqual(w.queue, [DEMO, src, DEMO])
        self.assertEqual(w.src, src)
        w.switch("Playlists")
        self.assertEqual(w.playlist_combo.currentText(), "Seară")
        w.delete_playlist("Seară")
        self.assertEqual(w.collection(), [src])
        w.delete_playlist("夜")
        self.assertEqual(w.collection(), [])
        self.assertTrue(copy.is_file())
        self.assertEqual(w.queue, [DEMO, src, DEMO])

    def test_playlist_import_follows_rename_and_ignores_deleted_target(self):
        w = self.w
        w.name_playlist("One")
        w.add([DEMO] * 300, playlist="One")
        w.name_playlist("Two", rename=True)
        w.add([DEMO], replace=True)
        wait_for(lambda: not w.workers)
        self.assertEqual(len(w.s["playlists"]["Two"]), 300)
        self.assertEqual(w.queue, [DEMO])
        w.add([DEMO], playlist="Two")
        w.delete_playlist("Two")
        w.name_playlist("Two")
        wait_for(lambda: not w.workers)
        self.assertEqual(w.collection(), [])
        self.assertEqual(w.queue, [DEMO])

    def test_playlist_menus_and_compact_tabs(self):
        from PyQt6.QtWidgets import QMenu

        w = self.w
        with patch("linxamp.QInputDialog.getText", return_value=("Rock & Roll", True)):
            QTest.keyClick(w, Qt.Key.Key_N, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(w.view, "Playlists")
        self.assertEqual(w.collection(), [])
        m = QMenu(w)
        w.add_to_playlist_menu(m, [DEMO, DEMO])
        submenu = m.actions()[0].menu()
        self.assertEqual(submenu.actions()[-1].text(), "Rock && Roll")
        submenu.actions()[-1].trigger()
        self.assertEqual(w.collection(), [DEMO, DEMO])
        w.resize(595, 620)
        QTest.qWait(40)
        self.assertLessEqual(w.width(), 620)
        for key, btn in w.tabs.items():
            self.assertEqual(btn.accessibleName(), w.t(key))
            self.assertTrue(btn.isVisible())
        self.assertEqual(w.tabs["Playlists"].text(), "")
        w.resize(1060, 620)
        QTest.qWait(40)
        self.assertEqual(w.tabs["Playlists"].text().strip(), "Playlists")

    def test_relocate_missing_song_without_modifying_playlist(self):
        path = self.root / "old.m3u"
        path.write_text("missing.mp3\nmissing.mp3\n")
        original = path.read_bytes()
        new = self.root / "actual.mp3"
        new.write_bytes(Path(DEMO).read_bytes())
        old = str(self.root / "missing.mp3")
        w = self.w
        w.add([str(path)], replace=True)
        wait_for(lambda: not w.workers)
        self.assertTrue(w.info().get("missing"))
        w.name_playlist("Saved", w.queue)
        w.favorite(old)
        with patch("linxamp.QFileDialog.getOpenFileName", return_value=(str(new), "")):
            w.locate_file(old)
        self.assertEqual(w.queue, [str(new)] * 2)
        self.assertEqual(w.collection(), w.queue)
        self.assertNotIn(old, w.s["library"])
        self.assertEqual(w.s["favorites"], [str(new)])
        self.assertEqual(w.info()["title"], "Midnight Circuit")
        self.assertEqual(path.read_bytes(), original)
        self.assertTrue(new.is_file())
        self.assertFalse(Path(old).exists())
        self.assertEqual(w.engine.state, "Stopped")

    def test_background_export_uses_selected_snapshot(self):
        from threading import Event

        w = self.w
        path = self.root / "Listă.xspf"
        w.queue.append(DEMO)
        started = Event()
        release = Event()

        def delayed(*args, **kwargs):
            started.set()
            release.wait(5)
            export_list(*args, **kwargs)

        with (
            patch("linxamp.QFileDialog.getSaveFileName", return_value=(str(path), "")) as dialog,
            patch("playlists.export_list", side_effect=delayed),
        ):
            try:
                w.export()
                wait_for(started.is_set)
                w.play()
                wait_for(lambda: w.engine.position > 0.1)
                w.export()
                dialog.assert_called_once()
                w.queue.pop()
                w.lookup[DEMO] = {**w.info(), "title": "Changed during export"}
                self.assertFalse(path.exists())
            finally:
                release.set()
            wait_for(lambda: w.export_job is None)
        self.assertIn("Midnight Circuit", path.read_text())
        self.assertNotIn("Changed during export", path.read_text())
        self.assertEqual(list(read_playlist(path)), [DEMO, DEMO])
        self.assertEqual(w.engine.state, "Playing")

    def test_imported_station_name_is_searchable_and_saved_while_referenced(self):
        w = self.w
        url = "https://radio.example/live"
        path = self.root / "radio.m3u8"
        path.write_text(f"#EXTM3U\n#EXTINF:-1,Știri locale\n{url}\n")
        w.add([str(path)], replace=True)
        wait_for(lambda: not w.workers)
        self.assertEqual(w.info()["title"], "Știri locale")
        w.search.setText("știri")
        self.assertEqual(list(w.visible), [0])
        w.save()
        self.assertEqual(StateStore(w.config).load()["station_names"], {url: "Știri locale"})
        w.lookup.pop(url)
        self.assertEqual(w.info()["title"], "Știri locale")
        w.remove([0])
        w.s["library"].remove(url)
        w.save()
        self.assertNotIn(url, w.config.read_text())

    def test_saved_stations_render_search_and_export_without_metadata_scan(self):
        urls = ["https://example.org/a", "https://example.org/b"]
        names = {urls[0]: "[RO] Știri locale", urls[1]: "[US] Jazz"}
        self.w.s["station_names"].update(names)
        self.w.name_playlist("Radio", urls)
        w = self.reopen()
        self.assertFalse(set(urls) & w.pending_tags)
        w.select_playlist("Radio")
        model = w.table.model()
        self.assertEqual(model.index(0, 1).data(), names[urls[0]])
        w.search.setText("șTIRI")
        self.assertEqual(w.visible, [0])
        w.search.setText("[US]")
        self.assertEqual(w.visible, [1])
        self.assertEqual(model.index(0, 1).data(), names[urls[1]])
        path = self.root / "station.m3u8"
        with patch("linxamp.QFileDialog.getSaveFileName", return_value=(str(path), "")):
            w.export()
            wait_for(lambda: w.export_job is None)
        titles = {}
        self.assertEqual(list(read_playlist(path, station_names=titles)), urls)
        self.assertEqual(titles, names)
        self.assertFalse(set(urls) & w.lookup.keys())
        self.assertEqual(w.queue, [DEMO])

    def test_import_playlist_into_running_player_without_disturbing_queue(self):
        w = self.w
        w.s["playlists"]["Radio"] = [DEMO, DEMO]
        w.s["playlist"] = "Radio"
        w.play()
        wait_for(lambda: w.engine.position > 0.1)
        serial, queue, library = w.serial, w.queue.copy(), w.s["library"].copy()
        path = self.root / "RADIO.m3u8"
        url = "https://example.org/live"
        self.assertEqual(w.info(url)["title"], "example.org")
        path.write_text(f"#EXTM3U\n#EXTINF:-1,Radio Moldova\n{url}\n{url}\n")
        for _ in range(2):
            stage_playlists([path])
            w.import_playlists()
        self.assertEqual(w.s["playlist"], "Radio")
        self.assertEqual(w.s["playlists"], {"Radio": [DEMO, DEMO], "RADIO (2)": [url, url]})
        self.assertEqual(w.s["station_names"], {url: "Radio Moldova"})
        self.assertEqual(w.info(url)["title"], "Radio Moldova")
        self.assertEqual(w.view, "Queue")
        self.assertEqual((w.serial, w.queue, w.s["library"]), (serial, queue, library))
        self.assertEqual(w.engine.state, "Playing")
        w.save()
        self.assertFalse(list(w.config.parent.glob("import-*.json")))
        self.assertEqual(StateStore(w.config).load()["playlists"], w.s["playlists"])

    def test_reimport_keeps_country_index_only_while_tags_are_unchanged(self):
        w = self.w
        path = self.root / "Posturi.m3u8"
        src = "https://example.org/a"

        def reimport(title):
            path.write_text(f"#EXTINF:-1,{title}\n{src}\n{src}\n")
            w.import_playlists([stage_playlists([path])])

        reimport("[RO] Vechi")
        w.select_playlist("Posturi")
        ro = w.lookup.countries
        self.assertEqual(ro, {"RO": [0, 1]})
        reimport("[RO] Știri")
        self.assertIs(w.lookup.countries, ro)
        self.assertEqual(w.table.model().index(1, 1).data(), "[RO] Știri")
        reimport("[RO]prefix")
        self.assertFalse(w.lookup.countries)
        reimport("[US]")
        self.assertEqual(w.lookup.countries, {"US": [0, 1]})

    def test_radio_search_and_playlist_buttons_use_visible_stations(self):
        w = self.w
        urls = [f"https://radio.example/{i}" for i in range(4)]
        labels = [
            "[RO] Europa FM · România · Europa",
            "[RO] Muzică FM · România · Europa",
            "[US] Radio 1 · Smooth Jazz",
            "[US] Radio 2 · Jazz",
        ]
        w.s["station_names"].update(zip(urls, labels))
        w.name_playlist("RADIO", urls)
        self.assertTrue(all(w.table.isColumnHidden(i) for i in (2, 3, 4)))
        self.assertIn("Radio stations", w.totals)
        w.search.setText("europa fm")
        self.assertEqual(w.visible, [0])
        w.search.setText("romanIa")
        self.assertEqual(w.visible, [0, 1])
        w.search.setText("[ro] muzica")
        self.assertEqual(w.visible, [1])
        w.list_actions[2].click()
        self.assertEqual(w.queue, [DEMO, urls[1]])
        w.search.setText("[ro] Jazz")
        self.assertTrue(all(not w.list_actions[i].isEnabled() for i in (1, 2)))
        w.search.setText("[us] jazz")
        self.assertEqual(w.visible, [2, 3])
        with patch.object(w.engine, "start"):
            w.list_actions[1].click()
            self.assertEqual(w.src, urls[2])
            self.assertEqual(w.queue, urls[2:])
            w.activate(3)
            self.assertEqual(w.index, 1)
            self.assertEqual(w.src, urls[3])
        self.assertEqual(w.collection(), urls)
        w.switch("Library")
        self.assertTrue(all(not w.table.isColumnHidden(i) for i in (2, 3, 4)))

    def filtered_stations(self):
        w = self.w
        urls = [f"https://radio.example/{i}" for i in range(5)]
        titles = ["[US] News One", "[RO] Z", "[GB] News Two", "[RO] A", "[RO] B"]
        w.s["station_names"].update(zip(urls, titles))
        w.name_playlist("Stations", [*urls, urls[2]])
        w.search.setText("[RO]")
        self.assertEqual(w.visible, [1, 3, 4])
        return urls

    def test_country_sort_move_and_drop_leave_hidden_rows_in_place(self):
        w = self.w
        a, b, c, d, e = self.filtered_stations()
        country_options = w.country_options
        w.select_rows([1])
        w.sort(1)
        self.assertEqual(w.collection(), [a, d, c, e, b, c])
        self.assertEqual(w.selected(), [4])
        w.move_tracks([3, 4], -1)
        self.assertEqual(w.collection(), [a, e, c, b, d, c])
        self.assertEqual(w.selected(), [1, 3])
        w.drop_rows(3)
        self.assertEqual(w.collection(), [a, d, c, e, b, c])
        self.assertEqual(w.selected(), [3, 4])
        w.place([4], 0)
        self.assertEqual(w.collection(), [a, b, c, d, e, c])
        self.assertEqual(w.selected(), [1])
        self.assertEqual(w.queue, [DEMO])
        self.assertIs(w.country_options, country_options)
        w.search.setText("news")
        self.assertEqual(w.visible, [0, 2, 5])
        w.arrange()
        self.assertEqual(w.collection(), [c, b, c, d, e, a])
        w.search.setText("[US]")
        self.assertEqual(w.visible, [5])

    def test_filtered_queue_edits_follow_duplicate_occurrences_and_shuffle_requests(self):
        w = self.w
        a, b, c, d, e = self.filtered_stations()
        w.queue[:] = [a, b, c, d, b, e]
        w.index = 4
        w.switch("Queue")
        w.option("shuffle", True)
        w.shuffle_order.prioritize([1, 5])
        w.search.setText("[RO]")
        w.select_rows([4])
        w.move_tracks([4], 1)
        self.assertEqual(w.queue, [a, b, c, d, e, b])
        self.assertEqual(w.index, 5)
        self.assertEqual(w.selected(), [5])
        w.sort(1)
        self.assertEqual(w.queue, [a, d, c, e, b, b])
        self.assertEqual(w.index, 5)
        self.assertEqual(w.shuffle_order.next(5, 6, False), 4)
        self.assertEqual(w.shuffle_order.next(4, 6, False), 3)
        w.search.setText("[US]")
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            w.clear_list()
        self.assertEqual(w.queue, [d, c, e, b, b])
        self.assertEqual(w.index, 4)
        self.assertEqual(w.src, b)

    def test_save_results_as_playlist_preserves_duplicates_and_queue(self):
        w = self.w
        a, b, c, d, e = self.filtered_stations()
        original = w.collection()
        w.append_playlist("Stations", [b])
        with patch("linxamp.QInputDialog.getText", return_value=("România", True)):
            w.save_results()
        self.assertEqual(w.s["playlist"], "România")
        self.assertEqual(w.collection(), [b, d, e, b])
        self.assertEqual(original, [a, b, c, d, e, c, b])
        self.assertEqual(w.queue, [DEMO])
        w.save()
        self.assertEqual(StateStore(w.config).load()["playlists"]["România"], [b, d, e, b])

    def test_filtered_clear_respects_confirmation_and_list_changes(self):
        w = self.w
        a, b, c, d, e = self.filtered_stations()
        yes = QMessageBox.StandardButton.Yes
        with patch.object(QMessageBox, "question", return_value=yes) as confirm:
            w.search.setText("[FR]")
            w.clear_list()
            confirm.assert_not_called()
            w.search.setText("[RO]")
            confirm.return_value = QMessageBox.StandardButton.No
            w.clear_list()
            self.assertEqual(w.collection(), [a, b, c, d, e, c])
            self.assertIn("3", confirm.call_args.args[2])
            self.assertEqual(confirm.call_args.args[-1], QMessageBox.StandardButton.No)
            confirm.side_effect = lambda *args: w.collection().insert(0, c) or yes
            w.clear_list()
            self.assertEqual(w.collection(), [c, a, b, c, d, e, c])
            w.refresh()
            confirm.side_effect = None
            confirm.return_value = yes
            w.clear_list()
            self.assertEqual(w.collection(), [c, a, c, c])
            self.assertFalse(w.visible)
            self.assertEqual(w.queue, [DEMO])

    def test_country_picker_preserves_phrase_and_filters_queue_actions(self):
        w = self.w
        urls = [f"https://radio.example/{i}" for i in range(3)]
        titles = ["[RO] Jazz Iași", "[US] Jazz Live", "[US] Dance · [RO]"]
        w.s["station_names"].update(zip(urls, titles))
        w.name_playlist("Stations", [*urls, urls[0]])
        self.assertTrue(w.country_combo.isVisible())
        self.assertEqual(w.country_combo.count(), 3)
        w.search.setText("jazz")
        w.country_combo.activated.emit(w.country_combo.findData("RO"))
        self.assertEqual(w.search.text(), "[RO] jazz")
        self.assertEqual(w.visible, [0, 3])
        w.list_actions[2].click()
        self.assertEqual(w.queue, [DEMO, urls[0], urls[0]])
        w.s["lang"] = "ro"
        w.build()
        self.assertEqual(w.country_combo.currentData(), "RO")
        self.assertEqual(w.country_combo.itemText(0), "Toate țările")
        self.assertIn("2", w.country_combo.currentText())
        w.country_combo.activated.emit(w.country_combo.findData("US"))
        self.assertEqual(w.visible, [1])
        with patch.object(w.engine, "start"):
            w.list_actions[1].click()
        self.assertEqual(w.queue, [urls[1]])
        w.country_combo.activated.emit(0)
        self.assertEqual(w.search.text(), "jazz")
        self.assertEqual(w.visible, [0, 1, 3])
        w.search.setText("[ro]")
        self.assertEqual(w.visible, [0, 3])
        self.assertEqual(w.country_combo.currentData(), "RO")
        rows = w.collection()
        rows[0], rows[1] = rows[1], rows[0]
        w.refresh()
        self.assertEqual(w.visible, [1, 3])
        w.remove([1])
        self.assertEqual(w.visible, [2])
        w.s["station_names"][urls[0]] = "[GB] New station"
        w.lookup.station_changed(urls[0])
        w.refresh()
        self.assertFalse(w.visible)
        self.assertEqual(w.country_combo.placeholderText(), "[RO]")
        self.assertGreater(w.country_combo.findData("GB"), 0)
        w.name_playlist("Local", [DEMO])
        self.assertFalse(w.country_combo.isVisible())
        self.assertFalse(w.search.text())
        self.assertEqual(list(w.visible), [0])

    def test_open_radio_in_mixed_library_keeps_lazy_rows_and_full_width_results(self):
        w = self.w
        urls = [f"https://radio.example/{i}" for i in range(1600)]
        path = self.root / "Stations.m3u8"
        path.write_text(
            "".join(f"#EXTINF:-1,[RO] Stația {i}\n{url}\n" for i, url in enumerate(urls))
        )
        w.add([str(path)])
        wait_for(lambda: not w.workers)
        self.assertEqual(w.queue, [DEMO, *urls])
        self.assertNotIn(urls[-1], w.lookup)
        w.switch("Library")
        wait_for(lambda: not w.search_timer.isActive())
        self.assertIn(urls[-1], w.lookup.search)
        w.search.setText("[ro] statia 1599")
        self.assertEqual(w.visible, [len(urls)])
        self.assertEqual(w.table.model().index(0, 1).data(), "[RO] Stația 1599")
        self.assertTrue(w.table.isColumnHidden(2))
        w.search.clear()
        self.assertFalse(w.table.isColumnHidden(2))
        self.assertNotIn(urls[-1], w.lookup)

    def test_radio_filter_and_empty_columns_follow_edits_to_a_large_catalog(self):
        w = self.w
        urls = [f"https://radio.example/{i}" for i in range(1600)]
        w.lookup.stations.update({src: f"Stația {i:04d}" for i, src in enumerate(urls)})
        w.s["columns"] = ["number", "title", "country", "fmt", "bitrate", "length"]
        w.name_playlist("Stations", urls)
        wait_for(lambda: not w.search_timer.isActive())
        rows = w.collection()

        def shown(field):
            return not w.table.isColumnHidden(FIELDS.index(field))

        self.assertTrue(shown("fmt"))
        self.assertFalse(shown("country"))
        self.assertFalse(shown("bitrate"))
        w.search.setText("STATIA 159")
        self.assertEqual(w.visible, list(range(1590, 1600)))
        rows.reverse()
        w.search.setText("Stația 1599")
        self.assertEqual(w.visible, [0])
        rows[1] = rows[0]
        w.refresh()
        self.assertEqual(w.visible, [0, 1])
        w.lookup.stations[rows[0]] = "[RO] Știri · AAC+ 96 kbps"
        w.lookup.station_changed(rows[0])
        w.refresh()
        self.assertFalse(w.visible)
        w.search.setText("stiri")
        self.assertEqual(w.visible, [0, 1])
        self.assertTrue(shown("country"))
        self.assertTrue(shown("bitrate"))
        w.search.setText("statia")
        self.assertFalse(shown("bitrate"))
        w.search.clear()
        self.assertTrue(shown("bitrate"))
        self.assertFalse(shown("length"))
        rows[-1] = DEMO
        w.refresh()
        self.assertTrue(shown("length"))
        self.assertIn("0:36", w.count.full)
        self.assertNotIn(urls[-1], w.lookup.data)

    def test_station_search_restarts_on_equal_size_queue_replacement(self):
        w = self.w
        old, new = (
            [f"https://example.test/{group}/{i}" for i in range(1500)] for group in ("a", "b")
        )
        w.lookup.stations.update({src: f"Station {i}" for i, src in enumerate(old + new)})
        w.queue[:] = old
        w.refresh()
        wait_for(lambda: not w.search_timer.isActive())
        self.assertIn(old[-1], w.lookup.search)
        self.assertNotIn(new[-1], w.lookup.search)
        w.s["playlists"]["New"] = new
        w.s["playlist"] = "New"
        with patch.object(w.engine, "start"):
            w.play_playlist()
        wait_for(lambda: not w.search_timer.isActive())
        self.assertIn(new[-1], w.lookup.search)
        self.assertEqual(w.queue, new)

    def test_station_search_preparation_keeps_untouched_lists_lazy(self):
        w = self.w
        urls = [f"https://radio.example/{i}" for i in range(2000)]
        w.s["station_names"].update({src: f"Station {i}" for i, src in enumerate(urls)})
        w.name_playlist("RADIO", urls)
        self.assertTrue(w.search_timer.isActive())
        w.switch("Queue")
        self.assertFalse(w.search_timer.isActive())
        self.assertNotIn(urls[-1], w.lookup.search)
        w.select_playlist("RADIO")
        wait_for(lambda: not w.search_timer.isActive())
        self.assertIn(urls[-1], w.lookup.search)
        w.search.setText("station 1999")
        self.assertEqual(w.visible, [1999])
        w.sort(1)
        self.assertFalse(set(urls) & w.lookup.keys())

    def test_cold_station_filter_stays_responsive_and_applies_only_the_latest_key(self):
        w = self.w
        w.search.setFocus()
        wait_for(w.search.hasFocus)
        with patch.object(w, "play_selection") as play:
            for action in ("enter", "background", "edit", "escape", "down", "up", "switch"):
                with self.subTest(action=action):
                    urls = [f"https://radio.example/{action}/{i}" for i in range(5000)]
                    w.lookup.stations.update(
                        {url: f"[RO] Stația {i:04d} · Muzică" for i, url in enumerate(urls)}
                    )
                    w.prepare_search(None)
                    w.queue[:] = urls
                    w.switch("Queue")
                    w.search.setFocus()
                    w.search.setText("[RO]")
                    self.assertEqual(len(w.visible), len(urls))
                    w.search.setText("statia 499")
                    self.assertTrue(w.waiting_search)
                    self.assertFalse(w.visible)
                    self.assertNotIn(urls[-1], w.lookup.search)
                    with patch("player.monotonic", side_effect=[0, 1]):
                        w.prepare_search_batch()
                    self.assertIn(urls[127], w.lookup.search)
                    self.assertNotIn(urls[128], w.lookup.search)
                    QTest.keyClick(w.search, Qt.Key.Key_Return)
                    play.assert_not_called()
                    if action == "background":
                        w.refresh_background()
                    elif action == "edit":
                        w.search.setText("Stația 0005")
                    elif action == "escape":
                        QTest.keyClick(w.search, Qt.Key.Key_Escape)
                    elif action == "switch":
                        w.switch("Library")
                    elif action in ("down", "up"):
                        QTest.keyClick(
                            w.search, Qt.Key.Key_Down if action == "down" else Qt.Key.Key_Up
                        )
                    wait_for(lambda: not w.search_timer.isActive())
                    self.assertFalse(w.waiting_search)
                    if action in ("enter", "background"):
                        play.assert_called_once_with(4990)
                        play.reset_mock()
                    elif action == "edit":
                        self.assertEqual(w.visible, [5])
                    elif action == "escape":
                        self.assertEqual(len(w.visible), len(urls))
                    elif action in ("down", "up"):
                        self.assertEqual(w.selected(), [4990 if action == "down" else 4999])
                    play.assert_not_called()

    def test_remote_import_keeps_controls_live_and_coalesces_late_requests(self):
        from threading import Event

        from state import staged_files

        w = self.w
        entered, release = Event(), Event()
        replies = []
        first = self.root / "One.m3u8"
        second = self.root / "Two.m3u8"
        first.write_text(f"{DEMO}\n")
        second.write_text(f"{DEMO}\n{DEMO}\n")
        stage_playlists([first])

        def delayed(parent, pending):
            batch = list(staged_files(parent, pending))
            entered.set()
            release.wait(5)
            return batch

        with patch("state.staged_files", side_effect=delayed) as scan:
            try:
                w.request_imports(lambda: replies.append(list(w.s["playlists"])))
                wait_for(entered.is_set)
                w.play()
                wait_for(lambda: w.engine.position > 0.1)
                w.toggle()
                self.assertEqual(w.engine.state, "Paused")
                stage_playlists([second])
                for _ in range(3):
                    w.request_imports(lambda: replies.append(list(w.s["playlists"])))
                self.assertFalse(replies)
                self.assertFalse(w.s["playlists"])
            finally:
                release.set()
            wait_for(lambda: len(replies) == 4)
            self.assertEqual(scan.call_count, 2)
        self.assertEqual(replies, [["One"]] + [["One", "Two"]] * 3)
        self.assertEqual(w.queue, [DEMO])
        self.assertEqual(w.engine.state, "Paused")
        w.save()
        self.assertFalse(list(w.config.parent.glob("import-*.json")))
        self.assertEqual(
            StateStore(w.config).load()["playlists"], {"One": [DEMO], "Two": [DEMO, DEMO]}
        )

    def test_remote_import_survives_exit_before_worker_notification(self):
        path = self.root / "Ready.m3u8"
        path.write_text(f"{DEMO}\n")
        staged, _ = stage_playlists([path])
        self.w.request_imports(lambda: None)
        restarted = self.reopen()
        self.assertEqual(restarted.s["playlists"], {"Ready": [DEMO]})
        restarted.save()
        self.assertFalse(staged.exists())

    def test_gui_playlist_import_never_replaces_playback_or_current_browsing(self):
        from threading import Event

        w = self.w
        url = "https://example.org/station"
        station = self.root / "Radio.m3u8"
        station.write_text(f"#EXTM3U\n#EXTINF:-1,Radio Cluj\n{url}\n")
        local = self.root / "Muzică.m3u"
        local.write_text(f"{DEMO}\n{DEMO}\n")
        entered, release = Event(), Event()

        def delayed(paths):
            entered.set()
            release.wait(5)
            return stage_playlists(paths)

        with (
            patch(
                "linxamp.QFileDialog.getOpenFileNames",
                return_value=([str(station), str(local)], ""),
            ) as dialog,
            patch("state.stage_playlists", side_effect=delayed),
        ):
            try:
                w.choose_playlists()
                wait_for(entered.is_set)
                w.choose_playlists()
                dialog.assert_called_once()
                w.play()
                wait_for(lambda: w.engine.position > 0.1)
                w.switch("Library")
                w.search.setText("circuit")
            finally:
                release.set()
            wait_for(lambda: w.import_job is None)
        self.assertEqual(w.s["playlists"], {"Radio": [url], "Muzică": [DEMO, DEMO]})
        self.assertEqual((w.view, w.search.text()), ("Library", "circuit"))
        self.assertEqual(w.queue, [DEMO])
        self.assertEqual(w.s["library"], [DEMO])
        self.assertEqual(w.engine.state, "Playing")
        w.save()
        self.assertFalse(list(w.config.parent.glob("import-*.json")))
        self.assertEqual(StateStore(w.config).load()["playlists"], w.s["playlists"])

    def test_reimport_station_refreshes_cached_and_lazy_titles(self):
        w = self.w
        path = self.root / "Posturi.pls"
        urls = ["https://example.org/a", "https://example.org/b"]
        for title in ("Vechi", "Știri"):
            path.write_text(
                f"[playlist]\nFile1={urls[0]}\nTitle1={title} A\nFile2={urls[1]}\nTitle2={title} B\n"
            )
            with patch("linxamp.QFileDialog.getOpenFileNames", return_value=([str(path)], "")):
                w.choose_playlists()
                wait_for(lambda: w.import_job is None)
            self.assertEqual(w.view, "Playlists")
            self.assertEqual(w.s["playlists"], {"Posturi": urls})
            self.assertEqual(w.info(urls[0])["title"], title + " A")
            if title == "Știri":
                self.assertEqual(w.search.text(), "Vechi")
                self.assertFalse(w.visible)
            w.search.setText(title)
            self.assertEqual(w.table.model().index(1, 1).data(), title + " B")
            self.assertEqual(w.visible, [0, 1])
        w.search.setText("Vechi")
        self.assertFalse(w.visible)
        w.save()
        self.assertEqual(StateStore(w.config).load()["station_names"][urls[1]], "Știri B")

    def test_bulk_reimport_refreshes_active_filter_without_losing_selection(self):
        w = self.w
        path = self.root / "Posturi.m3u8"
        urls = [f"https://radio.example/{i}" for i in range(5000)]
        w.lookup.stations.update({url: f"[RO] Radio {i}" for i, url in enumerate(urls)})
        w.name_playlist("Posturi", urls)
        wait_for(lambda: not w.search_timer.isActive())
        w.search.setText("Radio")
        w.select_rows([23, 55, 1024])
        scroll = w.table.verticalScrollBar()
        scroll.setValue(19)
        old_offset = scroll.value()
        for country in ("FR", "DE"):
            path.write_text(
                "".join(
                    f"#EXTINF:-1,[{country}] Radio Știri {i}\n{url}\n" for i, url in enumerate(urls)
                )
            )
            w.import_playlists([stage_playlists([path])])
            self.assertTrue(w.waiting_search)
            self.assertFalse(w.visible)
            self.assertNotIn(urls[-1], w.lookup.search)
            # Another scan may finish before the new titles are indexed.
            w.refresh_background()
            if country == "DE":
                w.search.setText("stiri 4999")
            wait_for(lambda: not w.search_timer.isActive())
            self.assertFalse(w.waiting_search)
            self.assertGreater(w.country_combo.findData(country), 0)
            if country == "FR":
                self.assertEqual(w.selected(), [23, 55, 1024])
                self.assertEqual(scroll.value(), old_offset)
                self.assertEqual(len(w.visible), len(urls))
            else:
                self.assertEqual(w.visible, [4999])
                self.assertFalse(w.selected())
                self.assertNotIn("fr", w.lookup.search[urls[-1]])
        self.assertEqual(w.queue, [DEMO])

    def test_gui_import_survives_quit_before_completion_notification(self):
        w = self.w
        path = self.root / "Mix.m3u8"
        path.write_text(f"{DEMO}\n{DEMO}\n")
        with patch("linxamp.QFileDialog.getOpenFileNames", return_value=([str(path)], "")):
            w.choose_playlists()
        restarted = self.reopen()
        path.unlink()
        self.assertTrue(list(w.config.parent.glob("import-*.json")))
        self.assertEqual(restarted.s["playlists"], {"Mix": [DEMO, DEMO]})
        self.assertEqual(restarted.queue, [DEMO])
        restarted.save()
        self.assertFalse(list(w.config.parent.glob("import-*.json")))

    def test_deferred_import_owns_files_and_waits_for_durable_save(self):
        path = self.root / "Piese.m3u8"
        path.write_text("demo.mp3\ndemo.mp3\n")
        stage_playlists([path])
        path.unlink()
        w = self.reopen()
        self.assertEqual(w.s["playlists"], {"Piese": [str(self.root / "demo.mp3")] * 2})
        self.assertEqual(w.queue, [DEMO])
        self.assertEqual(w.s["playlist"], "Piese")
        (pending,) = w.config.parent.glob("import-*.json")
        self.assertFalse(pending.stat().st_mode & 0o077)
        with patch.object(w.state_writer.store, "write", side_effect=OSError("disk full")):
            w.save()
        self.assertTrue(pending.exists())
        w.save()
        self.assertFalse(pending.exists())
        self.assertEqual(StateStore(w.config).load()["playlists"], w.s["playlists"])

    def test_invalid_import_does_not_save_partial_batch(self):
        path = self.root / "Local.m3u8"
        path.write_text("demo.mp3\n")
        with self.assertRaises(ValueError):
            stage_playlists([path, DEMO])
        self.assertFalse(list(self.w.config.parent.glob("import-*.json")))

    def test_playlist_and_scanner(self):
        w = self.w
        src = self.root / "Clujean ă.mp3"
        src.write_bytes(Path(DEMO).read_bytes())
        items = [DEMO, str(src), "https://example.org/radio"]
        for fmt in ["m3u8", "pls", "m3u", "xspf"]:
            file = self.root / ("items." + fmt)
            export_list(str(file), items)
            self.assertEqual(list(expand([str(file)])), items)
        w.add([str(file)])
        wait_for(lambda: not w.workers)
        self.assertEqual(w.queue, [DEMO] + items)
        w.start(2)
        w.move_tracks([2], -1)
        self.assertEqual(w.index, 1)
        self.assertEqual(w.src, str(src))
        w.favorite(w.src)
        self.assertIn(w.src, w.s["favorites"])
        w.remove([0])
        self.assertEqual(w.src, str(src))
        w.remove([0])
        self.assertEqual(w.engine.state, "Stopped")
        w.remove(range(len(w.queue)))
        self.assertFalse(w.src)

    def test_shuffle_play_next_duplicate_occurrences_and_end(self):
        w = self.w
        w.queue[:] = [DEMO] * 5
        w.index = 2
        w.option("shuffle", True)
        w.enqueue([0, 2, 4], next_up=True)
        self.assertEqual(w.index, 1)
        w.step(1, keep=True)
        self.assertEqual(w.index, 2)
        w.step(1, keep=True)
        self.assertEqual(w.index, 3)
        w.step(-1, keep=True)
        self.assertEqual(w.index, 2)
        w.reorder([4, 3, 2, 1, 0])
        w.step(1, keep=True)
        self.assertEqual(w.index, 1)
        w.remove([0])
        w.step(1, keep=True)
        self.assertEqual(w.index, 3)
        w.finish()
        self.assertEqual(w.engine.state, "Stopped")
        self.assertFalse(w.s["history"])
        w.option("repeat", "Track")
        w.finish()
        self.assertEqual(w.index, 3)
        self.assertEqual(w.engine.state, "Playing")
        w.engine.stop()
        w.option("repeat", "Playlist")
        w.finish()
        self.assertNotEqual(w.index, 3)

    def test_shuffle_priority_from_library_and_history(self):
        w = self.w
        paths = []
        for i in range(4):
            path = self.root / f"Song {i}.mp3"
            path.write_bytes(Path(DEMO).read_bytes())
            paths.append(str(path))
        w.add(paths)
        wait_for(lambda: not w.workers)
        w.option("shuffle", True)
        w.start(0)
        wait_for(lambda: w.s["history"] == [DEMO])
        w.switch("Library")
        w.enqueue([3, 1], next_up=True)
        self.assertEqual(w.queue[1:3], [paths[2], paths[0]])
        w.step(1)
        self.assertEqual(w.index, 1)
        wait_for(lambda: w.s["history"] == [paths[2], DEMO])
        w.step(1)
        self.assertEqual(w.index, 2)
        wait_for(lambda: w.s["history"] == [paths[0], paths[2], DEMO])
        w.step(-1)
        wait_for(lambda: w.s["history"] == [paths[2], paths[0], DEMO])
        w.engine.stop()
        w.step(1, keep=True)
        self.assertEqual(w.index, 2)
        self.assertEqual(w.s["history"], [paths[2], paths[0], DEMO])

    def test_auto_advance_skips_missing_and_broken_files_without_removing_them(self):
        w = self.w
        bad = self.root / "deteriorat.mp3"
        bad.write_bytes(b"not audio")
        next_track = self.transition_clip("valid.flac", 3)
        paths = [DEMO, str(self.root / "lipsă.ogg"), str(bad), next_track]
        w.queue[:] = paths
        w.option("fade", 2)
        skipped = []
        w.engine.unplayable.connect(skipped.append)
        with patch.object(w, "error") as warning:
            w.play()
            wait_for(lambda: w.engine.position > 0.1)
            w.engine.seek(w.engine.duration - 0.4)
            wait_for(lambda: w.src == next_track and w.engine.position > 0.1)
            warning.assert_not_called()
        self.assertEqual(len(skipped), 2)
        self.assertIn(bad.name, w.notice_text)
        self.assertEqual(w.s["history"], [next_track, DEMO])
        self.assertEqual(w.queue, paths)
        self.assertEqual(w.failed_starts, 0)

    def test_auto_advance_stops_after_one_unplayable_pass(self):
        w = self.w
        w.queue[:] = [str(self.root / name) for name in ("gone.mp3", "gone.ogg")]
        w.option("repeat", "Playlist")
        with patch.object(w, "error") as warning:
            start = w.serial
            w.finish()
            wait_for(lambda: warning.called)
            QTest.qWait(120)
            warning.assert_called_once()
            self.assertEqual(w.serial - start, len(w.queue))
            self.assertEqual(w.engine.state, "Stopped")
            self.assertFalse(w.s["history"])
            w.option("repeat", "Track")
            w.start(0)
            wait_for(lambda: warning.call_count == 2)
            self.assertEqual(w.index, 0)
            self.assertEqual(w.failed_starts, 0)

    def test_missing_audio_output_does_not_skip_tracks(self):
        from gi.repository import GLib

        w = self.w
        w.queue.extend([DEMO, DEMO])
        with patch.object(w, "error") as warning:
            w.finish()
            deck = w.engine.current
            sink = deck.audio.get_by_name("test-output")
            error = GLib.Error.new_literal(
                Gst.ResourceError.quark(), "Missing audio device", Gst.ResourceError.NOT_FOUND
            )
            deck.bus.post(Gst.Message.new_error(sink, error, "test"))
            w.engine.tick()
            self.assertEqual(w.index, 1)
            self.assertEqual(w.engine.state, "Stopped")
            warning.assert_called_once_with("Missing audio device")

    def test_stop_after_blocks_automatic_error_recovery(self):
        w = self.w
        w.queue.extend([str(self.root / "missing.mp3"), DEMO])
        with patch.object(w, "error") as warning:
            w.finish()
            w.stop_later()
            wait_for(lambda: warning.called)
            self.assertEqual(w.engine.state, "Stopped")
            self.assertEqual(w.index, 1)

    def test_history_excludes_failed_playback(self):
        w = self.w
        bad = self.root / "invalid.mp3"
        bad.write_bytes(b"invalid")
        with patch.object(w, "error") as error:
            w.engine.error.connect(error)
            w.add([str(bad)], True)
            wait_for(lambda: error.called)
        self.assertEqual(w.engine.state, "Stopped")
        self.assertEqual(w.s["history"], [])

    def test_equalizer_precision_import_and_persistence(self):
        w = self.w
        w.play()
        wait_for(lambda: w.engine.position > 0.1)
        dialog = EqualizerDialog(w)
        dialog.show()
        QTest.qWait(20)
        dialog.layout_choice.setCurrentIndex(1)
        dialog.layout_choice.activated.emit(1)
        self.assertEqual([band.props.freq for band in w.engine.current.bands], ISO_BANDS)
        self.assertEqual(dialog.labels[1].text(), "31.5")
        dialog.values[2].setValue(2.4)
        self.assertEqual(dialog.sliders[2].value(), 24)
        QTest.keyClick(dialog.sliders[2], Qt.Key.Key_Down)
        self.assertEqual(w.s["eq"][2], 2.3)
        self.assertAlmostEqual(w.engine.current.bands[1].props.gain, 2.3)
        with patch("eq_dialog.QInputDialog.getText", return_value=("Studioul meu", True)):
            dialog.save_preset()
        self.assertEqual(dialog.preset.currentText(), "Studioul meu")
        file = self.root / "preset.eqf"
        with patch("eq_dialog.QFileDialog.getSaveFileName", return_value=(str(file), "")):
            dialog.export_current()
        self.assertTrue(file.is_file())
        dialog.apply("Flat")
        with patch("eq_dialog.QFileDialog.getOpenFileNames", return_value=([str(file)], "")):
            dialog.load_presets()
            dialog.preset.hidePopup()
        self.assertIn("Studioul meu (2)", w.s["presets"])
        self.assertEqual(w.s["eq"], PRESETS["Flat"])
        dialog.apply("Studioul meu (2)")
        with patch.object(dialog, "confirm", return_value=True):
            dialog.delete_preset()
        self.assertNotIn("Studioul meu (2)", w.s["presets"])
        dialog.apply("Studioul meu")
        dialog.close()
        dialog.deleteLater()
        w = self.reopen()
        self.assertEqual(w.s["eq_layout"], "ISO")
        self.assertEqual(w.s["eq"][2], 2.3)
        self.assertEqual(w.s["presets"]["Studioul meu"], w.s["eq"])

    def test_rtl_frequency_order_and_balance_remain_physical(self):
        w = self.w
        w.s["lang"] = "ar"
        w.build()
        dialog = EqualizerDialog(w)
        dialog.show()
        QTest.qWait(20)
        self.assertTrue(dialog.isRightToLeft())
        self.assertFalse(dialog.balance.isRightToLeft())
        left = dialog.sliders[1].mapTo(dialog, QPoint()).x()
        right = dialog.sliders[10].mapTo(dialog, QPoint()).x()
        self.assertLess(left, right)
        dialog.close()
        dialog.deleteLater()

    def transition_clip(self, name, seconds):
        path = self.root / name
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-i",
                DEMO,
                "-ar",
                "44100",
                "-ac",
                "1",
                "-t",
                str(seconds),
                path,
            ],
            check=True,
            timeout=10,
        )
        return str(path)

    def test_crossfade_freezes_both_tracks_and_resumes_after_long_pause(self):
        w = self.w
        e = w.engine
        w.queue.append(self.transition_clip("next.flac", 6))
        w.option("fade", 3)
        w.play()
        wait_for(lambda: e.position > 0.1)
        first = e.current
        e.seek(e.duration - 1.2)
        wait_for(lambda: w.index == 1 and e.position > 0.1)
        self.assertIs(e.outgoing, first)
        self.assertLessEqual(e.fade, 1.25)
        w.toggle()
        self.assertIs(e.outgoing, first)
        decks = (first, e.current)
        for deck in decks:
            self.assertEqual(deck.pipe.get_state(Gst.SECOND).state, Gst.State.PAUSED)
        levels = [d.master.props.amplification for d in decks]
        self.assertTrue(all(0 < level < 0.55 for level in levels))
        QTest.qWait(600)
        e.set_state("Paused")
        QTest.qWait(700)
        self.assertIs(e.outgoing, first)
        self.assertEqual(levels, [d.master.props.amplification for d in decks])
        w.set_volume(25)
        for deck, level in zip(decks, levels, strict=True):
            self.assertAlmostEqual(deck.master.props.amplification, level * 25 / 55)
        w.toggle()
        self.assertIs(e.outgoing, first)
        wait_for(lambda: e.outgoing is None, 1600)
        self.assertEqual(e.current.master.props.amplification, 0.25)
        self.assertEqual(e.state, "Playing")
        self.assertEqual(first.pipe.get_state(Gst.SECOND).state, Gst.State.NULL)

    def test_preroll_after_seek_cannot_trigger_early_crossfade(self):
        w = self.w
        e = w.engine
        w.queue.append(DEMO)
        w.option("fade", 2)
        w.play()
        wait_for(lambda: e.position > 0.1)
        pipe = e.current.pipe
        pending = (Gst.StateChangeReturn.ASYNC, Gst.State.PAUSED, Gst.State.PLAYING)
        e.seek(5)
        with (
            patch.object(pipe, "get_state", return_value=pending),
            patch.object(
                pipe, "query_position", return_value=(True, (e.duration - 0.1) * Gst.SECOND)
            ),
        ):
            e.tick()
        self.assertEqual(w.index, 0)
        self.assertEqual(e.position, 5)
        wait_for(lambda: e.position > 5.1)
        self.assertEqual(w.index, 0)

    def test_hidden_audio_slows_polling_until_seek_reveal_or_fade(self):
        w = self.w
        e = w.engine
        w.play()
        wait_for(lambda: e.position > 0.3)
        self.assertEqual(e.timer.interval(), VISUAL_MS)
        self.assertEqual(e.timer.timerType(), Qt.TimerType.PreciseTimer)
        self.assertEqual(e.current.analyzer.props.interval, VISUAL_MS * Gst.MSECOND)
        w.hide()
        wait_for(lambda: e.timer.interval() == e.BACKGROUND_MS)
        before = e.position
        ticks = []
        e.progress.connect(lambda position, _: ticks.append(position))
        QTest.qWait(550)
        self.assertGreater(e.position, before + 0.25)
        self.assertLessEqual(len(ticks), 6)
        self.assertIsNone(e.visual_mode)
        e.seek(8)
        self.assertEqual(e.timer.interval(), e.ACTIVE_MS)
        wait_for(lambda: e.position >= 8 and e.timer.interval() == e.BACKGROUND_MS)
        w.reveal()
        self.assertEqual(e.timer.interval(), e.ACTIVE_MS)
        self.assertEqual(e.visual_mode, "spectrum")
        w.toggle_compact()
        wait_for(lambda: e.timer.interval() == e.BACKGROUND_MS)
        e.fade_stop(0.35)
        self.assertEqual(e.timer.interval(), e.ACTIVE_MS)
        wait_for(lambda: e.state == "Stopped")
        self.assertFalse(e.timer.isActive())

    def test_background_audio_returns_to_fast_ticks_before_crossfade(self):
        w = self.w
        w.queue.append(DEMO)
        w.s["fade"] = 1
        w.hide()
        w.play()
        e = w.engine
        wait_for(lambda: e.duration and e.timer.interval() == e.BACKGROUND_MS)
        e.seek(e.duration - 1.9)
        wait_for(lambda: e.timer.interval() == e.BACKGROUND_MS)
        wait_for(lambda: e.timer.interval() == e.ACTIVE_MS)
        self.assertEqual(w.index, 0)
        wait_for(lambda: w.index == 1)
        self.assertIsNotNone(e.outgoing)
        self.assertEqual(e.timer.interval(), e.ACTIVE_MS)
        wait_for(lambda: e.outgoing is None and e.timer.interval() == e.BACKGROUND_MS)
        self.assertGreater(e.position, 0)

    def test_duration_refresh_uses_gstreamer_notifications(self):
        w = self.w
        e = w.engine
        w.play()
        wait_for(lambda: e.position > 0.3 and e.duration)
        deck = e.current
        with patch.object(
            deck.pipe, "query_duration", return_value=(True, int(62 * Gst.SECOND))
        ) as query:
            for _ in range(10):
                e.tick()
            query.assert_not_called()
            deck.bus.post(Gst.Message.new_duration_changed(deck.pipe))
            e.tick()
            query.assert_called_once_with(Gst.Format.TIME)
            self.assertEqual(e.duration, 62)

    def test_pause_reduces_polling_and_seek_and_resume_are_immediate(self):
        w = self.w
        e = w.engine
        w.play()
        wait_for(lambda: e.position > 0.1)
        w.toggle()
        wait_for(lambda: e.timer.interval() == e.PAUSED_MS)
        ticks = []
        e.progress.connect(lambda pos, duration: ticks.append(pos))
        QTest.qWait(450)
        self.assertLessEqual(len(ticks), 3)
        e.seek(10)
        self.assertEqual(e.timer.interval(), e.ACTIVE_MS)
        wait_for(lambda: e.timer.interval() == e.PAUSED_MS)
        self.assertAlmostEqual(e.position, 10, delta=0.1)
        self.assertEqual(e.state, "Paused")
        w.play()
        self.assertEqual(e.timer.interval(), e.ACTIVE_MS)
        wait_for(lambda: e.position > 10.1)

    def test_seek_during_paused_overlap_keeps_new_track_paused(self):
        w = self.w
        e = w.engine
        w.queue.append(self.transition_clip("next.ogg", 6))
        w.play()
        wait_for(lambda: e.position > 0.1)
        w.start(1, fade=3)
        wait_for(lambda: e.position > 0.1)
        w.toggle()
        w.option("mute", True)
        with patch.object(e.current.pipe, "seek_simple", return_value=False):
            e.seek(2)
        self.assertIsNotNone(e.outgoing)
        e.seek(2)
        self.assertIsNone(e.outgoing)
        self.assertEqual(e.current.master.props.amplification, 0)
        self.assertEqual(e.state, "Paused")
        QTest.qWait(120)
        self.assertAlmostEqual(e.position, 2, delta=0.1)
        w.toggle()
        wait_for(lambda: e.position > 2.2)
        self.assertEqual(w.index, 1)

    def test_short_or_missing_next_track_does_not_cut_off_current_song(self):
        w = self.w
        e = w.engine
        short = self.transition_clip("short.ogg", 0.35)
        gone = Path(self.transition_clip("removed.flac", 4))
        w.info(str(gone))
        gone.unlink()
        w.option("fade", 2)
        w.queue.append(str(gone))
        w.play()
        wait_for(lambda: e.position > 0.1)
        e.seek(e.duration - 1.2)
        QTest.qWait(200)
        self.assertEqual(w.index, 0)
        w.queue[1] = short
        QTest.qWait(250)
        self.assertEqual(w.index, 0)
        self.assertEqual(e.state, "Playing")
        wait_for(lambda: w.index == 1)
        self.assertIsNone(e.outgoing)
        wait_for(lambda: e.state == "Stopped")
        self.assertEqual(w.s["history"][0], short)

    def test_native_tray_recovers_hidden_windows_only_if_the_host_stays_gone(self):
        try:
            from PyQt6.QtDBus import QDBusServiceWatcher
        except ImportError:
            self.skipTest("QtDBus is unavailable")
        from tray import WATCHER, watch_native_tray

        w = self.w
        icon = QSystemTrayIcon(w)
        timer = watch_native_tray(w, icon)
        watcher = icon.findChild(QDBusServiceWatcher)
        self.assertTrue(timer.isSingleShot())
        w.play()
        wait_for(lambda: w.engine.position > 0)
        deck = w.engine.current
        with patch.object(w, "has_tray", return_value=True) as available:
            w.minimize()
            self.assertTrue(w.in_tray)
            watcher.serviceOwnerChanged.emit(WATCHER, ":1.4", "")
            self.assertTrue(timer.isActive())
            watcher.serviceOwnerChanged.emit(WATCHER, "", ":1.5")
            wait_for(lambda: not timer.isActive())
            self.assertFalse(w.isVisible())
            available.return_value = False
            watcher.serviceOwnerChanged.emit(WATCHER, ":1.5", "")
            self.assertFalse(w.isVisible())
            timer.start(0)
            wait_for(w.isVisible)
            self.assertFalse(w.in_tray)
            self.assertIs(w.engine.current, deck)
            self.assertEqual(w.engine.state, "Playing")

    def test_xembed_icon_loss_without_a_dbus_host(self):
        from tray import watch_native_tray

        w = self.w
        timer = watch_native_tray(w, QSystemTrayIcon(w))
        icon_window = QMenu(w)
        hidden = QEvent(QEvent.Type.Hide)
        with (
            patch.object(w, "tray_check", timer),
            patch.object(w, "wayland", False),
            patch.object(w, "has_tray", return_value=True) as available,
        ):
            w.eventFilter(icon_window, hidden)
            self.assertFalse(timer.isActive())
            w.minimize()
            timer.stop()
            w.eventFilter(icon_window, hidden)
            self.assertTrue(timer.isActive())
            self.assertEqual(timer.interval(), 2000)
            timer.start(0)
            wait_for(lambda: not timer.isActive())
            self.assertTrue(w.in_tray)
            available.return_value = False
            w.eventFilter(icon_window, hidden)
            self.assertTrue(timer.isActive())
            timer.start(0)
            wait_for(w.isVisible)
            self.assertFalse(w.in_tray)

    def test_tray_click_hides_and_restores_detached_windows_and_search(self):
        w = self.w
        w.set_skin(self.classic_skin())
        w.desk.detach("eq")
        w.desk.detach("playlist")
        w.play()
        wait_for(lambda: w.engine.position > 0.1 and w.player_visible())
        deck = w.engine.current
        w.jump()
        jump = w.jump_dialog
        jump.query.setText("mid")
        windows = [w, w.desk.panels["eq"], w.desk.panels["playlist"], jump]
        wait_for(lambda: all(widget.isVisible() for widget in windows))
        sizes = [widget.size() for widget in windows]
        reason = QSystemTrayIcon.ActivationReason
        with patch.object(w, "has_tray", return_value=True):
            w.tray_activated(reason.Context)
            self.assertTrue(all(widget.isVisible() for widget in windows))
            for _ in range(3):
                w.tray_activated(reason.Trigger)
                self.assertFalse(any(widget.isVisible() for widget in windows))
                self.assertEqual(w.tray_show.text(), w.t("Show player"))
                self.assertEqual(w.engine.state, "Playing")
                w.tray_activated(reason.Trigger)
                wait_for(lambda: w.group_visible() and jump.isVisible())
                self.assertTrue(all(widget.isVisible() for widget in windows))
                self.assertEqual(w.tray_show.text(), w.t("Hide"))
                self.assertEqual([widget.size() for widget in windows], sizes)
                self.assertIs(w.jump_dialog, jump)
                self.assertEqual(jump.query.text(), "mid")
                self.assertEqual(jump.query.selectedText(), "")
                self.assertEqual(jump.query.cursorPosition(), 3)
                self.assertIs(self.app.activeModalWidget(), jump)
                self.assertIs(w.engine.current, deck)
            QTest.keyClicks(jump.query, "night")
            self.assertEqual(jump.query.text(), "midnight")
            jump.query.setSelection(6, -3)
            w.toggle_window()
            w.toggle_window()
            wait_for(jump.isVisible)
            self.assertEqual(jump.query.selectedText(), "nig")
            self.assertEqual(jump.query.cursorPosition(), 3)
        jump.reject()

    def test_tray_hides_an_exposed_search_when_wayland_occludes_the_main_panel(self):
        w = self.w
        w.set_skin(self.classic_skin())
        w.desk.detach("eq")
        w.jump()
        jump = w.jump_dialog
        wait_for(lambda: jump.windowHandle() and jump.windowHandle().isExposed())
        w.wayland = True
        with patch.object(w, "has_tray", return_value=True):
            w.player_exposed = False
            w.update_show_action()
            self.assertFalse(w.player_visible())
            self.assertEqual(w.tray_show.text(), w.t("Hide"))
            w.toggle_window()
            self.assertTrue(w.in_tray)
            self.assertFalse(w.isVisible() or jump.isVisible() or w.desk.panels["eq"].isVisible())
            w.toggle_window()
            # A second click while waiting for the detached panel to map must
            # cancel the pending dialog without discarding it.
            self.assertTrue(w.dialog_timer.isActive())
            w.toggle_window()
            QTest.qWait(220)
            self.assertFalse(w.isVisible() or jump.isVisible())
            self.assertFalse(w.pending_frames)
            w.toggle_window()
            wait_for(jump.isVisible)
            self.assertIs(self.app.activeModalWidget(), jump)
        jump.reject()

    def test_tray_click_keeps_pending_settings_edits(self):
        w = self.w
        old = w.s["transparency"]
        phases = []

        def change():
            dialog = self.app.activeModalWidget()
            slider = dialog.findChild(QSlider, "transparency")
            slider.setValue(old + 5)
            w.toggle_window()
            phases.append((w.isVisible(), dialog.isVisible(), w.s["transparency"]))

            def finish():
                w.toggle_window()
                phases.append((w.isVisible(), dialog.isVisible(), slider.value()))
                dialog.accept()

            QTimer.singleShot(50, finish)

        with patch.object(w, "has_tray", return_value=True):
            QTimer.singleShot(50, change)
            w.preferences()
        self.assertEqual(phases, [(False, False, old), (True, True, old + 5)])
        self.assertEqual(w.s["transparency"], old + 5)

    def test_tray_click_restores_only_requested_video_windows(self):
        w = self.w
        w.play()
        wait_for(lambda: w.engine.position > 0.1 and w.player_visible())
        image = QImage(64, 36, QImage.Format.Format_RGB32)
        image.fill(Qt.GlobalColor.black)
        with patch.object(w, "has_tray", return_value=True):
            w.toggle_window()
            w.show_frame(image)
            self.assertFalse(w.video.isVisible())
            self.assertFalse(w.engine.video_visible)
            w.toggle_window()
            wait_for(lambda: w.video_visible() and w.player_visible())
            w.toggle_window()
            self.assertFalse(w.video.isVisible())
            w.toggle_window()
            wait_for(lambda: w.video_visible() and w.player_visible())
            w.toggle_video()
            w.toggle_window()
            w.toggle_window()
            self.assertFalse(w.video.isVisible())
            self.assertEqual(w.engine.state, "Playing")

    def test_equalizer_and_crossfade(self):
        w = self.w
        w.queue.append(DEMO)
        w.option("fade", 1)
        w.play()
        wait_for(lambda: w.engine.duration > 0)

        w.eq_dialog()
        dlg = w.equalizer
        self.assertIsNone(self.app.activeModalWidget())
        self.assertTrue(dlg.isVisible())
        w.eq_dialog()
        self.assertIs(w.equalizer, dlg)
        combo = dlg.findChild(QComboBox)
        combo.setCurrentText("Rock")
        combo.activated.emit(combo.currentIndex())
        w.toggle()
        self.assertEqual(w.engine.state, "Paused")
        with patch.object(w, "has_tray", return_value=True):
            w.minimize()
            self.assertFalse(dlg.isVisible())
            w.reveal()
            self.assertTrue(dlg.isVisible())
        w.play()
        dlg.accept()
        self.assertIsNone(w.equalizer)
        self.assertEqual(w.s["eq"], PRESETS["Rock"])
        self.assertEqual(w.engine.current.bands[0].props.gain, 5)
        w.engine.seek(w.engine.duration - 0.7)
        wait_for(lambda: w.index == 1)
        self.assertIsNotNone(w.engine.outgoing)
        wait_for(lambda: w.engine.outgoing is None)
        w.engine.seek(w.engine.duration - 0.3)
        wait_for(lambda: w.engine.state == "Stopped")

    def multilingual_video(self):
        path = self.root / "video.mkv"
        args = ["ffmpeg", "-nostdin", "-v", "error"]
        for src in ("color=black:s=320x180:r=20:d=16", "sine=f=440:d=16", "sine=f=880:d=16"):
            args.extend(["-f", "lavfi", "-i", src])
        for i, words in enumerate(("Test cu diacritice șță", "English")):
            sub = self.root / f"part{i}.srt"
            sub.write_text(
                "".join(
                    f"{n + 1}\n00:00:{n:02d},000 --> 00:00:{n:02d},990\n{words}\n\n"
                    for n in range(16)
                )
            )
            args.extend(["-i", str(sub)])
        for i in range(5):
            args.extend(["-map", str(i)])
        args.extend(
            [
                "-c:v",
                "mpeg4",
                "-c:a",
                "aac",
                "-c:s",
                "srt",
                "-metadata:s:a:0",
                "language=eng",
                "-metadata:s:a:1",
                "language=ron",
                "-metadata:s:a:1",
                "title=Română & Stereo",
                "-metadata:s:s:0",
                "language=ron",
                "-metadata:s:s:1",
                "language=eng",
                path,
            ]
        )
        subprocess.run(args, timeout=10, check=True)
        self.w.queue[:] = [str(path)]
        self.w.start(0)
        wait_for(lambda: self.w.video_seen)
        return self.w.engine.current

    def test_video_audio_tracks_subtitles_and_paused_seek(self):
        from PyQt6.QtWidgets import QMenu

        w = self.w
        deck = self.multilingual_video()
        menu = QMenu(w.video)
        w.fill_video_menu(menu)
        audio, text = [a.menu() for a in menu.actions() if a.menu()]
        self.assertIn("Română && Stereo", audio.actions()[1].text())
        self.assertTrue(audio.actions()[0].isChecked())
        self.assertEqual(text.actions()[0].text(), "Off")
        self.assertFalse(deck.request_stream("text", 2))
        self.assertFalse(deck.request_stream("audio", -1))

        # Check the sound that actually reached the output, not just playbin's index.
        samples = array("f")

        def capture(_pad, info):
            buf = info.get_buffer()
            samples.frombytes(buf.extract_dup(0, buf.get_size()))
            return Gst.PadProbeReturn.OK

        def pitch():
            if len(samples) < 24000:
                return 0
            tail = samples[-24000::2]
            return 4 * sum(x < 0 <= y for x, y in pairwise(tail))

        def has_subtitle():
            frame = w.video.frame
            data = frame.constBits().asstring(frame.sizeInBytes())
            return max(data[::4]) > 50

        pad = deck.analyzer.get_static_pad("src")
        probe = pad.add_probe(Gst.PadProbeType.BUFFER, capture)
        try:
            wait_for(lambda: abs(pitch() - 440) <= 5 and has_subtitle())
            QTest.keyClick(w.video, Qt.Key.Key_A)
            wait_for(lambda: abs(pitch() - 880) <= 5)
            self.assertIn("Română & Stereo", w.video.message)
            QTest.keyClick(w.video, Qt.Key.Key_T)
            wait_for(lambda: deck.selected_stream("text") == 1 and has_subtitle())
            text.actions()[0].trigger()
            wait_for(lambda: not deck.pending_streams and not has_subtitle())
            self.assertEqual(deck.selected_stream("text"), -1)
            QTest.qWait(250)
            self.assertFalse(has_subtitle())
            QTest.keyClick(w.video, Qt.Key.Key_T)
            wait_for(lambda: deck.selected_stream("text") == 0 and has_subtitle(), 4000)
            w.toggle()
            audio.actions()[0].trigger()
            text.actions()[2].trigger()
            w.engine.seek(3.2)
            wait_for(lambda: not w.engine.seek_pending)
            self.assertEqual(w.engine.state, "Paused")
            self.assertEqual(deck.pending_streams, {"audio": 0, "text": 1})
            w.toggle()
            wait_for(lambda: abs(pitch() - 440) <= 5 and deck.selected_stream("text") == 1)
            self.assertIs(w.engine.current, deck)
        finally:
            pad.remove_probe(probe)
        w.engine.stop()
        audio.actions()[1].trigger()
        self.assertFalse(deck.pending_streams)
        self.assertTrue(w.video.frame.isNull())
        menu.deleteLater()

    def test_wayland_exposure_suspends_work_and_show_restores_the_player(self):
        w = self.w
        w.wayland = True
        w.play()
        wait_for(lambda: w.engine.position > 0.3)
        handle = w.windowHandle()
        deck = w.engine.current
        self.assertTrue(w.player_visible())
        with patch.object(handle, "isExposed", return_value=False):
            w.eventFilter(handle, QEvent(QEvent.Type.Expose))
        self.assertTrue(w.isVisible())
        self.assertFalse(w.player_visible())
        self.assertFalse(deck.analyzer.props.post_messages)
        self.assertEqual(w.tray_show.text(), w.t("Show player"))
        w.toggle_window()
        wait_for(lambda: w.player_visible() and deck.analyzer.props.post_messages)
        self.assertIs(w.engine.current, deck)
        self.assertEqual(w.tray_show.text(), w.t("Hide"))

    def test_scope_frequency_ranges_reach_the_last_bin_and_decay(self):
        from widgets import spectrum_ranges

        scope = self.w.scope
        for count in (256, 257):
            ranges = spectrum_ranges(count, len(scope.data))
            self.assertEqual(len(ranges), 48)
            self.assertEqual({i for a, b in ranges for i in range(a, b)}, set(range(count)))
            for index in (0, 1, 23, 128, count - 1):
                scope.clear()
                bins = [-80] * count
                bins[index] = -8
                scope.receive(bins, [])
                self.assertEqual(max(scope.data), 1)
                self.assertEqual(scope.data[-1], int(index == count - 1))
                scope.receive([], [])
                self.assertAlmostEqual(max(scope.data), 0.93)

    def test_scope_activity_follows_visibility_and_mode(self):
        w = self.w
        events = []
        w.engine.visual.connect(lambda bins, wave: events.append((len(bins), len(wave))))
        w.play()
        wait_for(lambda: any(w.scope.data))
        deck = w.engine.current
        self.assertTrue(deck.analyzer.props.post_messages)
        self.assertIsNone(w.scope.job)
        self.assertFalse(w.scope.preview_timer.isActive())
        bands = deck.analyzer.props.bands
        self.assertEqual(2 * (bands - 1), 512)
        self.assertEqual(events[-1], (bands, 0))
        w.toggle_visual()
        wait_for(lambda: len(w.scope.wave))
        self.assertFalse(deck.analyzer.props.post_messages)
        self.assertTrue(deck.wave_probe)
        self.assertEqual(events[-1][0], 0)
        w.toggle_visual()
        self.assertIsNone(deck.wave_probe)
        for action, restore in (
            (w.toggle_compact, w.toggle_compact),
            (w.hide, w.show),
            (w.showMinimized, w.reveal),
        ):
            action()
            QTest.qWait(50)
            wait_for(lambda: not deck.analyzer.props.post_messages)
            before = w.engine.position
            events.clear()
            QTest.qWait(160)
            self.assertFalse(events)
            self.assertGreater(w.engine.position, before)
            restore()
            wait_for(lambda: events)
            self.assertEqual(events[-1], (bands, 0))
            self.assertTrue(deck.analyzer.props.post_messages)
        w.hide()
        w.engine.stop()
        QTest.qWait(300)
        self.assertIsNone(w.scope.job)
        self.assertFalse(w.scope.envelope)
        w.show()
        wait_for(lambda: w.scope.envelope)
        self.assertEqual(len(w.scope.envelope), 72)

    def test_video_fullscreen_controls_and_paused_frame(self):
        w = self.w
        path = self.root / "colour.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=black:s=160x96:r=20:d=5,drawbox=color=white:t=fill:enable='gte(t,2)'",
                "-c:v",
                "mpeg4",
                path,
            ],
            check=True,
            timeout=10,
        )
        w.queue[:] = [str(path)]
        w.start(0)
        wait_for(lambda: w.video_seen and w.engine.duration > 0)
        video = w.video
        QTest.keyClick(video, Qt.Key.Key_Space)
        self.assertEqual(w.engine.state, "Paused")
        self.assertLess(video.frame.pixelColor(20, 20).red(), 10)
        w.engine.seek(3)
        wait_for(lambda: video.frame.pixelColor(20, 20).red() > 240)
        self.assertEqual(w.engine.state, "Paused")
        video.showMaximized()
        QTest.keyClick(video, Qt.Key.Key_F)
        self.assertTrue(video.isFullScreen())
        QTest.keyClick(video, Qt.Key.Key_Escape)
        self.assertTrue(video.isMaximized())
        QTest.keyClick(video, Qt.Key.Key_V, Qt.KeyboardModifier.AltModifier)
        self.assertFalse(video.isVisible())
        self.assertEqual(w.engine.state, "Paused")
        self.assertFalse(w.engine.video_visible)
        w.engine.seek(1)
        wait_for(lambda: not w.engine.seek_pending)
        self.assertGreater(video.frame.pixelColor(20, 20).red(), 240)
        w.toggle_video()
        wait_for(lambda: video.frame.pixelColor(20, 20).red() < 10)
        self.assertEqual(w.engine.state, "Paused")
        # A visible video still needs its normal frame cadence with the player hidden.
        w.hide()
        w.play()
        wait_for(lambda: w.engine.position > 1.4)
        self.assertTrue(w.engine.has_video)
        self.assertEqual(w.engine.timer.interval(), w.engine.ACTIVE_MS)
        video.hide()
        wait_for(lambda: w.engine.timer.interval() == w.engine.BACKGROUND_MS)
        video.show()
        self.assertEqual(w.engine.timer.interval(), w.engine.ACTIVE_MS)

    def test_video(self):
        path = str(self.root / "video.mp4")
        subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=size=160x90:rate=20",
                "-t",
                "0.7",
                "-c:v",
                "mpeg4",
                path,
            ],
            check=True,
        )
        self.w.add([path], True)
        wait_for(lambda: self.w.video_seen)
        self.assertEqual(self.w.video.frame.width(), 160)
        wait_for(lambda: self.w.engine.state == "Stopped")
        self.assertFalse(self.w.video.isVisible())

    def test_windows_shortcuts_and_stop_after(self):
        w = self.w
        w.queue.append(DEMO)
        w.switch("Library")
        QTest.keyClick(w, Qt.Key.Key_J)
        self.assertEqual(w.view, "Queue")
        self.assertTrue(w.search.hasFocus())
        QTest.keyClicks(w.search, "circuit")
        QTest.keyClick(w.search, Qt.Key.Key_Return)
        wait_for(lambda: w.engine.duration > 0)
        with patch("linxamp.QInputDialog.getText", return_value=("0:12", True)):
            QTest.keyClick(w, Qt.Key.Key_J, Qt.KeyboardModifier.ControlModifier)
        self.assertAlmostEqual(w.engine.position, 12, delta=0.3)
        QTest.keyClick(w, Qt.Key.Key_T, Qt.KeyboardModifier.ControlModifier)
        self.assertTrue(w.elapsed.text().startswith("−"))
        QTest.keyClick(w, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
        self.assertTrue(w.stop_after)
        w.engine.seek(w.engine.duration - 0.25)
        wait_for(lambda: w.engine.state == "Stopped")
        self.assertEqual(w.index, 0)
        self.assertFalse(w.stop_after)

    def test_open_enqueue_and_reorder(self):
        w = self.w
        src = self.root / "Copy.mp3"
        src.write_bytes(Path(DEMO).read_bytes())
        playlist = self.root / "saved.m3u8"
        playlist.write_text("C:" + chr(92) + "Music" + chr(92) + "Copy.mp3")
        w.open_items([str(playlist)])
        wait_for(lambda: w.engine.duration > 0)
        self.assertEqual(w.queue, [str(src)])
        w.option("enqueue", True)
        w.open_items([DEMO, DEMO])
        wait_for(lambda: not w.workers)
        self.assertEqual(w.queue, [str(src), DEMO, DEMO])
        w.select_rows([1, 2])
        w.drop_rows(0)
        self.assertEqual(w.index, 2)
        self.assertEqual(w.src, str(src))
        w.toggle_compact()
        self.assertTrue(w.bottom.isHidden())
        w.toggle_compact()
        self.assertFalse(w.bottom.isHidden())

    def test_artwork_switches_without_waiting_for_stale_decode(self):
        from threading import Event

        from PyQt6.QtGui import QImage

        paths = []
        for i, color in enumerate((0xFFFF0000, 0xFF00FF00)):
            path = self.root / f"{i}.mp3"
            path.touch()
            image = QImage(1200, 600, QImage.Format.Format_RGB32)
            image.fill(color)
            self.assertTrue(image.save(str(path.with_suffix(".png"))))
            paths.append(str(path))

        loading, release = Event(), Event()

        def slow_cover(src):
            if src == paths[0]:
                loading.set()
                release.wait(5)
            return cover(src)

        art = self.w.art
        art.share = True
        published = []
        art.published.connect(lambda: published.append(art.url))
        with (
            patch("widgets.cover", side_effect=slow_cover),
            patch.dict(os.environ, XDG_RUNTIME_DIR=str(self.root)),
        ):
            try:
                art.load(paths[0])
                wait_for(loading.is_set)
                art.load(paths[1])
                wait_for(lambda: not art.art.isNull())
                self.assertEqual(art.art.width(), 512)
                self.assertEqual(art.art.height(), 256)
            finally:
                release.set()
            wait_for(lambda: not self.w.art_pool.activeThreadCount())
            QTest.qWait(20)
            self.assertEqual(art.art.toImage().pixelColor(0, 0).name(), "#00ff00")
            self.assertEqual(published, [art.url])
            self.assertEqual(len(list(self.root.glob("linxamp-art-*"))), 1)
            art.load("")
            self.assertIsNone(art.url)
            self.assertEqual(list(self.root.glob("linxamp-art-*")), [])

    def test_artwork_without_desktop_or_writable_runtime(self):
        from PyQt6.QtGui import QImage

        src = self.root / "track.mp3"
        src.touch()
        image = QImage(80, 60, QImage.Format.Format_RGB32)
        image.fill(0xFF112233)
        self.assertTrue(image.save(str(src.with_suffix(".png"))))
        art = self.w.art
        with patch("widgets.QTemporaryDir") as make:
            art.load(str(src))
            wait_for(lambda: not art.art.isNull())
            make.assert_not_called()
        art.share = True
        with patch.dict(os.environ, XDG_RUNTIME_DIR=str(src)):
            art.load(str(src))
            wait_for(lambda: not art.art.isNull())
            self.assertIsNone(art.url)
            self.assertEqual(art.art.toImage().pixelColor(0, 0).name(), "#112233")

    def test_tags_conversion(self):
        w = self.w
        copy = self.root / "local.mp3"
        copy.write_bytes(Path(DEMO).read_bytes())
        from PyQt6.QtWidgets import QLineEdit

        def edit(dialog, layout):
            dialog.findChildren(QLineEdit)[0].setText("Un titlu nou")
            return True

        with patch.object(w, "accept_dialog", side_effect=edit):
            w.edit_tags(str(copy))
        wait_for(lambda: not w.tag_jobs)
        self.assertEqual(w.info(str(copy))["title"], "Un titlu nou")
        target = str(self.root / "track.flac")
        updates = []
        with patch("linxamp.QFileDialog.getSaveFileName", return_value=(target, "FLAC (*.flac)")):
            w.convert(str(copy))
            w.convert_job.progress.connect(updates.append)
        wait_for(lambda: target in w.queue, 8000)
        self.assertIn(99, updates)
        self.assertAlmostEqual(w.info(target)["length"], 36, delta=0.1)
        self.assertEqual(w.info(target)["title"], "Un titlu nou")
        self.assertEqual(list(self.root.glob(".linxamp-*")), [])

    def test_conversion_cancel_then_retry_during_playback(self):
        w = self.w
        w.play()
        wait_for(lambda: w.engine.position > 0.1)
        target = self.root / "cântec nou.opus"
        with (
            patch(
                "linxamp.QFileDialog.getSaveFileName",
                return_value=(str(target.with_suffix("")), "Opus (*.opus)"),
            ),
            patch.object(w, "error") as warn,
        ):
            w.convert(str(DEMO))
            job = w.convert_job
            self.assertTrue(w.conversion_dialog.isVisible())
            self.assertFalse(w.conversion_dialog.isModal())
            w.convert(str(DEMO))
            self.assertIs(job, w.convert_job)
            self.assertFalse(target.exists())
            QTest.keyClick(w.conversion_dialog, Qt.Key.Key_Escape)
            wait_for(lambda: w.convert_job is None)
            self.assertFalse(target.exists())
            self.assertNotIn(str(target), w.queue)
            self.assertEqual(list(self.root.glob(".linxamp-*")), [])
            position = w.engine.position
            w.convert(str(DEMO))
            wait_for(lambda: str(target) in w.queue, 8000)
            self.assertGreater(w.engine.position, position)
            self.assertEqual(w.src, str(DEMO))
            warn.assert_not_called()

    def test_conversion_failure_and_destination_conflict(self):
        w = self.w
        target = self.root / "song.wav"
        with (
            patch("linxamp.QFileDialog.getSaveFileName", return_value=(str(target), "WAV (*.wav)")),
            patch.object(w, "error") as warn,
        ):
            bad = self.root / "bad.mp3"
            bad.write_bytes(b"bad")
            w.convert(str(bad))
            wait_for(lambda: w.convert_job is None)
            self.assertFalse(target.exists())
            self.assertEqual(warn.call_count, 1)
            with patch.dict(os.environ, PATH=str(self.root)):
                w.convert(str(DEMO))
                wait_for(lambda: w.convert_job is None)
            self.assertFalse(target.exists())
            self.assertEqual(warn.call_count, 2)
            w.convert(str(DEMO))
            target.write_bytes(b"keep")
            wait_for(lambda: w.convert_job is None)
            self.assertEqual(warn.call_count, 3)
            w.convert(str(DEMO))
            self.assertEqual(warn.call_count, 4)
            self.assertEqual(target.read_bytes(), b"keep")
            self.assertNotIn(str(target), w.queue)
            self.assertEqual(list(self.root.glob(".linxamp-*")), [])

    def hls_server(self, outage=None, requests=None):
        import threading
        from functools import partial
        from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

        manifest = self.root / "station.m3u8"
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-i",
                DEMO,
                "-t",
                "5",
                "-c:a",
                "aac",
                "-f",
                "hls",
                "-hls_time",
                "1",
                "-hls_list_size",
                "0",
                "-hls_segment_type",
                "fmp4",
                str(manifest),
            ],
            check=True,
        )
        if outage:
            manifest.write_bytes(manifest.read_bytes().replace(b"#EXT-X-ENDLIST", b""))
        (self.root / "listen").write_bytes(manifest.read_bytes())

        class Station(SimpleHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                try:
                    if requests is not None:
                        requests.append(self.path)
                    if outage and outage.is_set() and self.path.startswith("/station.m3u8"):
                        self.send_error(503)
                        return
                    super().do_GET()
                except (BrokenPipeError, ConnectionResetError):
                    # A seek or stop can cancel an outstanding segment download.
                    pass

            def guess_type(self, path):
                if path.endswith(("listen", ".m3u8")):
                    return "application/vnd.apple.mpegurl"
                return super().guess_type(path)

        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Station, directory=self.root))
        threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return manifest, f"http://127.0.0.1:{server.server_port}/"

    @unittest.skipUnless(
        Gst.ElementFactory.find("hlsdemux2") and Gst.ElementFactory.find("playbin3"),
        "Adaptive HLS plugin is unavailable",
    )
    def test_hls_manifest_with_query_and_extensionless_fallback(self):
        manifest, base = self.hls_server()
        w = self.w
        errors = []
        w.engine.error.connect(errors.append)
        w.s["reconnect"] = False
        for src in (str(manifest), base + "station.m3u8?channel=1", base + "listen"):
            with self.subTest(source=src):
                w.add([src], True, replace=True)
                wait_for(lambda: errors or w.engine.position > 0.12)
                self.assertFalse(errors)
                self.assertEqual(w.queue, [src])
                self.assertGreater(w.engine.duration, 4)
                if w.engine.network:
                    self.assertFalse(w.engine.network.hls_live)
                self.assertEqual(w.s["history"][0], src)
                w.cycle_stream("text")
                w.toggle()
                w.engine.seek(2)
                w.play()
                wait_for(lambda: w.engine.position > 2.1)
                w.engine.stop()
        w.add([DEMO], True, replace=True)
        wait_for(lambda: w.engine.position > 0.1)
        self.assertFalse(w.engine.current.adaptive)

    @unittest.skipUnless(
        Gst.ElementFactory.find("hlsdemux2") and Gst.ElementFactory.find("playbin3"),
        "Adaptive HLS plugin is unavailable",
    )
    def test_live_hls_recovers_after_a_failed_playlist_refresh(self):
        import threading

        outage = threading.Event()
        _, base = self.hls_server(outage)
        url = base + "station.m3u8?channel=1"
        w = self.w
        # Turn retries on after startup. This exercises the player's recovery
        # path even if the demuxer can handle short outages internally.
        w.s["reconnect"] = False
        with patch.object(w, "error") as warning:
            w.add([url], True, replace=True)
            wait_for(lambda: w.engine.position > 0.1 and w.engine.network.hls_live)
            first = w.engine.current
            w.option("reconnect", True)
            outage.set()
            wait_for(lambda: w.engine.current is None, 10000)
            outage.clear()
            self.assertIsNotNone(w.engine.network)
            self.assertEqual(w.engine.network.attempts, 1)
            wait_for(lambda: w.engine.position > 0.1)
            self.assertIsNot(w.engine.current, first)
            self.assertEqual(w.queue, [url])
            self.assertEqual(w.s["history"], [url])
            warning.assert_not_called()
            w.engine.stop()

    def stop_during_reconnect(self, requests):
        w = self.w
        wait_for(lambda: "RECONNECTING" in w.status.full, 10000)
        self.assertTrue(w.engine.network.ever_started)
        self.assertIsNone(w.engine.current)
        self.assertTrue(requests)
        before = list(requests)
        w.run_key("V")
        QTest.qWait(450)  # Past the next connection deadline.
        self.assertEqual(requests, before)
        self.assertIsNone(w.engine.network)
        self.assertIsNone(w.engine.current)
        self.assertFalse(w.engine.timer.isActive())
        self.assertEqual(w.engine.state, "Stopped")

    @unittest.skipUnless(
        Gst.ElementFactory.find("hlsdemux2") and Gst.ElementFactory.find("playbin3"),
        "Adaptive HLS plugin is unavailable",
    )
    def test_stop_cancels_reconnect_after_live_hls_outage(self):
        import threading

        outage = threading.Event()
        requests = []
        _, base = self.hls_server(outage, requests)
        w = self.w
        w.s["reconnect"] = False
        with patch.object(StreamSession, "delays", (0.25,)), patch.object(w, "error") as warning:
            w.add([base + "station.m3u8"], True, replace=True)
            wait_for(lambda: w.engine.position > 0.1 and w.engine.network.hls_live)
            w.option("reconnect", True)
            outage.set()
            self.stop_during_reconnect(requests)
            warning.assert_not_called()

    def radio(self, *answers):
        import threading
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        # A local, finite stream without ID3 metadata or an MP3 duration header.
        audio = subprocess.check_output(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-i",
                DEMO,
                "-t",
                "4",
                "-map_metadata",
                "-1",
                "-c:a",
                "copy",
                "-id3v2_version",
                "0",
                "-write_xing",
                "0",
                "-f",
                "mp3",
                "pipe:1",
            ]
        )
        requests = []
        close = threading.Event()

        class Station(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                reply = answers[min(len(requests), len(answers) - 1)]
                requests.append(self.headers.get("Icy-MetaData"))
                if isinstance(reply, int):
                    self.send_error(reply)
                    return
                if reply == "disconnect":
                    return
                if reply == "stall":
                    close.wait(8)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "audio/mpeg")
                interval = 8192
                if reply == "file":
                    self.send_header("Content-Length", str(interval * 2))
                else:
                    self.send_header("Icy-Name", "Radio LinxAmp")
                    self.send_header("Icy-Genre", "Test")
                    self.send_header("Icy-MetaInt", str(interval))
                self.end_headers()
                try:
                    if reply == "file":
                        self.wfile.write(audio[: interval * 2])
                        return
                    for i in range(2 if reply == "drop" else 7):
                        self.wfile.write(audio[i * interval : (i + 1) * interval])
                        if reply == "title-break":
                            title = (
                                "Artist – Piesă" if i < 2 else "" if i < 4 else "Gazda — Program"
                            )
                        else:
                            title = "Artista - Țară în soare" if i < 2 else "Artista - Next track"
                        tag = f"StreamTitle='{title}';StreamUrl='';".encode()
                        size = (len(tag) + 15) // 16
                        self.wfile.write(bytes([size]) + tag.ljust(16 * size, b"\x00"))
                        self.wfile.flush()
                    if reply in ("live", "title-break"):
                        close.wait(8)
                except ConnectionError:
                    pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Station)
        thread = threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.addCleanup(close.set)
        return f"http://127.0.0.1:{server.server_port}/listen", requests

    def test_radio_metadata_and_artist_changes(self):
        w = self.w
        url, requests = self.radio("live")
        titles = []
        w.engine.stream.connect(lambda: titles.append(w.now_info()["title"]))
        w.add([url], True)
        wait_for(lambda: w.title.full == "Țară în soare")
        self.assertEqual(w.info()["title"], "Radio LinxAmp")
        self.assertEqual(w.now_info()["artist"], "Artista")
        self.assertEqual(w.now_info()["genre"], "Test")
        self.assertEqual(w.now_info()["album"], "Radio LinxAmp")
        self.assertIn("Radio LinxAmp", w.artist.full)
        self.assertFalse(w.seek.isEnabled())
        self.assertEqual(w.table.model().index(1, 1).data(), "Radio LinxAmp")
        wait_for(lambda: w.title.full == "Next track")
        self.assertEqual(titles.count("Țară în soare"), 1)
        self.assertEqual(titles.count("Next track"), 1)
        self.assertEqual(requests, ["1"])
        w.engine.stop()
        self.assertEqual(w.title.full, "Radio LinxAmp")
        w.step(-1, keep=True)
        self.assertEqual(w.title.full, "Midnight Circuit")

    def test_radio_clears_an_empty_icy_title_until_the_next_program(self):
        w = self.w
        url, requests = self.radio("title-break")
        w.add([url], True)
        wait_for(lambda: w.title.full == "Piesă")
        self.assertEqual(w.now_info()["artist"], "Artist")
        wait_for(lambda: w.title.full == "Radio LinxAmp")
        self.assertFalse(w.now_info()["artist"])
        wait_for(lambda: w.title.full == "Program")
        self.assertEqual(w.now_info()["artist"], "Gazda")
        self.assertEqual(w.info()["title"], "Radio LinxAmp")
        self.assertEqual(requests, ["1"])

    def test_radio_reconnects_keep_one_play_count_and_respect_privacy(self):
        w = self.w
        w.s.update(count_seconds=1, count_percent=0)
        url, requests = self.radio("drop", "drop", "drop", "live")
        with patch.object(StreamSession, "delays", (0.12, 0.12, 0.12)):
            w.add([url], True, replace=True)
            wait_for(lambda: len(requests) == 4 and w.engine.position > 1.2, 9000)
        self.assertEqual(w.s["history"], [url])
        self.assertEqual(w.s["statistics"][url]["plays"], 1)
        w.engine.stop()
        w.option("remember_streams", False)
        second, _ = self.radio("live")
        w.add([second], True, replace=True)
        wait_for(lambda: w.engine.position > 1.2)
        self.assertEqual(w.s["history"], [url])
        self.assertNotIn(second, w.s["statistics"])

    def test_stream_retry_pause_stop_and_recovery(self):
        w = self.w
        url, requests = self.radio(503, "drop", "live")
        errors = []
        with (
            patch.object(StreamSession, "delays", (0.18, 0.18, 0.18)),
            patch.object(w, "error", side_effect=errors.append),
        ):
            w.add([url], True)
            wait_for(lambda: "RECONNECTING" in w.status.full)
            self.assertIn("1/3", w.status.full)
            w.toggle()
            self.assertEqual(w.engine.state, "Paused")
            self.assertFalse(w.engine.timer.isActive())
            QTest.qWait(240)
            self.assertEqual(len(requests), 1)
            w.play()
            wait_for(lambda: "2/3" in w.status.full)
            wait_for(lambda: w.title.full == "Next track")
            self.assertEqual(w.queue, [DEMO, url])
            self.assertEqual(w.s["history"], [url])
            self.assertEqual(len(requests), 3)
            self.assertEqual(errors, [])
            self.assertEqual(w.engine.network.attempts, 2)
            w.engine.stop()
            self.assertIsNone(w.engine.network)

    def test_stalled_stream_recovers_without_counting_pause_time(self):
        w = self.w
        url, requests = self.radio("stall", "live")
        with (
            patch.object(StreamSession, "idle_timeout", 0.35),
            patch.object(StreamSession, "delays", (0.05,)),
            patch.object(w, "error") as warning,
        ):
            w.add([url], True)
            wait_for(lambda: bool(requests))
            w.toggle()
            QTest.qWait(450)
            self.assertEqual(w.engine.state, "Paused")
            w.play()
            QTest.qWait(100)
            self.assertIsNotNone(w.engine.current)
            self.assertEqual(len(requests), 1)
            wait_for(lambda: w.engine.position > 0.1)
            self.assertEqual(len(requests), 2)
            warning.assert_not_called()
            w.engine.stop()

    def test_disconnect_before_response_headers_retries_once(self):
        w = self.w
        url, requests = self.radio("disconnect", "live")
        with (
            patch.object(StreamSession, "delays", (0.08,)),
            patch.object(w, "error") as warning,
        ):
            w.add([url], True)
            wait_for(lambda: w.engine.position > 0.1)
            self.assertEqual(len(requests), 2)
            self.assertEqual(w.s["history"], [url])
            warning.assert_not_called()
            w.engine.stop()

    def test_live_station_stall_retries_without_skipping_started_audio(self):
        w = self.w
        url, requests = self.radio("live", 404)
        w.s["station_names"][url] = "Radio Test"
        w.queue[:] = [DEMO, url, DEMO]
        with (
            patch.object(StreamSession, "idle_timeout", 0.4),
            patch.object(StreamSession, "delays", (0.05,)),
            patch.object(w, "error") as warning,
        ):
            w.finish()
            wait_for(lambda: w.engine.position > 0.1)
            wait_for(lambda: warning.called, 6000)
            self.assertIn("HTTP 404", warning.call_args.args[0])
        self.assertEqual(len(requests), 2)
        self.assertEqual(w.index, 1)
        self.assertEqual(w.s["history"], [url])
        self.assertEqual(w.engine.state, "Stopped")

    def test_manual_station_timeout_stops_without_changing_queue(self):
        w = self.w
        url, requests = self.radio("stall")
        w.s["station_names"][url] = "Radio Test"
        w.s["reconnect"] = False
        w.queue[:] = [url, DEMO]
        with (
            patch.object(StreamSession, "idle_timeout", 0.25),
            patch.object(w, "error") as warning,
        ):
            w.start(0)
            wait_for(lambda: warning.called)
            warning.assert_called_once_with(w.t("Stream timed out"))
        self.assertEqual(len(requests), 1)
        self.assertEqual(w.index, 0)
        self.assertEqual(w.queue, [url, DEMO])
        self.assertFalse(w.engine.timer.isActive())

    def test_automatic_station_failure_after_retry_advances_once(self):
        w = self.w
        url, requests = self.radio(503, 404)
        w.s["station_names"][url] = "Radio Test"
        w.queue[:] = [DEMO, url, DEMO]
        with (
            patch.object(StreamSession, "delays", (0.05,)),
            patch.object(w, "error") as warning,
        ):
            w.finish()
            wait_for(lambda: w.index == 2 and w.engine.position > 0.1)
            warning.assert_not_called()
        self.assertEqual(len(requests), 2)
        self.assertEqual(w.s["history"], [DEMO])
        self.assertEqual(w.failed_starts, 0)
        self.assertEqual(w.queue, [DEMO, url, DEMO])

    def test_automatic_station_failures_stop_after_three(self):
        w = self.w
        url, requests = self.radio(404)
        w.s["station_names"][url] = "Radio Test"
        w.queue[:] = [DEMO] + [url] * 6
        with patch.object(w, "error") as warning:
            w.finish()
            wait_for(lambda: warning.called)
            self.assertIn("Radio Test · HTTP 404", warning.call_args.args[0])
        self.assertEqual(w.index, 3)
        self.assertEqual(len(requests), 3)
        self.assertEqual(w.engine.state, "Stopped")
        self.assertFalse(w.s["history"])

    def test_stop_cancels_reconnect_after_icy_disconnect(self):
        w = self.w
        url, requests = self.radio("drop", "live")
        with patch.object(StreamSession, "delays", (0.25,)), patch.object(w, "error") as warning:
            w.add([url], True, replace=True)
            self.stop_during_reconnect(requests)
            self.assertEqual(len(requests), 1)
            warning.assert_not_called()

    def test_stop_cancels_pending_or_stalled_stream(self):
        w = self.w
        url, requests = self.radio(503)
        with patch.object(StreamSession, "delays", (0.15,)):
            w.add([url], True)
            wait_for(lambda: "RECONNECTING" in w.status.full)
            w.engine.stop()
            QTest.qWait(240)
            self.assertEqual(len(requests), 1)
            self.assertFalse(w.engine.timer.isActive())
        url, requests = self.radio("stall")
        w.add([url], True)
        wait_for(lambda: "BUFFERING" in w.status.full)
        w.engine.stop()
        self.assertEqual(requests, ["1"])
        self.assertEqual(w.engine.state, "Stopped")

    def test_http_errors_and_bounded_retries(self):
        w = self.w
        for status, enabled, total in ((404, True, 1), (503, False, 1), (503, True, 4)):
            with self.subTest(status=status, enabled=enabled):
                url, requests = self.radio(status)
                errors = []
                w.option("reconnect", enabled)
                with (
                    patch.object(StreamSession, "delays", (0.04, 0.04, 0.04)),
                    patch.object(w, "error", side_effect=errors.append),
                ):
                    w.add([url], True)
                    wait_for(lambda errors=errors: bool(errors))
                self.assertEqual(len(errors), 1)
                self.assertIn(f"HTTP {status}", errors[0])
                self.assertEqual(len(requests), total)
                self.assertEqual(w.engine.state, "Stopped")

    def test_regular_http_eos_and_stop_after_radio_do_not_reconnect(self):
        w = self.w
        for answer in ("file", "drop"):
            with self.subTest(answer=answer):
                url, requests = self.radio(answer)
                w.add([url], True)
                wait_for(lambda: w.engine.position > 0.1)
                if answer == "drop":
                    w.stop_later()
                wait_for(lambda: w.engine.state == "Stopped")
                self.assertEqual(len(requests), 1)
                self.assertFalse(w.stop_after)
                self.assertIsNone(w.engine.network)


if __name__ == "__main__":
    unittest.main()
