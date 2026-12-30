"""Embedded front cover picker and per-file review of selected tag changes."""

from collections import Counter
from functools import partial
from pathlib import Path
from time import monotonic

from PyQt6.QtCore import QAbstractTableModel, Qt, QThread, pyqtSignal
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QHeaderView,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QStackedWidget,
    QTableView,
    QWidget,
)

import batch_tags
from dialogs import FormArea, PlayerDialog
from media import MAX_COVER, TAG_ERRORS
from playlists import music_location
from tag_editor import FIELDS, read_front, validate_artwork
from widgets import Elided, box, cover_preview, icon, label


def button(text, fn):
    control = QPushButton(text)
    control.setObjectName("formAction")
    control.setAutoDefault(False)
    control.clicked.connect(lambda: fn())
    return control


class CoverChoice(QWidget):
    """None keeps the current picture. Empty bytes remove only the front."""

    changed = pyqtSignal()

    def __init__(self, window, src=None):
        super().__init__()
        self.setObjectName("frontCover")
        self.t = window.t
        self.artwork = None
        self.original = b""
        self.has_cover = False
        self.original_label = self.t("No front cover")
        layout = box(self, gap=12)
        self.image = label("", "coverPreview")
        self.placeholder = icon("disc-3", window.c["muted"])
        self.image.setFixedSize(72, 72)
        self.image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.image)
        controls = box(vertical=True, gap=5)
        self.description = Elided("minor")
        controls.addWidget(self.description)
        row = box(gap=6)
        self.choose = button(self.t("Choose image…"), self.pick)
        self.remove = button(self.t("Remove"), lambda: self.stage(b""))
        self.remove.setToolTip(self.t("Remove front cover"))
        self.reset = button(self.t("Reset"), lambda: self.stage(None))
        for control in (self.choose, self.remove, self.reset):
            row.addWidget(control)
        row.addStretch()
        controls.addLayout(row)
        layout.addLayout(controls, 1)
        if src:
            try:
                self.original = read_front(src)
            except TAG_ERRORS:
                self.setDisabled(True)
                self.original_label = self.t("Could not read tags")
            if self.original:
                self.has_cover = True
                self.original_label = self.t("Embedded front cover")
        self.stage(None)

    def set_selection(self, rows):
        self.has_cover = any(row.has_cover for row in rows)
        self.original_label = self.t("Unchanged" if self.has_cover else "No front cover")
        self.stage(None)

    def pick(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            self.t("Embedded front cover"),
            music_location(),
            "JPEG / PNG (*.jpg *.jpeg *.png *.JPG *.JPEG *.PNG)",
        )
        if not path:
            return
        try:
            if not Path(path).is_file():
                raise ValueError(path)
            with open(path, "rb") as stream:
                data = stream.read(MAX_COVER + 1)
            validate_artwork(data)
        except (ValueError, OSError):
            QMessageBox.warning(
                self,
                self.t("Error"),
                self.t("Invalid image. Choose a JPEG or PNG up to 16 MiB and 48 megapixels."),
            )
            return
        self.stage(data, Path(path).name)

    def stage(self, data, name=""):
        self.artwork = data
        text = self.original_label
        if data is not None:
            text = (
                (name or self.t("Embedded front cover")) if data else self.t("Remove front cover")
            )
        self.description.show_text(text)
        self.description.setToolTip(text)
        self.image.setPixmap(self.placeholder.pixmap(34, 34))
        image = cover_preview(self.original if data is None else data)
        if not image.isNull():
            ratio = self.devicePixelRatioF()
            pixmap = QPixmap.fromImage(image).scaled(
                self.image.size() * ratio,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            pixmap.setDevicePixelRatio(ratio)
            self.image.setPixmap(pixmap)
        self.remove.setEnabled(self.has_cover and data != b"")
        self.reset.setEnabled(data is not None)
        self.changed.emit()


class TagTask(QThread):
    """Only immutable selections cross threads. Cancel between file transactions."""

    destination = None
    progress = pyqtSignal(int, int)

    def __init__(self, window, work):
        super().__init__(window)
        self.work = work
        self.result = None
        self.cancelled = False

    def run(self):
        last = 0

        def report(done, total):
            nonlocal last
            now = monotonic()
            if now - last >= 0.1 or done == total:
                self.progress.emit(done, total)
                last = now

        try:
            self.result = self.work(
                cancelled=lambda: self.cancelled or self.isInterruptionRequested(), progress=report
            )
        except TAG_ERRORS:
            self.result = None


STATUS = {
    "saved": "Updated",
    "failed": "Failed",
    "cancelled": "Cancelled",
    "unchanged": "Unchanged",
}


class ReviewModel(QAbstractTableModel):
    """Virtual rows keep a full library selection cheap to scroll."""

    def __init__(self, parent, plan, artwork, results):
        super().__init__(parent)
        self.rows = parent.rows
        self.t = parent.t
        self.plan = plan
        self.artwork = artwork
        self.results = results
        self.headers = [self.t(key) for key in ("Filename", "Status", "Changes")]

    def rowCount(self, parent=None):
        return 0 if parent and parent.isValid() else len(self.rows)

    def columnCount(self, parent=None):
        return 0 if parent and parent.isValid() else len(self.headers)

    def headerData(self, section, orientation, role):
        if role == Qt.ItemDataRole.DisplayRole:
            return (
                self.headers[section] if orientation == Qt.Orientation.Horizontal else section + 1
            )

    def data(self, index, role):
        if not index.isValid() or role not in (
            Qt.ItemDataRole.DisplayRole,
            Qt.ItemDataRole.ToolTipRole,
        ):
            return
        i = index.row()
        row = self.rows[i]
        if index.column() == 0:
            return row.src if role == Qt.ItemDataRole.ToolTipRole else Path(row.src).name or row.src
        changes, cover = self.plan[i]
        if index.column() == 1:
            if self.results is not None:
                result = self.results[i]
                return self.t(result.error or STATUS[result.status])
            return self.t(row.error or ("Ready" if changes or cover else "Unchanged"))
        lines = []
        for field, value in changes.items():
            previous = row.values.get(field) or "—"
            new = value or self.t("Remove tag")
            lines.append(f"{self.t(FIELDS[field])}   {previous}  →  {new}")
        if cover:
            action = "Replace front cover" if row.has_cover else "Add front cover"
            lines.append(self.t(action if self.artwork else "Remove front cover"))
        return ("\n" if role == Qt.ItemDataRole.ToolTipRole else "   ·   ").join(lines)


class BatchTagDialog(PlayerDialog):
    def __init__(self, window, sources):
        super().__init__(window)
        self.w = window
        self.t = t = window.t
        self.job = None
        self.rows = []
        self.plan = []
        self.results = None
        self.setWindowTitle(t("Edit selected files"))
        self.setObjectName("batchTags")
        self.setProperty("settingsFields", True)
        layout = box(self, True, 10, 16)
        title = box()
        badge = label()
        badge.setPixmap(window.windowIcon().pixmap(32, 32))
        title.addWidget(badge)
        self.heading = label(self.windowTitle(), "brand")
        title.addWidget(self.heading, 1)
        layout.addLayout(title)
        self.pages = QStackedWidget()
        layout.addWidget(self.pages, 1)
        self.editor = FormArea(self)
        self.pages.addWidget(self.editor)
        fields = box(self.editor.widget(), True, 10, 4)
        note = label(t("Tick a field to change it. A checked empty field removes that tag."))
        note.setWordWrap(True)
        fields.addWidget(note)
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.fields = {}
        for key, title in FIELDS.items():
            check = QCheckBox(t(title))
            entry = QLineEdit()
            entry.setAccessibleName(t(title))
            entry.setEnabled(False)
            check.toggled.connect(entry.setEnabled)
            check.toggled.connect(self.update_action)
            form.addRow(check, entry)
            form.setAlignment(check, Qt.AlignmentFlag.AlignVCenter)
            self.fields[key] = check, entry
        fields.addLayout(form)
        self.cover = CoverChoice(window)
        self.cover.changed.connect(self.update_action)
        fields.addWidget(label(t("Embedded front cover"), "artist"))
        fields.addWidget(self.cover)
        fields.addStretch()
        self.table = QTableView()
        self.table.setAccessibleName(t("Review changes"))
        self.table.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableView.SelectionMode.SingleSelection)
        self.table.setWordWrap(True)
        self.table.setShowGrid(False)
        self.table.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.table.verticalHeader().setDefaultSectionSize(54)
        self.table.verticalHeader().hide()
        self.pages.addWidget(self.table)
        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setAccessibleName(t("Changes"))
        self.details.setMaximumHeight(100)
        self.details.hide()
        layout.addWidget(self.details)
        self.status = label()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        actions = box(gap=8)
        layout.addLayout(actions)
        self.back = button(t("Back"), self.edit)
        self.back.hide()
        actions.addWidget(self.back)
        actions.addStretch()
        self.cancel = button(t("Cancel"), self.reject)
        actions.addWidget(self.cancel)
        self.next = button(t("Review changes"), self.advance)
        self.next.setObjectName("primary")
        actions.addWidget(self.next)
        bounds = self.work_area()
        self.resize(min(750, bounds.width() - 24), min(625, bounds.height() - 72))
        self.scan(sources)

    def start(self, work, done, title):
        self.pages.setEnabled(False)
        self.status.setText(self.t(title) + " …")
        self.cancel.setText(self.t("Cancel"))
        self.cancel.setEnabled(True)
        self.back.hide()
        self.next.setEnabled(False)
        job = self.job = TagTask(self.w, work)
        self.w.workers.append(job)

        def finish():
            self.w.workers.remove(job)
            self.job = None
            if self.w.shutting_down:
                return
            self.pages.setEnabled(True)
            self.cancel.setEnabled(True)
            if job.result is None:
                self.w.error(
                    self.t("Could not save tags" if title == "Saving" else "Could not read tags")
                )
                self.reject()
            elif title == "Scanning" and job.cancelled:
                self.reject()
            else:
                done(job.result)

        job.progress.connect(lambda n, total: self.status.setText(f"{self.t(title)}   {n}/{total}"))
        job.finished.connect(finish)
        job.finished.connect(job.deleteLater)
        job.start(QThread.Priority.LowPriority)

    def scan(self, sources, *, retry=False):
        self.start(
            partial(batch_tags.preview, tuple(sources)), partial(self.loaded, retry), "Scanning"
        )

    def loaded(self, retry, rows):
        self.rows = rows
        ready = [row for row in rows if not row.error]
        self.results = None
        if not retry:
            for field, (_, entry) in self.fields.items():
                values = {row.values[field] for row in ready}
                entry.setPlaceholderText(self.t("Mixed values") if len(values) > 1 else "")
                entry.setText(next(iter(values)) if len(values) == 1 else "")
            self.cover.set_selection(ready)
            self.edit()
            if not ready:
                self.review()
        else:
            self.review()

    def edit(self):
        self.heading.setText(self.windowTitle())
        self.pages.setCurrentWidget(self.editor)
        self.details.hide()
        self.back.hide()
        self.next.setText(self.t("Review changes"))
        self.cancel.setText(self.t("Cancel"))
        count = sum(bool(row.error) for row in self.rows)
        self.status.setText(
            f"{self.t('Files')}  {len(self.rows)}    ·    {self.t('Skipped')}  {count}"
        )
        self.update_action()

    def update_action(self):
        self.next.setEnabled(
            self.job is None
            and (
                self.cover.artwork is not None
                or any(check.isChecked() for check, _ in self.fields.values())
            )
        )

    def advance(self):
        if self.job:
            return
        if self.pages.currentWidget() == self.editor:
            self.review()
        elif self.results is not None:
            self.scan(batch_tags.failed_sources(self.results), retry=True)
        else:
            self.start(
                partial(batch_tags.apply, self.rows, self.changes, self.cover.artwork),
                self.saved,
                "Saving",
            )

    def review(self):
        self.changes = {
            key: edit.text().strip()
            for key, (check, edit) in self.fields.items()
            if check.isChecked()
        }
        self.plan = batch_tags.planned_changes(self.rows, self.changes, self.cover.artwork)
        count = sum(bool(fields or cover) for fields, cover in self.plan)
        self.heading.setText(self.t("Review changes"))
        self.back.setVisible(any(not row.error for row in self.rows))
        self.next.setText(self.t("Save"))
        self.next.setEnabled(bool(count))
        self.cancel.setText(self.t("Cancel" if count else "Close"))
        self.status.setText(
            f"{self.t('Ready')}  {count} / {len(self.rows)}" if count else self.t("No changes")
        )
        self.display()

    def display(self):
        self.pages.setCurrentWidget(self.table)
        model = ReviewModel(self, self.plan, self.cover.artwork, self.results)
        old = self.table.model()
        self.table.setModel(model)
        if old:
            old.deleteLater()
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.resizeSection(0, 170)
        header.resizeSection(1, 150)
        header.setStretchLastSection(True)
        self.table.selectionModel().currentRowChanged.connect(self.show_details)
        self.table.selectRow(0)

    def show_details(self, index):
        if index.isValid():
            detail = self.table.model().index(index.row(), 2).data(Qt.ItemDataRole.ToolTipRole)
            self.details.setPlainText(self.rows[index.row()].src + "\n" + detail)
            self.details.show()

    def saved(self, results):
        self.results = results
        self.w.files_updated(
            {
                src: result.info
                for result in results
                if result.status == "saved"
                for src in (result.src, *result.aliases)
            }
        )
        counts = Counter(result.status for result in results)
        self.heading.setText(self.windowTitle())
        self.status.setText(
            "   ·   ".join(
                f"{self.t(title)}  {counts[key]}" for key, title in STATUS.items() if counts[key]
            )
        )
        self.next.setText(self.t("Retry failed files"))
        self.next.setVisible(bool(counts["failed"]))
        self.next.setEnabled(bool(counts["failed"]))
        self.cancel.setText(self.t("Close"))
        self.display()

    def reject(self):
        if self.job:
            self.job.cancelled = True
            self.job.requestInterruption()
            self.cancel.setEnabled(False)
        else:
            super().reject()
