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
        self.assertEqual(lines[0], f"linuxwinamp-{launcher.VERSION}-1-any")
        declared = {line.partition(">=")[0] for line in lines[1:]}
        index = install_deps.TOOLS.index("pacman")
        expected = set()
        for choices in install_deps.PACKAGES.values():
            expected.update(choices[index].split())
        self.assertFalse(expected - declared)

    @unittest.skipUnless(shutil.which("desktop-file-validate"), "needs desktop-file-utils")
    def test_staged_tree_has_no_associations_or_checkout_artifacts(self):
        [folder] = self.recipe('package; printf "%s\\n" "$pkgdir"')
        root = Path(folder)
        app = root / "usr/share/linuxwinamp"
        self.assertTrue(os.access(root / "usr/bin/linuxwinamp", os.X_OK))
        self.assertTrue((app / "linuxwinamp.py").is_file())
        entry = (root / "usr/share/applications/linuxwinamp.desktop").read_text()
        self.assertEqual(entry, launcher.desktop_entry("/usr/bin/linuxwinamp"))
        self.assertNotIn("MimeType=", entry)
        for file in root.rglob("*"):
            parts = file.relative_to(root).parts
            self.assertEqual(parts[0], "usr")
            self.assertFalse({".build", ".git", "__pycache__", "vendor"} & set(parts))
            self.assertFalse(file.name.startswith("test_") or file.suffix == ".pyc")
            self.assertNotEqual(file.name, "mimeapps.list")
        licenses = root / "usr/share/licenses/linuxwinamp"
        for component in ("icons", "modern_art"):
            self.assertEqual(
                (licenses / ("LICENSE." + component)).read_bytes(),
                (ROOT / component / "LICENSE").read_bytes(),
            )
        self.assertTrue((licenses / "NOTICE").is_file())
