"""Startup release prompts and downloads with a local, offline release feed."""

import json
from unittest.mock import patch

from PyQt6.QtWidgets import QApplication, QCheckBox, QMessageBox

import startup_updates as updates
from languages import LANGS
from test_linxamp import WindowCase, wait_for


class TestStartupUpdates(WindowCase):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(updates.audio_output, "testing", return_value=False))
        self.enterContext(patch.object(updates, "ROOT", self.root))
        self.enterContext(patch.object(updates.launcher, "VERSION", "1.9.9"))
        self.feed = self.root / "release.json"
        self.feed.write_text('{"tag_name":"v1.10.0","draft":false,"prerelease":false}')
        self.enterContext(patch.object(updates, "LATEST", self.feed.as_uri()))
        self.updater = updates.StartupUpdates(self.w)

    def dialog(self):
        wait_for(lambda: isinstance(QApplication.activeModalWidget(), QMessageBox))
        box = QApplication.activeModalWidget()
        self.assertIs(box.defaultButton(), box.escapeButton())
        return box

    def accept(self):
        box = self.dialog()
        next(b for b in box.buttons() if b != box.defaultButton()).click()

    def test_manual_check_shows_plain_release_notes_without_opt_in(self):
        self.w.s.update(update_checks=False, update_prompt_seen=True)
        self.feed.write_text('{"tag_name":"v1.10.0","body":"<b>Changes</b>"}')
        with patch.object(self.updater, "install") as install:
            self.updater.manual()
            box = self.dialog()
            self.assertEqual(box.detailedText(), "<b>Changes</b>")
            box.defaultButton().click()
            self.assertFalse(self.w.s["update_checks"])
            install.assert_not_called()

    def test_prompts_and_settings_in_every_language(self):
        prompts = [
            (
                "Check for updates at startup?",
                "LinxAmp will contact GitHub for stable releases. You decide what to install.",
                "Enable checks",
                "No thanks",
            ),
            (
                "LinxAmp 1.9.9 → 1.10.0",
                "Open the release page on GitHub? Use your package manager to install it.",
                "Open release page",
                "Later",
            ),
            (
                "LinxAmp 1.9.9 → 1.10.0",
                "Install this release from GitHub? The new version starts next time.",
                "Install",
                "Later",
            ),
        ]
        setting = "Check for updates at startup"
        messages = {
            setting,
            prompts[0][0],
            *(text for prompt in prompts for text in prompt[1:]),
            "Installing update…",
            "Update failed.",
            "Update installed. Reopen LinxAmp to use it.",
            "Could not open the release page.",
        }
        checkout = self.root / "git"
        (checkout / ".git").mkdir(parents=True)
        (checkout / "update.py").touch()
        for code, (_, words) in LANGS.items():
            with self.subTest(code=code):
                for key in messages:
                    self.assertTrue(words[key].strip(), key)
                    if code != "en":
                        self.assertNotEqual(words[key], key)
                self.w.s.update(lang=code, update_checks=False, update_prompt_seen=False)
                self.w.build()
                with patch.object(self.w, "accept_dialog", return_value=False) as prefs:
                    self.w.preferences()
                    field = prefs.call_args.args[0].findChild(QCheckBox, "updateChecks")
                    self.assertEqual(field.text(), words[setting])
                for index, (title, detail, yes, no) in enumerate(prompts):
                    if index == 0:
                        self.updater.start()
                    else:
                        with patch.object(updates, "ROOT", self.root if index == 1 else checkout):
                            self.updater.offer("1.10.0")
                    box = self.dialog()
                    self.assertEqual(box.isRightToLeft(), code == "ar")
                    self.assertEqual(box.text(), words.get(title, title))
                    self.assertEqual(box.informativeText(), words[detail])
                    self.assertEqual(box.defaultButton().text(), words[no])
                    self.assertEqual({b.text() for b in box.buttons()}, {words[yes], words[no]})
                    self.assertTrue(all(b.isVisible() for b in box.buttons()))
                    self.assertLessEqual(box.width(), 800)
                    self.assertLessEqual(box.height(), 480)
                    box.reject()

    def test_declining_prevents_network_and_preferences_can_enable_checks(self):
        with patch.object(self.updater, "check") as check:
            self.updater.start()
            self.dialog().reject()
            self.updater.start()
            check.assert_not_called()
            self.assertFalse(self.w.s["update_checks"])
            self.assertTrue(self.w.s["update_prompt_seen"])

            def change(dialog, frame):
                dialog.findChild(QCheckBox, "updateChecks").setChecked(True)
                return True

            with patch.object(self.w, "accept_dialog", side_effect=change):
                self.w.preferences()
            self.updater.start()
            check.assert_called_once()

    def test_check_consent_does_not_authorize_installation(self):
        (self.root / ".git").mkdir()
        (self.root / "update.py").touch()
        with patch.object(self.updater, "install") as install:
            self.updater.start()
            self.accept()
            self.assertTrue(self.w.s["update_checks"])
            offer = self.dialog()
            self.assertIn("1.10.0", offer.text())
            offer.defaultButton().click()
            install.assert_not_called()

    def test_approved_update_runs_only_for_the_displayed_release(self):
        (self.root / ".git").mkdir()
        (self.root / "update.py").write_text(
            "import sys, pathlib\npathlib.Path('args').write_text(' '.join(sys.argv[1:]))"
        )
        self.w.s.update(update_checks=True, update_prompt_seen=True)
        with patch.object(self.w, "show_notice") as notice:
            self.updater.start()
            self.accept()
            wait_for(lambda: notice.call_count == 2)
            self.assertIn("installed", notice.call_args.args[0])
        self.assertEqual((self.root / "args").read_text(), "--release 1.10.0")

    def test_package_only_opens_the_release_page_on_request(self):
        self.w.s.update(update_checks=True, update_prompt_seen=True)
        with (
            patch.object(updates.QDesktopServices, "openUrl") as open_url,
            patch.object(self.updater, "install") as install,
        ):
            self.updater.start()
            self.dialog()
            open_url.assert_not_called()
            self.accept()
            self.assertEqual(open_url.call_args.args[0].toString(), updates.RELEASES + "1.10.0")
            install.assert_not_called()

    def test_offline_start_is_silent_and_does_not_disable_future_checks(self):
        self.feed.unlink()
        self.w.s.update(update_checks=True, update_prompt_seen=True)
        with patch.object(self.updater, "ask") as ask, patch.object(self.w, "error") as error:
            self.updater.start()
            done = []
            self.updater.network.finished.connect(lambda reply: done.append(True))
            wait_for(lambda: done)
            ask.assert_not_called()
            error.assert_not_called()
            self.assertTrue(self.w.s["update_checks"])

    def test_failed_install_reports_the_reason(self):
        (self.root / "update.py").write_text("raise SystemExit('Local edits found.')")
        with patch.object(self.w, "error") as error:
            self.updater.install("1.10.0")
            wait_for(lambda: error.called)
            self.assertIn("Local edits found.", error.call_args.args[0])

    def test_invalid_old_and_unpublished_releases_are_ignored(self):
        for info in (
            None,
            {},
            {"tag_name": "v1.9.9"},
            {"tag_name": "v1.8.1"},
            {"tag_name": "v2.0.0-rc"},
            {"tag_name": "v2.0.0", "prerelease": True},
            {"tag_name": "v2.0.0", "draft": True},
            {"tag_name": "v2.0.0;cmd"},
        ):
            self.assertIsNone(updates.newer_release(json.dumps(info)))
        self.assertIsNone(updates.newer_release(b"not JSON"))
