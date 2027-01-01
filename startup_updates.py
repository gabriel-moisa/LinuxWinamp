"""Opt-in stable release checks. Keep network and installation off the playback path."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryFile

from PyQt6.QtCore import QObject, Qt, QTimer, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QApplication, QMessageBox

import audio_output
import launcher
import portable_update

ROOT = Path(__file__).resolve().parent
LATEST = "https://api.github.com/repos/gabriel-moisa/LinxAmp/releases/latest"
RELEASES = "https://github.com/gabriel-moisa/LinxAmp/releases/tag/v"
LIMIT = 512 * 1024


def newer_release(data):
    try:
        info = json.loads(data)
    except (ValueError, RecursionError):
        return None
    if not isinstance(info, dict) or info.get("draft") or info.get("prerelease"):
        return None
    tag = info.get("tag_name")
    if not isinstance(tag, str) or not re.fullmatch(r"v[0-9]{1,9}\.[0-9]{1,9}\.[0-9]{1,9}", tag):
        return None
    version = tag[1:]
    if tuple(map(int, version.split("."))) > tuple(map(int, launcher.VERSION.split("."))):
        return version
    return None


class StartupUpdates(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.start)
        self.available = None
        self.portable = None
        self.notes = ""
        self.busy = False

    def start(self):
        w = self.window
        if w.shutting_down or launcher.PREVIEW or audio_output.testing():
            return
        if not w.s["update_checks"] and w.s["update_prompt_seen"]:
            return
        if self.available is None and w.s["update_checks"]:
            self.check()
            return
        # Wait for the first-run file picker, settings or a hidden player.
        if w.in_tray or w.isMinimized() or QApplication.activeModalWidget() is not None:
            self.timer.start(1000)
            return
        if self.available:
            self.offer(self.available)
        else:
            self.ask(
                "Check for updates at startup?",
                "LinxAmp will contact GitHub for stable releases. You decide what to install.",
                "Enable checks",
                "No thanks",
                self.consent,
            )

    def ask(self, title, detail, yes, no, callback):
        t = self.window.t
        box = QMessageBox(QApplication.activeModalWidget() or self.window)
        box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        box.setWindowTitle("LinxAmp")
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(t(title))
        box.setInformativeText(t(detail))
        if self.notes and title.startswith("LinxAmp "):
            box.setDetailedText(self.notes)
        accept = box.addButton(t(yes), QMessageBox.ButtonRole.AcceptRole)
        cancel = box.addButton(t(no), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(cancel)
        box.setEscapeButton(cancel)
        box.finished.connect(lambda _: callback(box.clickedButton() == accept))
        box.open()

    def consent(self, accepted):
        w = self.window
        if w.shutting_down:
            return
        w.s.update(update_checks=accepted, update_prompt_seen=True)
        w.dirty()
        if accepted:
            self.check()

    def manual(self):
        self.check(manual=True)

    def check(self, manual=False):
        if self.busy or self.window.shutting_down:
            return

        def failed():
            if manual and not self.window.shutting_down:
                self.window.error(self.window.t("Update failed."))

        try:
            from PyQt6.QtNetwork import QNetworkAccessManager, QNetworkRequest
        except ImportError:
            failed()
            return
        self.busy = True
        if not hasattr(self, "network"):
            self.network = QNetworkAccessManager(self)
        request = QNetworkRequest(QUrl(LATEST))
        request.setRawHeader(b"User-Agent", b"LinxAmp")
        request.setTransferTimeout(10000)
        request.setMaximumRedirectsAllowed(0)
        reply = self.network.get(request)
        reply.setReadBufferSize(LIMIT + 1)

        def finish():
            self.busy = False
            reply.deleteLater()
            if self.window.shutting_down:
                return
            if reply.error() != reply.NetworkError.NoError or reply.bytesAvailable() > LIMIT:
                failed()
                return
            data = bytes(reply.readAll())
            try:
                info = json.loads(data)
            except (ValueError, RecursionError):
                return failed()
            if not isinstance(info, dict) or not re.fullmatch(
                r"v[0-9]{1,9}\.[0-9]{1,9}\.[0-9]{1,9}", str(info.get("tag_name"))
            ):
                return failed()
            self.available = newer_release(data)
            self.portable = self.available and portable_update.candidate(info, self.available)
            body = info.get("body")
            self.notes = body.strip()[:12000] if isinstance(body, str) else ""
            if manual:
                if self.available:
                    self.offer(self.available)
                else:
                    QMessageBox.information(
                        QApplication.activeModalWidget() or self.window,
                        "LinxAmp",
                        self.window.t("Up to date"),
                    )
            elif self.available:
                self.start()

        reply.finished.connect(finish)
        reply.readyRead.connect(lambda: reply.abort() if reply.bytesAvailable() > LIMIT else None)

    def offer(self, release):
        approved_image = self.portable
        source = approved_image or (ROOT / ".git").exists() and (ROOT / "update.py").is_file()
        if source:
            detail = "Install this release from GitHub? The new version starts next time."
        else:
            detail = "Open the release page on GitHub? Use your package manager to install it."

        def chosen(accepted):
            if not accepted or self.window.shutting_down:
                return
            if source:
                if approved_image != self.portable:
                    return
                self.install(release)
            elif not QDesktopServices.openUrl(QUrl(RELEASES + release)):
                message = self.window.t("Could not open the release page.")
                self.window.error(message + "\n" + RELEASES + release)

        self.ask(
            f"LinxAmp {launcher.VERSION} → {release}",
            detail,
            "Install" if source else "Open release page",
            "Later",
            chosen,
        )

    def install(self, release):
        w = self.window
        if self.busy:
            return
        if self.portable:
            from concurrent.futures import ThreadPoolExecutor

            self.busy = True
            w.show_notice(w.t("Installing update…"))
            pool = ThreadPoolExecutor(max_workers=1)
            task = pool.submit(portable_update.replace, *self.portable)
            pool.shutdown(wait=False)
            timer = QTimer(self)

            def done():
                if not task.done():
                    return
                self.busy = False
                timer.stop()
                timer.deleteLater()
                if task.exception():
                    w.error(w.t("Update failed.") + "\n" + str(task.exception()))
                else:
                    w.show_notice(w.t("Update installed. Reopen LinxAmp to use it."))

            timer.timeout.connect(done)
            timer.start(300)
            return
        # An approved update can finish even if the player closes during the download.
        log = None
        try:
            log = TemporaryFile()  # noqa: SIM115 - held until the asynchronous child exits
            process = subprocess.Popen(
                [sys.executable, "-B", str(ROOT / "update.py"), "--release", release],
                cwd=ROOT,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
                env=dict(
                    os.environ,
                    GIT_TERMINAL_PROMPT="0",
                    GIT_HTTP_LOW_SPEED_LIMIT="1",
                    GIT_HTTP_LOW_SPEED_TIME="20",
                ),
            )
        except OSError as error:
            if log is not None:
                log.close()
            w.error(w.t("Update failed.") + "\n" + str(error))
            return
        w.show_notice(w.t("Installing update…"))
        self.busy = True
        poll = QTimer(self)

        def finished():
            if process.poll() is None:
                return
            poll.stop()
            self.busy = False
            if process.returncode:
                size = log.seek(0, os.SEEK_END)
                log.seek(max(0, size - 4096))
                output = log.read().decode(errors="replace").strip()
                w.error(w.t("Update failed.") + "\n" + output[-1000:])
            else:
                w.show_notice(w.t("Update installed. Reopen LinxAmp to use it."))
            log.close()
            poll.deleteLater()

        poll.timeout.connect(finished)
        poll.start(300)
