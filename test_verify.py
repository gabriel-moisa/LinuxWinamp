"""A clean process exit is insufficient evidence of complete playback."""

import asyncio
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from verify import MIXED_FORMATS, check_package, check_playback, check_suite, run


class TestVerification(unittest.TestCase):
    def test_incomplete_or_failed_playback(self):
        record = {
            "done": True,
            "seconds": 120,
            "errors": [],
            "state": "Playing",
            "position": 3,
            "tracks": 4,
        }
        line = json.dumps(record)
        check_playback("Qt warning\n" + line + "\nQt warning", 120, [])
        for change in (
            {"seconds": 119},
            {"done": False},
            {"errors": ["stalled"]},
            {"tracks": 1},
            {"state": "Stopped"},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                check_playback(line + "\n" + json.dumps(record | change), 120, [])
        for malformed in ("", "Qt warning", line + "\n{"):
            with self.assertRaises(ValueError):
                check_playback(malformed, 120, [])

    def test_real_format_coverage_and_view_changes(self):
        record = {
            "done": True,
            "seconds": 600,
            "errors": [],
            "formats": MIXED_FORMATS,
            "tracks": 150,
            "pauses": 50,
            "seeks": 60,
            "view_changes": 30,
        }
        options = ["--mixed", "--cycle-ui", "20"]
        check_playback(json.dumps(record), 600, options)
        for change in (
            {"formats": MIXED_FORMATS[:-1]},
            {"view_changes": 29},
            {"pauses": 0},
            {"seeks": 0},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                check_playback(json.dumps(record | change), 600, options)

    def test_radio_outage_and_recovery(self):
        record = {
            "done": True,
            "seconds": 120,
            "errors": [],
            "position": 2,
            "state": "Playing",
            "http_503": 2,
            "disconnects": 2,
            "responses": 3,
            "recoveries": 0,
        }
        check_playback(json.dumps(record), 120, ["--icy"])
        check_playback(json.dumps(record | {"disconnects": 0}), 120, ["--hls"])
        with self.assertRaises(ValueError):
            check_playback(json.dumps(record | {"responses": 2}), 120, ["--icy"])
        with self.assertRaises(ValueError):
            check_playback(json.dumps(record | {"http_503": 0}), 120, ["--hls"])

    def test_empty_or_skipped_suite(self):
        log = "Ran 10 tests in 0.3s\n\nOK"
        check_suite(log + "\n")
        for bad in ("", "OK", log.replace("10", "0"), log + " (skipped=1)"):
            with self.assertRaises(ValueError):
                check_suite(bad)

    def test_wrong_package_name_or_contents(self):
        with tempfile.TemporaryDirectory() as folder:
            package = Path(folder) / "player.deb"
            package.touch()
            checksum = package.with_suffix(".deb.sha256")
            digest = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
            checksum.write_text(f"{digest}  other.deb\n")
            with self.assertRaises(ValueError):
                check_package(package)
            checksum.write_text(f"{digest}  player.deb\n")
            check_package(package)
            package.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                check_package(package)

    def test_timeout_and_child_failure_are_reported(self):
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(io.StringIO()):
            for script in ("raise SystemExit(2)", "import time; time.sleep(10)"):
                command = [sys.executable, "-c", script]
                self.assertFalse(asyncio.run(run(Path(folder), "child", command, timeout=0.25)))
