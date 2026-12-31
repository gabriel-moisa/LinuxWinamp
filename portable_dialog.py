"""Per-folder queues for opt-in transfers to mounted music players."""

from dataclasses import dataclass, field
from pathlib import Path
from time import monotonic

from PyQt6.QtCore import QLocale, QObject, QSignalBlocker, Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHeaderView,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
)

import portable as p
from dialogs import PlayerDialog
from widgets import box, label


def size(n):
    return QLocale().formattedDataSize(n)


class Job(QThread):
    advanced = pyqtSignal(int, object)

    def __init__(self, path, plan, args, parent):
        super().__init__(parent)
        self.path = path
        self.plan = plan
        self.args = args
        self.result = None
        self.error = ""

    def run(self):
        try:
            if self.plan is None:
                expected, sources, playlists, managed = self.args
                self.result = p.preview(
                    self.path,
                    expected,
                    sources,
                    playlists,
                    managed=managed,
                    cancelled=self.isInterruptionRequested,
                )
            else:
                self.last = 0
                self.result = p.transfer(
                    self.plan, cancelled=self.isInterruptionRequested, progress=self.progress
                )
        except p.Cancelled:
            self.error = p.CANCELLED
        except p.DeviceError as exc:
            self.error = str(exc)
        except (OSError, ValueError):
            self.error = p.ERROR

    def progress(self, row, count):
        now = monotonic()
        if now - self.last >= 0.075:
            self.advanced.emit(row, count)
            self.last = now


@dataclass
class Session:
    profile: dict
    sources: tuple = ()
    queue: bool = False
    plan: p.Plan | None = None
    job: Job | None = None
    error: str = ""
    writing: bool = False
    done: int = 0
    selected: bool = False
    playlists: dict = field(default_factory=dict)


class Portable(QObject):
    changed = pyqtSignal()

    def __init__(self, player):
        super().__init__(player)
        self.w = player
        self.profiles = player.s.setdefault("portable", {})
        self.sessions = {path: Session(profile) for path, profile in self.profiles.items()}
        self.dialog = None
        self.selection = ()
        self.closing = False

    def show(self, sources=()):
        if self.dialog is None:
            self.dialog = DeviceDialog(self)
        self.selection = tuple(sources or ())
        self.dialog.open_queue()
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()
        return self.dialog

    def add(self, path):
        path = str(Path(path).resolve(strict=True))
        expected = list(p.identity(path))
        if path in self.profiles:
            if expected != self.profiles[path]["identity"]:
                raise p.DeviceError(p.OFFLINE)
        else:
            profile = {"identity": expected, "all": False, "names": [], "managed": []}
            self.profiles[path] = profile
            self.sessions[path] = Session(profile, queue=not self.selection)
            self.w.dirty()
        return path

    def start(self, path, *, copy=False):
        session = self.sessions[path]
        if session.job or self.closing:
            return
        profile = session.profile
        if session.selected:
            sources = self.selection
            playlists = {}
        else:
            names = set(profile["names"])
            sources = tuple(self.w.queue) if session.queue else ()
            playlists = {
                name: tuple(rows)
                for name, rows in self.w.s["playlists"].items()
                if (name in names) != profile["all"]
            }
        if copy:
            if session.writing or session.plan is None:
                return
            if (sources, playlists) != (session.sources, session.playlists):
                session.error = "Selection changed. Preview again."
                session.plan = None
                self.changed.emit()
                return
            args = ()
        else:
            session.sources = sources
            session.playlists = playlists
            args = profile["identity"], sources, playlists, tuple(profile["managed"])
            session.plan = None
        session.writing = copy
        session.error = ""
        session.done = 0
        worker = session.job = Job(path, session.plan, args, self)
        worker.finished.connect(self.finished)
        worker.advanced.connect(self.progress)
        worker.start(QThread.Priority.LowPriority)
        self.changed.emit()

    def progress(self, row, count):
        worker = self.sender()
        if self.closing or self.sessions[worker.path].job is not worker:
            return
        session = self.sessions[worker.path]
        session.done = count + sum(
            item.size for item in session.plan.items[:row] if item.status == p.READY
        )
        if self.dialog and self.dialog.path == worker.path:
            self.dialog.update_progress(session)

    def finished(self):
        worker = self.sender()
        if not self.closing:
            self._collect(worker)
            self.changed.emit()
        worker.deleteLater()

    def _collect(self, worker):
        session = self.sessions[worker.path]
        session.job = None
        session.plan = worker.result
        session.error = worker.error
        if session.writing and session.plan:
            managed = session.profile["managed"]
            copied = [row.name for row in session.plan.items if row.status == p.COPIED]
            if copied:
                session.profile["managed"] = list(dict.fromkeys([*managed, *copied]))
                self.w.dirty()

    def shutdown(self):
        self.closing = True
        if self.dialog:
            self.dialog.close()
        jobs = [s.job for s in self.sessions.values() if s.job]
        for worker in jobs:
            worker.requestInterruption()
        for worker in jobs:
            worker.wait()
            self._collect(worker)


class DeviceDialog(PlayerDialog):
    def __init__(self, manager):
        super().__init__(manager.w)
        self.manager = manager
        self.t = manager.w.t
        self.setObjectName("portableFolders")
        self.setProperty("settingsFields", True)
        self.setWindowTitle(self.t("Portable devices"))
        outer = box(self, True, 10, 14)
        body = box(self.scrollable_fields(), True, 8)
        row = box()
        body.addLayout(row)
        self.folders = QComboBox()
        self.folders.setAccessibleName(self.t("Device folder"))
        self.folders.setMinimumContentsLength(18)
        self.folders.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.folders.currentIndexChanged.connect(self.load)
        row.addWidget(self.folders, 1)
        self.button(row, "Add folder…", self.add)
        self.forget = self.button(row, "Forget", self.remove)
        self.policy = QComboBox()
        self.policy.addItems(
            [
                self.t("Checked playlists"),
                self.t("All except checked playlists"),
                self.t("Selected tracks only"),
            ]
        )
        self.policy.setAccessibleName(self.t("Sync selection"))
        self.policy.activated.connect(self.change_policy)
        self.current = QCheckBox(self.t("Include current queue"))
        self.current.clicked.connect(self.change_policy)
        row = box()
        row.addWidget(self.policy, 1)
        row.addWidget(self.current)
        body.addLayout(row)
        self.lists = QListWidget()
        self.lists.setObjectName("syncLists")
        self.lists.setAccessibleName(self.t("Playlists"))
        self.lists.setMaximumHeight(110)
        self.lists.itemChanged.connect(self.change_policy)
        body.addWidget(self.lists)
        self.rows = QTreeWidget()
        self.rows.setObjectName("transferRows")
        self.rows.setAccessibleName(self.t("Transfer queue"))
        self.rows.setRootIsDecorated(False)
        self.rows.setHeaderLabels([self.t(k) for k in ("Filename", "Size", "Status")])
        self.rows.header().setStretchLastSection(False)
        self.rows.header().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.rows.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        body.addWidget(self.rows, 1)
        self.summary = label()
        self.summary.setWordWrap(True)
        body.addWidget(self.summary)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        body.addWidget(self.progress)
        body.addWidget(label(self.t("Existing files stay on the device. Nothing is deleted.")))
        controls = box()
        outer.addLayout(controls)
        self.review = self.button(controls, "Preview", self.preview)
        self.copy = self.button(controls, "Copy", lambda: manager.start(self.path, copy=True))
        self.cancel = self.button(controls, "Cancel", self.stop)
        controls.addStretch()
        self.button(controls, "Close", self.close)
        manager.changed.connect(self.render)
        self.resize(690, 510)

    def button(self, row, title, action):
        button = QPushButton(self.t(title))
        button.setAutoDefault(False)
        button.clicked.connect(action)
        row.addWidget(button)
        return button

    @property
    def path(self):
        return self.folders.currentText()

    def open_queue(self, path=""):
        path = path or self.path
        with QSignalBlocker(self.folders):
            self.folders.clear()
            self.folders.addItems(list(self.manager.sessions))
            if path:
                self.folders.setCurrentText(path)
        self.load()

    def add(self):
        path = QFileDialog.getExistingDirectory(self, self.t("Device folder"), str(Path.home()))
        if path:
            try:
                self.open_queue(self.manager.add(path))
            except (OSError, RuntimeError):
                self.summary.setText(self.t(p.OFFLINE))

    def remove(self):
        if (
            QMessageBox.question(
                self, self.windowTitle(), self.t("Forget this device? Files stay on disk.")
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        del self.manager.sessions[self.path]
        del self.manager.profiles[self.path]
        self.manager.w.dirty()
        self.open_queue()

    def load(self):
        session = self.manager.sessions.get(self.path)
        with QSignalBlocker(self.lists):
            self.lists.clear()
            if session:
                profile = session.profile
                selected = bool(self.manager.selection)
                if session.job is None and (
                    session.selected != selected
                    or (selected and session.sources != self.manager.selection)
                ):
                    session.selected = selected
                    session.plan = None
                self.policy.model().item(2).setEnabled(selected)
                self.policy.setCurrentIndex(2 if session.selected else int(profile["all"]))
                self.current.setChecked(session.queue)
                checked = set(profile["names"])
                for name in self.manager.w.s["playlists"]:
                    item = QListWidgetItem(name, self.lists)
                    item.setCheckState(
                        Qt.CheckState.Checked if name in checked else Qt.CheckState.Unchecked
                    )
        self.render()

    def change_policy(self):
        session = self.manager.sessions[self.path]
        session.selected = self.policy.currentIndex() == 2
        if not session.selected:
            session.queue = self.current.isChecked()
            session.profile["all"] = self.policy.currentIndex() == 1
            session.profile["names"] = [
                self.lists.item(i).text()
                for i in range(self.lists.count())
                if self.lists.item(i).checkState() == Qt.CheckState.Checked
            ]
            self.manager.w.dirty()
        session.plan = None
        session.error = ""
        self.render()

    def preview(self):
        self.manager.start(self.path)

    def stop(self):
        job = self.manager.sessions[self.path].job
        if job:
            job.requestInterruption()

    def update_progress(self, session):
        self.progress.setRange(0, 1000)
        self.progress.setValue(int(1000 * session.done / max(1, session.plan.pending)))
        self.summary.setText(f"{size(session.done)} / {size(session.plan.pending)}")

    def render(self):
        session = self.manager.sessions.get(self.path)
        busy = bool(session and session.job)
        plan = session.plan if session else None
        enabled = bool(session and not busy)
        for widget in (self.policy, self.forget, self.review):
            widget.setEnabled(enabled)
        self.current.setEnabled(enabled and not session.selected)
        self.lists.setEnabled(enabled and not session.selected)
        self.cancel.setEnabled(busy)
        self.copy.setEnabled(
            bool(
                enabled
                and plan
                and not session.writing
                and any(item.status == p.READY for item in plan.items)
            )
        )
        self.progress.setVisible(busy)
        self.rows.clear()
        if plan:
            for item in plan.items:
                row = QTreeWidgetItem(self.rows, [item.name, size(item.size), self.t(item.status)])
                row.setToolTip(0, item.source or item.name)
        self.review.setText(
            self.t(
                "Retry preview"
                if session and (session.error or session.writing and plan)
                else "Preview"
            )
        )
        if not session:
            self.summary.setText(self.t("Choose a mounted device folder."))
        elif busy:
            if plan:
                self.update_progress(session)
            else:
                self.progress.setRange(0, 0)
                self.summary.setText(self.t("Checking files…"))
        elif plan:
            count = sum(
                item.status == (p.COPIED if session.writing else p.READY) for item in plan.items
            )
            text = self.t("Copied") if session.writing else self.t("Ready")
            self.summary.setText(
                f"{text} · {count}  ·  {size(plan.pending)} {self.t('pending')}  ·  {size(plan.free)} {self.t('free')}"
            )
        elif session.error:
            self.summary.setText(self.t(session.error))
        elif session.selected:
            self.summary.setText(
                f"{self.t('Selected tracks only')} · {len(self.manager.selection)}"
            )
        else:
            self.summary.setText(self.t("Preview the files before copying."))
