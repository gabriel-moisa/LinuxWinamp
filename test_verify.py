"""A clean process exit is insufficient evidence of complete playback."""

import asyncio
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from verify import (
    MIXED_FORMATS,
    check_package,
    check_playback,
    check_suite,
    desktop_checks,
    playback_checks,
    run,
)


class TestVerification(unittest.TestCase):
    def test_quick_keeps_the_same_scenarios_and_view_changes(self):
        for skin in (None, Path("sample.wsz")):
            full = list(playback_checks(skin))
            quick = list(playback_checks(skin, quick=True))
            self.assertEqual(len(full), 7 if skin else 6)
            for original, reduced in zip(full, quick, strict=True):
                name, seconds, options = original
                short_name, duration, short_options = reduced
                self.assertEqual(name, short_name)
                self.assertEqual(seconds, 600 if "--mixed" in options else 120)
                self.assertEqual(duration, 120)
                if "--cycle-ui" in options:
                    index = options.index("--cycle-ui") + 1
                    self.assertEqual(seconds // int(options[index]), 30)
                    self.assertEqual(duration // int(short_options[index]), 30)
                    options = [*options[:index], "4", *options[index + 1 :]]
                self.assertEqual(short_options, options)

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
            {"tracks": 2.5},
            {"seconds": float("nan")},
            {"seconds": float("inf")},
            {"seconds": "120"},
            {"position": True},
            {"position": -2},
            {"position": "0"},
            {"position": float("nan")},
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
            {"formats": dict.fromkeys(MIXED_FORMATS)},
            {"view_changes": 29},
            {"view_changes": float("nan")},
            {"pauses": 0},
            {"pauses": -1},
            {"seeks": 0},
            {"seeks": True},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                check_playback(json.dumps(record | change), 600, options)
        with self.assertRaisesRegex(ValueError, "hidden"):
            check_playback(
                json.dumps(record | {"view": "normal"}), 600, ["--mixed", "--background"]
            )
        check_playback(json.dumps(record | {"view": "hidden"}), 600, ["--mixed", "--background"])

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
            "titles": 14,
            "title_resets": 2,
        }
        check_playback(json.dumps(record), 120, ["--icy"])
        check_playback(json.dumps(record | {"disconnects": 0}), 120, ["--hls"])
        with self.assertRaises(ValueError):
            check_playback(json.dumps(record | {"responses": 2}), 120, ["--icy"])
        with self.assertRaises(ValueError):
            check_playback(json.dumps(record | {"http_503": 0}), 120, ["--hls"])
        for key in ("titles", "title_resets", "disconnects", "http_503", "responses"):
            for value in (0, -1, "1", True):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    check_playback(json.dumps(record | {key: value}), 120, ["--icy"])

    def test_empty_or_skipped_suite(self):
        log = "Ran 10 tests in 0.3s\n\nOK"
        check_suite(log + "\n")
        for bad in (
            "",
            "OK",
            log.replace("10", "0"),
            log + " (skipped=1)",
            log + "\n" + log + " (skipped=1)",
        ):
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

    def test_report_records_duration_and_reason_without_command_or_log_output(self):
        async def sample(folder):
            def child(name, script, **kwargs):
                return run(folder, name, [sys.executable, "-c", script], **kwargs)

            return await asyncio.gather(
                child("completed", "print('private URL')"),
                child("failed", "raise SystemExit(2)"),
                child("short", "print('private URL')", validate=check_suite),
                child("slow", "import time; time.sleep(10)", timeout=0.25),
            )

        with tempfile.TemporaryDirectory() as temp, redirect_stdout(io.StringIO()) as output:
            folder = Path(temp)
            self.assertEqual(asyncio.run(sample(folder)), [True, False, False, False])
            report = (folder / "results.jsonl").read_text()
            self.assertNotIn("private URL", report + output.getvalue())
            checks = [json.loads(row) for row in report.splitlines()]
            self.assertEqual(len(checks), 4)
            by_name = {row["name"]: row for row in checks}
            self.assertEqual(by_name["completed"]["status"], "PASS")
            self.assertEqual(by_name["completed"]["reason"], "")
            self.assertIn("exit 2", by_name["failed"]["reason"])
            self.assertIn("unit test", by_name["short"]["reason"])
            self.assertIn("timeout", by_name["slow"]["reason"])
            self.assertGreaterEqual(by_name["slow"]["seconds"], 0.24)
            for row in checks:
                self.assertGreaterEqual(row["seconds"], 0)
                self.assertTrue((folder / row["log"]).is_file())
                if row["name"] != "completed":
                    self.assertEqual(row["status"], "FAIL")

    def test_missing_executable_and_unwritable_report_fail(self):
        with tempfile.TemporaryDirectory() as temp, redirect_stdout(io.StringIO()) as output:
            folder = Path(temp)
            self.assertFalse(asyncio.run(run(folder, "missing", [folder / "missing-file"])))
            path = folder / "results.jsonl"
            row = json.loads(path.read_text())
            self.assertTrue(row["reason"])
            self.assertNotIn(str(folder), row["reason"])
            path.unlink()
            path.mkdir()
            self.assertFalse(asyncio.run(run(folder, "ok", [sys.executable, "-c", "pass"])))
            self.assertIn("FAIL saving results", output.getvalue())

    def test_optional_desktop_checks_and_failed_build(self):
        folder = Path("test")
        skin = Path("classic skin.wsz")
        with patch("verify.run", return_value=True) as launch:
            self.assertTrue(asyncio.run(desktop_checks(folder, False, None)))
            names = [call.args[1] for call in launch.await_args_list]
            self.assertNotIn("xfce", names)
            self.assertNotIn("pipewire", names)
            self.assertIn("deb", names)

        async def sample(folder, name, command, **options):
            return name != "build"

        with patch("verify.run", side_effect=sample) as launch:
            self.assertFalse(asyncio.run(desktop_checks(folder, True, skin, pipewire=True)))
            commands = {call.args[1]: call.args[2] for call in launch.await_args_list}
            self.assertEqual(commands["xfce"], ["./test-xfce.sh", skin])
            self.assertEqual(commands["pipewire"], ["./test-pipewire.sh"])
            self.assertIn("build", commands)
            self.assertNotIn("deb", commands)
