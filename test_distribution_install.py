"""Repository-only installation plans and read-only package status."""

import io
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
            result = subprocess.CompletedProcess(command, 0, "linuxwinamp 0.5.0-1\n")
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
                launcher.installation_status(Path(home) / "linuxwinamp.py", Path(home))
                run.assert_called_once_with(
                    [*command, "linuxwinamp"], capture_output=True, text=True, check=False
                )
            self.assertIn("linuxwinamp 0.5.0-1", output.getvalue())
