"""Check the local Arch recipe without a pacman installation or a real profile."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import install_deps
import launcher

ROOT = Path(__file__).resolve().parent


class TestArchPackage(unittest.TestCase):
    def recipe(self, script):
        directory = tempfile.TemporaryDirectory(prefix="arch package ")
        self.addCleanup(directory.cleanup)
        home = Path(directory.name)
        env = {"HOME": str(home), "PATH": os.environ["PATH"], "LC_ALL": "C.UTF-8"}
        return subprocess.check_output(
            [
                "bash",
                "-eu",
                "-c",
                'startdir=$PWD; pkgdir="$HOME/pkg"; source ./PKGBUILD\n' + script,
            ],
            cwd=ROOT / "packaging/arch",
            env=env,
            text=True,
        ).splitlines()

    def test_release_and_dependencies_match_the_local_player(self):
        lines = self.recipe(
            """
            [[ -z ${install-} && -z ${source-} ]]
            printf '%s\\n' "$pkgname-$pkgver-$pkgrel-$arch" "${depends[@]}" "${optdepends[@]%%:*}"
            """
        )
        self.assertEqual(lines[0], f"linxamp-{launcher.VERSION}-1-any")
        declared = {line.partition(">=")[0] for line in lines[1:]}
        index = install_deps.TOOLS.index("pacman")
        expected = set()
        for choices in install_deps.PACKAGES.values():
            expected.update(choices[index].split())
        self.assertFalse(expected - declared)

    def test_pacman_can_replace_linuxwinamp(self):
        self.assertEqual(
            self.recipe('printf "%s\\n" "${provides[@]}" "${conflicts[@]}" "${replaces[@]}"'),
            [f"linuxwinamp={launcher.VERSION}", "linuxwinamp", "linuxwinamp"],
        )

    @unittest.skipUnless(shutil.which("desktop-file-validate"), "needs desktop-file-utils")
    def test_staged_tree_has_no_associations_or_checkout_artifacts(self):
        [folder] = self.recipe('package; printf "%s\\n" "$pkgdir"')
        root = Path(folder)
        app = root / "usr/share/linxamp"
        self.assertTrue(os.access(root / "usr/bin/linxamp", os.X_OK))
        for name in ("linxamp.py", "linuxwinamp.py", "profiles.py", "linxamp.svg"):
            self.assertTrue((app / name).is_file(), name)
        self.assertTrue((root / "usr/bin/linuxwinamp").samefile(root / "usr/bin/linxamp"))
        self.assertTrue((root / "usr/share/linuxwinamp/demo.mp3").samefile(app / "demo.mp3"))
        for name in ("lw", "unda"):
            self.assertFalse((root / "usr/bin" / name).is_symlink())
        legacy = (root / "usr/share/applications/linuxwinamp.desktop").read_text()
        self.assertEqual(legacy, launcher.desktop_entry("/usr/bin/linxamp", legacy=True))
        self.assertIn("NoDisplay=true", legacy)
        self.assertNotIn("MimeType=", legacy)
        entry = (root / "usr/share/applications/linxamp.desktop").read_text()
        self.assertEqual(entry, launcher.desktop_entry("/usr/bin/linxamp"))
        self.assertNotIn("MimeType=", entry)
        for file in root.rglob("*"):
            parts = file.relative_to(root).parts
            self.assertEqual(parts[0], "usr")
            self.assertFalse({".build", ".git", "__pycache__", "vendor"} & set(parts))
            self.assertFalse(file.name.startswith("test_") or file.suffix == ".pyc")
            self.assertNotEqual(file.name, "mimeapps.list")
        licenses = root / "usr/share/licenses/linxamp"
        for component in ("icons", "modern_art"):
            self.assertEqual(
                (licenses / ("LICENSE." + component)).read_bytes(),
                (ROOT / component / "LICENSE").read_bytes(),
            )
        self.assertTrue((licenses / "NOTICE").is_file())
