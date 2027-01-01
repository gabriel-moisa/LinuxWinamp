"""Repository-only installation plans and read-only package status."""

import io
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import install_deps as setup
import launcher


class TestLinuxPackages(unittest.TestCase):
    def test_derivatives_and_id_like(self):
        for tool, names in (
            ("pacman", ("cachyos", "CachyOS", "arch", "manjaro", "endeavouros", "garuda")),
            ("apt-get", ("ubuntu", "linuxmint", "pop", "debian", "zorin", "neon")),
            ("dnf", ("fedora",)),
            ("zypper", ("opensuse-tumbleweed",)),
        ):
            for distro in names:
                with self.subTest(distro=distro):
                    self.assertEqual(setup.manager({"ID": distro}), tool)
                    self.assertEqual(setup.manager({"ID_LIKE": "other " + distro}), tool)
            with patch.object(setup, "apt_svg_plugins", return_value=True):
                plan = setup.command(tool, set(setup.PACKAGES))
            self.assertEqual(len(plan), len(set(plan)))
            self.assertIn("desktop-file-utils", plan)
            self.assertNotIn("sudo", plan)
        self.assertEqual(setup.manager({"ID": "cachyos", "ID_LIKE": "debian"}), "pacman")

    def test_no_mutating_package_plan_on_immutable_editions(self):
        for release in (
            {"ID": "steamos", "ID_LIKE": "arch"},
            {"ID": "bazzite", "ID_LIKE": "fedora"},
            {"ID": "fedora", "VARIANT_ID": "kinoite"},
            {"ID": "fedora", "VARIANT_ID": "silverblue"},
            {"ID": "opensuse-microos", "ID_LIKE": "opensuse-tumbleweed"},
            {"ID": "opensuse-aeon", "ID_LIKE": "opensuse-tumbleweed"},
            {"ID": "opensuse-leap", "ID_LIKE": "suse opensuse"},
        ):
            self.assertIsNone(setup.manager(release))
            self.assertEqual(setup.command(setup.manager(release), {"qt"}), [])

    def test_cachyos_dry_run_does_not_sync_upgrade_or_install(self):
        output = io.StringIO()
        with (
            patch("sys.argv", ["install_deps.py", "--dry-run"]),
            patch("install_deps.platform.freedesktop_os_release", return_value={"ID": "cachyos"}),
            patch("install_deps.inspect", return_value={"qt", "svg", "wayland", "pipewire"}),
            patch("install_deps.Path.exists", return_value=False),
            patch("install_deps.subprocess.run") as run,
            redirect_stdout(output),
        ):
            self.assertEqual(setup.main(), 0)
            run.assert_not_called()
        self.assertEqual(
            output.getvalue().splitlines()[-1],
            "Packages: pacman -S --needed gst-plugin-pipewire python-pyqt6 qt6-base qt6-svg qt6-wayland",
        )

    def test_tumbleweed_qt_plugins_and_system_python(self):
        plan = setup.command(
            "zypper", {"qt", "svg", "svg-icons", "xcb", "wayland", "gi", "gst", "dbus", "mutagen"}
        )
        self.assertEqual(plan[:3], ["zypper", "install", "--no-recommends"])
        self.assertCountEqual(
            plan[3:],
            [
                "python3-PyQt6",
                "libQt6Svg6",
                "libQt6Gui6",
                "qt6-wayland",
                "python3-gobject",
                "typelib-1_0-Gst-1_0",
                "python3-dbus-python",
                "python3-mutagen",
            ],
        )

    def test_status_uses_installed_package_tools_without_installing(self):
        for command in (["pacman", "-Q"], ["rpm", "-q"]):
            result = subprocess.CompletedProcess(command, 0, "linxamp 0.5.0-1\n")
            output = io.StringIO()
            with (
                tempfile.TemporaryDirectory() as home,
                patch("launcher.running_build", return_value="offline"),
                patch("gnome_click.status", return_value=""),
                patch(
                    "launcher.shutil.which", side_effect=lambda name, tool=command[0]: name == tool
                ),
                patch("launcher.subprocess.run", return_value=result) as run,
                redirect_stdout(output),
            ):
                launcher.installation_status(Path(home) / "linxamp.py", Path(home))
                run.assert_called_once_with(
                    [*command, "linxamp"], capture_output=True, text=True, check=False
                )
            self.assertIn("linxamp 0.5.0-1", output.getvalue())


class TestShortcutUpgrade(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Muzică 100% ")
        self.addCleanup(temp.cleanup)
        home = Path(temp.name)
        self.data = home / "my data"
        self.entry = launcher.menu_entry(self.data)
        self.legacy = self.entry.with_name("linuxwinamp.desktop")
        self.bin = home / ".local/bin"
        self.source = home / "checkout/linxamp.py"
        self.old = self.source.with_name("linuxwinamp.py")
        for path in (self.bin, self.entry.parent, self.source.parent):
            path.mkdir(parents=True)
        self.source.touch(mode=0o755)
        self.old.touch(mode=0o755)
        self.source.with_suffix(".svg").write_text("<svg/>")
        self.enterContext(patch.dict("os.environ", HOME=str(home), XDG_DATA_HOME=str(self.data)))
        self.enterContext(
            patch.object(setup, "__file__", str(self.source.with_name("install_deps.py")))
        )
        self.enterContext(patch("install_deps.subprocess.run"))
        (self.bin / "linuxwinamp").symlink_to(self.old)
        self.legacy.write_text(
            launcher.desktop_entry(str(self.old))
            .replace("Name=LinxAmp", "Name=LinuxWinamp")
            .replace("Icon=linxamp-bolt", "Icon=linuxwinamp-bolt")
            .replace("StartupWMClass=linxamp", "StartupWMClass=linuxwinamp")
        )

    def test_upgrade_shortcuts_from_previous_checkout_is_idempotent(self):
        (self.bin / "lw").symlink_to(self.old)
        (self.bin / "unda").symlink_to(self.source.with_name("unda.py"))
        for _ in range(2):
            setup.upgrade_launchers()
            self.assertEqual(self.entry.read_text(), launcher.desktop_entry(str(self.source)))
            self.assertEqual(
                self.legacy.read_text(), launcher.desktop_entry(str(self.source), legacy=True)
            )
            for name in ("linxamp", "linuxwinamp", "lw", "unda"):
                self.assertEqual((self.bin / name).readlink(), self.source)

    @patch("install_deps.desktop_name", return_value="gnome")
    def test_stale_icon_cache_repaired_on_install_and_first_launch(self, _desktop):
        theme = self.data / "icons/hicolor"
        theme.mkdir(parents=True)
        cache = theme / "icon-theme.cache"
        cache.touch()
        with patch("install_deps.shutil.which", return_value=True):
            setup.register(self.source, self.data, self.bin)
            command = ["gtk-update-icon-cache", "-qft", str(theme)]
            setup.subprocess.run.assert_any_call(command, check=False)
            setup.subprocess.run.reset_mock()
            for path in (cache, theme):
                os.utime(path, (1, 1))
            setup.upgrade_launchers()
            setup.upgrade_launchers()
            setup.subprocess.run.assert_called_once_with(command, check=False)

    def test_plasma_refreshes_icons_on_install_and_repair_only(self):
        with (
            patch("install_deps.desktop_name", return_value="kde"),
            patch.dict(os.environ, DBUS_SESSION_BUS_ADDRESS="unix:path=/test"),
            patch("install_deps.shutil.which", return_value=True),
        ):
            signal = [
                "dbus-send",
                "--session",
                "--type=signal",
                "/KIconLoader",
                "org.kde.KIconLoader.iconChanged",
                "int32:0",
            ]
            setup.register(self.source, self.data, self.bin)
            setup.subprocess.run.assert_any_call(signal, check=False)
            setup.subprocess.run.reset_mock()
            (self.data / "icons/hicolor/scalable/apps/linxamp-bolt.svg").unlink()
            setup.upgrade_launchers()
            setup.upgrade_launchers()
            setup.subprocess.run.assert_called_once_with(signal, check=False)

    def test_restore_missing_launcher_icons_without_gtk_cache(self):
        setup.register(self.source, self.data, self.bin)
        icons = self.data / "icons/hicolor/scalable/apps"
        bolt = icons / "linxamp-bolt.svg"
        app = icons / "linxamp.svg"
        bolt.unlink()
        app.write_text("custom")
        setup.upgrade_launchers()
        self.assertEqual(bolt.read_text(), "<svg/>")
        self.assertEqual(app.read_text(), "custom")
        app.unlink()
        setup.upgrade_launchers()
        self.assertEqual(app.read_text(), "<svg/>")
        bolt.unlink()
        self.entry.write_text(self.entry.read_text() + "# customized\n")
        setup.upgrade_launchers()
        self.assertFalse(bolt.exists())

    def test_custom_legacy_desktop_entry_preserves_existing_shortcuts(self):
        custom = self.legacy.read_text() + "# chosen options\n"
        self.legacy.write_text(custom)
        setup.upgrade_launchers()
        with self.assertRaisesRegex(SystemExit, "desktop entry"):
            setup.register(self.source, self.data, self.bin)
        self.assertEqual(self.legacy.read_text(), custom)
        self.assertFalse(self.entry.exists())
        self.assertEqual((self.bin / "linuxwinamp").readlink(), self.old)

    def test_unrelated_aliases_are_never_replaced(self):
        link = self.bin / "unda"
        target = self.bin / "another checkout/linxamp.py"
        link.symlink_to(target)
        (self.bin / "lw").write_text("private command")
        setup.register(self.source, self.data, self.bin)
        self.assertEqual(link.readlink(), target)
        self.assertEqual((self.bin / "lw").read_text(), "private command")

    def test_checking_source_does_not_replace_system_or_create_shortcuts(self):
        (self.bin / "linuxwinamp").unlink()
        (self.bin / "linuxwinamp").symlink_to("/usr/bin/linuxwinamp")
        setup.upgrade_launchers()
        self.assertFalse(self.entry.exists())
        self.assertFalse((self.bin / "linxamp").is_symlink())
